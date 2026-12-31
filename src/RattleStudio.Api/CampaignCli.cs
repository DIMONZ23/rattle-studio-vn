using System.Text.Json;
using System.Text.Json.Serialization;
using RattleStudio.Core;

internal static partial class EvidenceCli
{
    private sealed record CampaignManifest(int schemaVersion,CampaignEntry[] entries);
    private sealed record CampaignEntry(string workspace,string contract,string? expectedBatchId=null);
    private sealed record CampaignRow(string workspace,string contract,string? expectedBatchId,string status,int exitCode,
        BatchEnvelope? evidence,string? language,ConformanceCounterexample? counterexample);
    private sealed record BatchCheck(int Code,string Status,BatchEnvelope? Evidence=null,string? Language=null,
        ConformanceCounterexample? Counterexample=null);
    private static readonly JsonSerializerOptions ManifestOptions=new()
    {
        UnmappedMemberHandling=JsonUnmappedMemberHandling.Disallow,
        RespectRequiredConstructorParameters=true,
        AllowDuplicateProperties=false
    };
    private static bool ValidWorkspace(string? name)=>name is not null&&name.Length is >0 and <=128&&
        !name.StartsWith('.')&&!name.EndsWith('.')&&name.Trim()==name&&
        name.IndexOfAny(Path.GetInvalidFileNameChars())<0&&!name.Contains('/')&&!name.Contains('\\')&&!name.Contains(':')&&
        !name.Any(char.IsControl);

    private static CampaignManifest? ReadCampaign(string path)
    {
        using var input=new FileStream(path,FileMode.Open,FileAccess.Read,FileShare.Read);
        if(input.Length>32768)return null;
        var manifest=JsonSerializer.Deserialize<CampaignManifest>(input,ManifestOptions);
        if(manifest is null||manifest.schemaVersion!=1||manifest.entries is null||manifest.entries.Length is <1 or >8)
            return null;
        var workspaces=new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        foreach(var row in manifest.entries)
        {
            if(row is null||!ValidWorkspace(row.workspace)||!workspaces.Add(row.workspace)||row.contract is null||
                row.expectedBatchId is { } id&&(id.Length!=64||!id.All(c=>c is >= '0' and <= '9' or >= 'a' and <= 'f')))return null;
            if(FiniteConformanceEngine.NormalizeContract(row.contract)!=row.contract)return null;
        }
        return manifest;
    }

    private static async Task<int> RunCampaignAsync(HttpClient http,string token,CampaignManifest manifest,string? output,CancellationToken ct)
    {
        var rows=new List<CampaignRow>();
        foreach(var entry in manifest.entries)
        {
            ct.ThrowIfCancellationRequested();
            BatchCheck check;
            try{check=await CheckBatchAsync(http,token,entry.workspace,entry.contract,ct);}
            catch(Exception ex)when(ex is HttpRequestException or IOException or JsonException or KeyNotFoundException or
                InvalidOperationException or ArgumentException or NotSupportedException)
            {check=new(4,"VerificationUnavailable");}
            catch(OperationCanceledException)when(!ct.IsCancellationRequested)
            {check=new(4,"VerificationUnavailable");}
            ct.ThrowIfCancellationRequested();
            var code=check.Code;var status=check.Status;
            if(code==0&&entry.expectedBatchId is not null)
            {
                code=check.Evidence?.batchId==entry.expectedBatchId?0:3;
                status=code==0?"Matched":"Different";
            }
            rows.Add(new(entry.workspace,entry.contract,entry.expectedBatchId,status,code,check.Evidence,check.Language,check.Counterexample));
        }
        // Every manifest entry has an explicit outcome. A known mismatch remains visible even if another entry is inconclusive.
        var passed=rows.Count(r=>r.exitCode==0);var mismatches=rows.Count(r=>r.exitCode==3);
        var notEstablished=rows.Count(r=>r.exitCode==4);
        var exitCode=mismatches>0?3:notEstablished>0?4:0;
        var report=new{schemaVersion=1,kind="verification-campaign",status=exitCode switch
            {0=>"AllMatched",3=>"Mismatch",_=>"NotEstablished"},exitCode,total=rows.Count,passed,mismatches,notEstablished,entries=rows};
        if(output is not null)
        {
            try{WriteNew(output,report,new JsonSerializerOptions(Wire){WriteIndented=true});}
            catch(Exception ex)when(ex is IOException or UnauthorizedAccessException or ArgumentException or NotSupportedException)
            {return Emit(5,"OutputWriteFailed");}
        }
        Console.WriteLine(JsonSerializer.Serialize(report,Wire));
        return exitCode;
    }
}
