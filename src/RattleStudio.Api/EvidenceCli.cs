using System.Net;
using System.Security.Cryptography;
using System.Text;
using System.Net.Http.Json;
using System.Text.Json;
using System.Text.Json.Serialization;
using RattleStudio.Core;

internal static class EvidenceCli
{
    private static readonly JsonSerializerOptions Wire=new(JsonSerializerDefaults.Web)
    {
        Converters={new JsonStringEnumConverter()}
    };
    private static readonly JsonSerializerOptions Strict=new()
    {
        UnmappedMemberHandling=JsonUnmappedMemberHandling.Disallow,
        RespectRequiredConstructorParameters=true,
        AllowDuplicateProperties=false
    };
    private static readonly JsonSerializerOptions Indented=new(){WriteIndented=true};
    private sealed record Envelope(int schemaVersion,string evidenceId,ContractEvidenceIdentity identity);
    private sealed record BatchEnvelope(int schemaVersion,string kind,string contract,string batchId,Envelope[] runs);
    private static readonly string[] Languages=["javascript","python","csharp"];
    private const string Help=
        "--cli verify --workspace NAME --language javascript|python|csharp --contract iterative-add-u8-v1|euclidean-divrem-u8-v1|interval-overlap-nibble-v1|priority-allocation-u8-v1 [--port 7215] [--out FILE]\n"+
        "--cli replay --workspace NAME --evidence FILE [--port 7215]\n"+
        "--cli inspect --evidence FILE\n"+
        "--cli batch --workspace NAME --contract CONTRACT [--port 7215] [--out FILE]\n"+
        "--cli batch-replay --workspace NAME --evidence FILE [--port 7215]\n"+
        "--cli batch-inspect --evidence FILE\n"+
        "Exit codes: 0 success (inspect: integrity only); 2 usage; 3 mismatch; 4 not established; 5 invalid evidence or output failure.";

