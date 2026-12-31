using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Text.Json.Serialization;

namespace RattleStudio.Core;

// Shared CLI/browser format. A digest is integrity only, never proof authenticity.
public sealed record Envelope(int schemaVersion,string evidenceId,ContractEvidenceIdentity identity);
public sealed record BatchEnvelope(int schemaVersion,string kind,string contract,string batchId,Envelope[] runs);
public sealed record PortableEvidenceInspection(string Status,string Kind,string Contract,string? Language,string? EvidenceId,string? BatchId,IReadOnlyDictionary<string,string>? EvidenceIds);

public static class PortableEvidence
{
    public const int MaxBytes=65536;
    private static readonly string[] Languages=["javascript","python","csharp"];
    private static readonly JsonSerializerOptions Strict=new()
    {
        UnmappedMemberHandling=JsonUnmappedMemberHandling.Disallow,
        RespectRequiredConstructorParameters=true,
        AllowDuplicateProperties=false
    };
    public static Envelope? ReadSingle(Stream input)
    {
        if(input.Length>MaxBytes)return null;
        var envelope=JsonSerializer.Deserialize<Envelope>(input,Strict);
        return envelope is not null&&Valid(envelope)?envelope:null;
    }
    public static BatchEnvelope? ReadBatch(Stream input)
    {
        if(input.Length>MaxBytes)return null;
        var envelope=JsonSerializer.Deserialize<BatchEnvelope>(input,Strict);
        return envelope is not null&&ValidBatch(envelope)?envelope:null;
    }
    public static PortableEvidenceInspection? Inspect(byte[] bytes)
    {
        if(bytes.Length>MaxBytes)return null;
        try
        {
            using var doc=JsonDocument.Parse(bytes);
            if(doc.RootElement.ValueKind!=JsonValueKind.Object)return null;
            using var input=new MemoryStream(bytes,writable:false);
            if(doc.RootElement.TryGetProperty("kind",out _))
            {
                var batch=ReadBatch(input);
                return batch is null?null:new("IntegrityMatchedOnly","multi-runtime",batch.contract,null,null,batch.batchId,
                    batch.runs.ToDictionary(r=>r.identity.language,r=>r.evidenceId));
            }
            var single=ReadSingle(input);
            return single is null?null:new("IntegrityMatchedOnly","single",single.identity.contract,single.identity.language,single.evidenceId,null,null);
        }
        catch(JsonException){return null;}
        catch(ArgumentException){return null;}
    }
    public static Envelope? Create(ContractEvidenceResult result)
    {
        var proof=result.ModelProof;var runtime=result.RuntimeTest;
        if(result.Status!=ContractRunStatus.ReferenceProofAndRuntimeMatch||proof is null||runtime is null||
            proof.Status!=RattleProofStatus.CheckedLibrary||runtime.Status!=ConformanceStatus.MatchedFiniteDomain||
            runtime.Contract!=result.Contract||runtime.Language!=result.Language||
            runtime.ModelSourceSha!=proof.SourceSha||proof.Snapshot?.SourceSha!=proof.SourceSha||
            result.Before is null||result.After!=result.Before||result.Before.Implementation!=runtime.Source||
            result.Before.ModelSourceSha!=proof.SourceSha||result.ReferenceModelSha!=proof.SourceSha)return null;
        var identity=ContractEvidenceIdentity.FromResults(proof,runtime);
        return identity.IsComplete()&&result.EvidenceId==identity.Digest()?new(1,identity.Digest(),identity):null;
    }
    public static BatchEnvelope? Create(ContractBatchResult result)
    {
        var proof=result.ModelProof;
        if(result.Status!=ContractRunStatus.ReferenceProofAndRuntimeMatch||proof is null||
            proof.Status!=RattleProofStatus.CheckedLibrary||result.ProofInvocations!=1||
            proof.SourceSha!=result.ReferenceModelSha||proof.Snapshot?.SourceSha!=proof.SourceSha||
            result.Runs is null||result.Runs.Count!=Languages.Length)return null;
        var rows=new List<Envelope>();
        for(var i=0;i<Languages.Length;i++)
        {
            var row=result.Runs[i];var runtime=row?.RuntimeTest;
            if(row is null||runtime is null||row.Language!=Languages[i]||runtime.Language!=row.Language||
                runtime.Status!=ConformanceStatus.MatchedFiniteDomain||runtime.Contract!=result.Contract||
                runtime.ModelSourceSha!=proof.SourceSha||row.Before is null||row.After!=row.Before||
                row.Before.ModelSourceSha!=proof.SourceSha||row.Before.Implementation!=runtime.Source)return null;
            var identity=ContractEvidenceIdentity.FromResults(proof,runtime);
            if(!identity.IsComplete()||row.EvidenceId!=identity.Digest())return null;
            rows.Add(new(1,identity.Digest(),identity));
        }
        var envelope=new BatchEnvelope(1,"multi-runtime",result.Contract,BatchDigest(result.Contract,rows),rows.ToArray());
        return ValidBatch(envelope)?envelope:null;
    }
    private static string BatchDigest(string contract,IEnumerable<Envelope> rows)=>
        Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(
            "rattle-multi-runtime-v1\n"+contract+"\n"+string.Join("\n",rows.Select(row=>row.evidenceId))))).ToLowerInvariant();

    private static bool Valid(Envelope envelope)=>envelope.schemaVersion==1&&envelope.identity is not null&&
        envelope.identity.IsComplete()&&envelope.evidenceId==envelope.identity.Digest();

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
}