    public static async Task<int> RunAsync(string[] args)
    {
        if(args.Length==1&&args[0] is "help" or "--help"){Console.WriteLine(Help);return 0;}
        var command=args.FirstOrDefault();
        var allowed=command switch
        {
            "verify"=>new[]{"--workspace","--language","--contract","--port","--out"},
            "replay"=>new[]{"--workspace","--evidence","--port"},
            "inspect" or "batch-inspect"=>new[]{"--evidence"},
            "batch"=>new[]{"--workspace","--contract","--port","--out"},
            "batch-replay"=>new[]{"--workspace","--evidence","--port"},
            _=>Array.Empty<string>()
        };
        var options=new Dictionary<string,string>(StringComparer.Ordinal);
        if(allowed.Length==0||args.Length%2!=1)return Emit(2,"InvalidArguments");
        for(var i=1;i<args.Length;i+=2)
            if(!allowed.Contains(args[i])||string.IsNullOrWhiteSpace(args[i+1])||args[i+1].StartsWith("--")||
                !options.TryAdd(args[i],args[i+1]))return Emit(2,"InvalidArguments");
        string? Get(string key)=>options.GetValueOrDefault(key);
        var workspace=Get("--workspace");
        if(command is not ("inspect" or "batch-inspect")&&(workspace is null||workspace.Length>128||workspace.StartsWith('.')||
            workspace.EndsWith('.')||workspace.Trim()!=workspace||workspace.IndexOfAny(Path.GetInvalidFileNameChars())>=0||
            workspace.Contains('/')||workspace.Contains('\\')||workspace.Contains(':')))return Emit(2,"InvalidWorkspace");
        var port=7215;
        if(Get("--port") is { } portValue&&(!int.TryParse(portValue,out port)||port is <1024 or >65535))
            return Emit(2,"InvalidPort");
        string? language=Get("--language"),contract=Get("--contract");
        Envelope? expected=null;BatchEnvelope? expectedBatch=null;
        var batch=command is "batch" or "batch-inspect" or "batch-replay";
        if(command is "batch-inspect" or "batch-replay")
        {
            if(Get("--evidence") is not { } evidencePath)return Emit(2,"EvidencePathRequired");
            try
            {
                using var input=new FileStream(evidencePath,FileMode.Open,FileAccess.Read,FileShare.Read);
                if(input.Length>65536)return Emit(5,"InvalidEvidence");
                expectedBatch=JsonSerializer.Deserialize<BatchEnvelope>(input,Strict);
                if(expectedBatch is null||!ValidBatch(expectedBatch))return Emit(5,"InvalidEvidence");
            }
            catch(Exception ex)when(ex is IOException or UnauthorizedAccessException or JsonException or ArgumentException or NotSupportedException)
            {return Emit(5,"InvalidEvidence");}
            if(command=="batch-inspect")return EmitBatch(0,"IntegrityMatchedOnly",expectedBatch);
            contract=expectedBatch.contract;
        }
        else if(command=="batch")
        {
            try
            {
                if(contract is null)return Emit(2,"ContractRequired");
                _=FiniteConformanceEngine.NormalizeContract(contract);
            }
            catch(ArgumentException){return Emit(2,"UnsupportedContractOrLanguage");}
        }
        else if(command is "inspect" or "replay")
        {
            if(Get("--evidence") is not { } evidencePath)return Emit(2,"EvidencePathRequired");
            try
            {
                using var input=new FileStream(evidencePath,FileMode.Open,FileAccess.Read,FileShare.Read);
                if(input.Length>65536)return Emit(5,"InvalidEvidence");
                expected=JsonSerializer.Deserialize<Envelope>(input,Strict);
                if(expected is null||!Valid(expected))return Emit(5,"InvalidEvidence");
            }
            catch(Exception ex)when(ex is IOException or UnauthorizedAccessException or JsonException or ArgumentException or NotSupportedException)
            {return Emit(5,"InvalidEvidence");}
            if(command=="inspect")return Emit(0,"IntegrityMatchedOnly",expected.evidenceId);
            language=expected.identity.language;contract=expected.identity.contract;
        }
        else
        {
            try
            {
                if(language is null||contract is null)return Emit(2,"ContractAndLanguageRequired");
                _=FiniteConformanceEngine.SourcePath(language);
                _=FiniteConformanceEngine.NormalizeContract(contract);
            }
            catch(ArgumentException){return Emit(2,"UnsupportedContractOrLanguage");}
        }
        var output=Get("--out");
        if(output is not null)
        {
            try
            {
                output=Path.GetFullPath(output);
                if(File.Exists(output)||Directory.Exists(output)||!Directory.Exists(Path.GetDirectoryName(output)))
                    return Emit(5,"OutputNotAvailable");
            }
            catch(Exception ex)when(ex is IOException or UnauthorizedAccessException or ArgumentException or NotSupportedException)
            {return Emit(5,"OutputNotAvailable");}
        }
        // Explicit IPv4 loopback only. Do not follow redirects, use proxies, cookies or remote URLs.
        using var handler=new HttpClientHandler{AllowAutoRedirect=false,UseProxy=false,UseCookies=false};
        using var http=new HttpClient(handler){BaseAddress=new Uri($"http://127.0.0.1:{port}"),Timeout=TimeSpan.FromMinutes(32)};
        using var stop=new CancellationTokenSource();
        ConsoleCancelEventHandler cancel=(_,e)=>{e.Cancel=true;stop.Cancel();};
        Console.CancelKeyPress+=cancel;
        try
        {
            using var session=await http.GetAsync("/api/session",HttpCompletionOption.ResponseHeadersRead,stop.Token);
            if(session.StatusCode!=HttpStatusCode.OK)return Emit(4,"SessionUnavailable");
            using var sessionJson=await ReadLimitedAsync(session,4096,stop.Token);
            var token=sessionJson.RootElement.GetProperty("token").GetString();
            if(token is null||token.Length!=64||!token.All(Uri.IsHexDigit))return Emit(4,"SessionUnavailable");
            if(batch)return await RunBatchAsync(http,token,workspace!,contract!,output,expectedBatch,stop.Token);
            using var request=new HttpRequestMessage(HttpMethod.Post,"/api/contracts/check");
            request.Headers.Add("X-Rattle-Session",token);
            request.Content=JsonContent.Create(new ContractEvidenceRequest(workspace!,language!,expected?.evidenceId,contract),options:Wire);
            using var response=await http.SendAsync(request,HttpCompletionOption.ResponseHeadersRead,stop.Token);
            if(response.StatusCode!=HttpStatusCode.OK)return Emit(4,"VerificationUnavailable");
            using var json=await ReadLimitedAsync(response,1_048_576,stop.Token);
            var result=json.RootElement.Deserialize<ContractEvidenceResult>(Wire);
            if(result is null||result.Contract!=contract||result.Language!=language||
                result.ExpectedEvidenceId!=expected?.evidenceId)return Emit(4,"InvalidVerificationResponse");
            if(result.Status==ContractRunStatus.RuntimeMismatch)return Emit(3,"RuntimeMismatch",counterexample:result.RuntimeTest?.Counterexample);
            if(result.Status!=ContractRunStatus.ReferenceProofAndRuntimeMatch)return Emit(4,result.Status.ToString());
            var proof=result.ModelProof;var runtime=result.RuntimeTest;
            if(proof is null||runtime is null||proof.Status!=RattleProofStatus.CheckedLibrary||
                runtime.Status!=ConformanceStatus.MatchedFiniteDomain||runtime.Contract!=contract||runtime.Language!=language||
                runtime.ModelSourceSha!=proof.SourceSha||proof.Snapshot?.SourceSha!=proof.SourceSha||
                result.Before is null||result.After!=result.Before||result.Before.Implementation!=runtime.Source||
                result.Before.ModelSourceSha!=proof.SourceSha||result.ReferenceModelSha!=proof.SourceSha)
                return Emit(4,"InvalidVerificationResponse");
            var identity=ContractEvidenceIdentity.FromResults(proof,runtime);
            if(!identity.IsComplete()||result.EvidenceId!=identity.Digest())return Emit(4,"InvalidVerificationResponse");
            var envelope=new Envelope(1,identity.Digest(),identity);
            if(expected is not null)
            {
                var matched=envelope.evidenceId==expected.evidenceId;
                if(result.ReplayStatus!=(matched?EvidenceReplayStatus.Matched:EvidenceReplayStatus.Different))
                    return Emit(4,"InvalidVerificationResponse");
                return Emit(matched?0:3,matched?"Matched":"Different",envelope.evidenceId);
            }
            if(result.ReplayStatus!=EvidenceReplayStatus.NotRequested)return Emit(4,"InvalidVerificationResponse");
            if(output is not null)
            {
                try{WriteNew(output,envelope);}
                catch(Exception ex)when(ex is IOException or UnauthorizedAccessException or ArgumentException or NotSupportedException)
                {return Emit(5,"OutputWriteFailed");}
            }
            return Emit(0,"ReferenceProofAndRuntimeMatch",envelope.evidenceId);
        }
        catch(Exception ex)when(ex is HttpRequestException or IOException or OperationCanceledException or JsonException or
            KeyNotFoundException or InvalidOperationException or ArgumentException or NotSupportedException)
        {return Emit(4,"VerificationUnavailable");}
        finally{Console.CancelKeyPress-=cancel;}
    }

    private static async Task<int> RunBatchAsync(HttpClient http,string token,string workspace,string contract,
        string? output,BatchEnvelope? expected,CancellationToken ct)
    {
        using var request=new HttpRequestMessage(HttpMethod.Post,"/api/contracts/batch");
        request.Headers.Add("X-Rattle-Session",token);
        request.Content=JsonContent.Create(new ContractBatchRequest(workspace,contract),options:Wire);
        using var response=await http.SendAsync(request,HttpCompletionOption.ResponseHeadersRead,ct);
        if(response.StatusCode!=HttpStatusCode.OK)return Emit(4,"VerificationUnavailable");
        using var json=await ReadLimitedAsync(response,1_048_576,ct);
        var result=json.RootElement.Deserialize<ContractBatchResult>(Wire);
        if(result is null||result.Contract!=contract)return Emit(4,"InvalidVerificationResponse");
        if(result.Status==ContractRunStatus.RuntimeMismatch)
        {
            var mismatch=result.Runs?.FirstOrDefault(r=>r?.RuntimeTest?.Status==ConformanceStatus.Mismatch);
            return EmitBatch(3,"RuntimeMismatch",language:mismatch?.Language,counterexample:mismatch?.RuntimeTest?.Counterexample);
        }
        if(result.Status!=ContractRunStatus.ReferenceProofAndRuntimeMatch)return Emit(4,result.Status.ToString());
        var proof=result.ModelProof;
        if(proof is null||proof.Status!=RattleProofStatus.CheckedLibrary||result.ProofInvocations!=1||
            proof.SourceSha!=result.ReferenceModelSha||proof.Snapshot?.SourceSha!=proof.SourceSha||
            result.Runs is null||result.Runs.Count!=Languages.Length)return Emit(4,"InvalidVerificationResponse");
        var rows=new List<Envelope>();
        for(var i=0;i<Languages.Length;i++)
        {
            var row=result.Runs[i];var runtime=row?.RuntimeTest;
            if(row is null||runtime is null||row.Language!=Languages[i]||runtime.Language!=row.Language||
                runtime.Status!=ConformanceStatus.MatchedFiniteDomain||runtime.Contract!=contract||
                runtime.ModelSourceSha!=proof.SourceSha||row.Before is null||row.After!=row.Before||
                row.Before.ModelSourceSha!=proof.SourceSha||row.Before.Implementation!=runtime.Source)
                return Emit(4,"InvalidVerificationResponse");
            var identity=ContractEvidenceIdentity.FromResults(proof,runtime);
            if(!identity.IsComplete()||row.EvidenceId!=identity.Digest())return Emit(4,"InvalidVerificationResponse");
            rows.Add(new(1,identity.Digest(),identity));
        }
        var envelope=new BatchEnvelope(1,"multi-runtime",contract,BatchDigest(contract,rows),rows.ToArray());
        if(!ValidBatch(envelope))return Emit(4,"InvalidVerificationResponse");
        if(expected is not null)
        {
            var matched=expected.batchId==envelope.batchId;
            return EmitBatch(matched?0:3,matched?"Matched":"Different",envelope);
        }
        if(output is not null)
        {
            try{WriteNew(output,envelope);}
            catch(Exception ex)when(ex is IOException or UnauthorizedAccessException or ArgumentException or NotSupportedException)
            {return Emit(5,"OutputWriteFailed");}
        }
        return EmitBatch(0,"ReferenceProofAndRuntimeMatch",envelope);
    }

    // Tagged, fixed-order digest over the three independently validated identity digests.
    private static string BatchDigest(string contract,IEnumerable<Envelope> rows)=>
        Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(
            "rattle-multi-runtime-v1\n"+contract+"\n"+string.Join("\n",rows.Select(row=>row.evidenceId))))).ToLowerInvariant();

    private static bool ValidBatch(BatchEnvelope envelope)
    {
        if(envelope.schemaVersion!=1||envelope.kind!="multi-runtime"||envelope.runs is null||
            envelope.runs.Length!=Languages.Length)return false;
        for(var i=0;i<Languages.Length;i++)
        {
            var row=envelope.runs[i];
            if(row is null||!Valid(row)||row.identity.contract!=envelope.contract||row.identity.language!=Languages[i])return false;
        }
        var first=envelope.runs[0].identity;
        if(envelope.runs.Any(row=>row.identity.modelSourceSha!=first.modelSourceSha||
            row.identity.compilerSha!=first.compilerSha||row.identity.stage!=first.stage||
            row.identity.pin!=first.pin||row.identity.theoremSha!=first.theoremSha||
            row.identity.typingSha!=first.typingSha||row.identity.scope!=first.scope))return false;
        return envelope.batchId==BatchDigest(envelope.contract,envelope.runs);
    }

    private static int EmitBatch(int code,string status,BatchEnvelope? envelope=null,string? language=null,
        ConformanceCounterexample? counterexample=null)
    {
        var evidenceIds=envelope?.runs.ToDictionary(row=>row.identity.language,row=>row.evidenceId);
        Console.WriteLine(JsonSerializer.Serialize(new{status,exitCode=code,batchId=envelope?.batchId,evidenceIds,language,counterexample},Wire));
        return code;
    }

    private static bool Valid(Envelope envelope)=>envelope.schemaVersion==1&&envelope.identity is not null&&
        envelope.identity.IsComplete()&&envelope.evidenceId==envelope.identity.Digest();

    private static void WriteNew<T>(string path,T envelope)
    {
        var temporary=Path.Combine(Path.GetDirectoryName(path)!,".rattle-evidence-"+Guid.NewGuid().ToString("N")+".tmp");
        var created=false;
        try
        {
            using(var stream=new FileStream(temporary,FileMode.CreateNew,FileAccess.Write,FileShare.None))
            {created=true;JsonSerializer.Serialize(stream,envelope,Indented);stream.Flush(true);}
            File.Move(temporary,path,overwrite:false);created=false;
        }
        finally{if(created)File.Delete(temporary);}
    }

    private static async Task<JsonDocument> ReadLimitedAsync(HttpResponseMessage response,int limit,CancellationToken ct)
    {
        if(response.Content.Headers.ContentLength>limit)throw new IOException("Response too large");
        using var stream=await response.Content.ReadAsStreamAsync(ct);
        using var content=new MemoryStream();
        var buffer=new byte[8192];int count;
        // The HttpClient header-only timeout does not cover body reads.
        using var bodyTimeout=CancellationTokenSource.CreateLinkedTokenSource(ct);
        bodyTimeout.CancelAfter(TimeSpan.FromSeconds(30));
        while((count=await stream.ReadAsync(buffer,bodyTimeout.Token))!=0)
        {
            if(content.Length+count>limit)throw new IOException("Response too large");
            content.Write(buffer,0,count);
        }
        content.Position=0;return await JsonDocument.ParseAsync(content,cancellationToken:bodyTimeout.Token);
    }

    private static int Emit(int code,string status,string? evidenceId=null,ConformanceCounterexample? counterexample=null)
    {
        Console.WriteLine(JsonSerializer.Serialize(new{status,exitCode=code,evidenceId,counterexample},Wire));
        return code;
    }
}
