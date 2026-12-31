
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;

namespace RattleStudio.Core;

public enum ContractRunStatus { ReferenceProofAndRuntimeMatch, ReferenceModelMismatch, ModelProofNotEstablished, RuntimeMismatch, RuntimeNotEstablished, SourcesChanged, Busy }
public enum EvidenceReplayStatus { NotRequested, Matched, Different, NoCompleteEvidence }
public sealed record ContractSources(string ModelSourceSha,ConformanceSource Implementation);
public sealed record ContractEvidenceResult(ContractRunStatus Status,string Contract,string Language,
    string ReferenceModelSha,ContractSources? Before,ContractSources? After,
    RattleProofResult? ModelProof,ConformanceResult? RuntimeTest,string? EvidenceId,
    EvidenceReplayStatus ReplayStatus,string? ExpectedEvidenceId,DateTimeOffset CompletedAt,string Detail);

/// <summary>Connects a fresh proof of the fixed reference model with a fresh independent finite runtime test.
/// No equivalence theorem for the non-Rattle implementation is claimed.</summary>
public sealed class ContractEvidenceEngine(RattleProofEngine rattle,FiniteConformanceEngine conformance)
{
    private readonly SemaphoreSlim gate=new(1,1);
    private static readonly UTF8Encoding Utf8=new(false,true);
    public ContractSources Inspect(string workspace,string language,string? contract=null)
    {
        _=FiniteConformanceEngine.SourcePath(language);
        _=FiniteConformanceEngine.NormalizeContract(contract);
        return
        new(rattle.InspectSource(workspace).SourceSha,conformance.InspectSource(workspace,language));
    }

    public async Task<ContractEvidenceResult> CheckAsync(string workspace,string language,string? expectedEvidenceId,CancellationToken ct=default,string? contract=null)
    {
        if(expectedEvidenceId is not null&&(expectedEvidenceId.Length!=64||!expectedEvidenceId.All(Uri.IsHexDigit)))
            throw new ArgumentException("Expected evidence ID must be a SHA-256 hex digest.");
        expectedEvidenceId=expectedEvidenceId?.ToLowerInvariant();
        var selected=FiniteConformanceEngine.NormalizeContract(contract);
        var reference=FiniteConformanceEngine.ReferenceModelSha(selected);
        ContractSources? before=null,after=null;RattleProofResult? proof=null;ConformanceResult? runtime=null;
        ContractEvidenceResult Result(ContractRunStatus status,string detail,string? evidenceId=null)
        {
            var replay=expectedEvidenceId is null?EvidenceReplayStatus.NotRequested:
                evidenceId is null?EvidenceReplayStatus.NoCompleteEvidence:
                evidenceId==expectedEvidenceId?EvidenceReplayStatus.Matched:EvidenceReplayStatus.Different;
            return new(status,selected,language,reference,before,after,proof,runtime,evidenceId,replay,expectedEvidenceId,DateTimeOffset.UtcNow,detail);
        }
        if(!await gate.WaitAsync(0,ct))return Result(ContractRunStatus.Busy,"A combined contract run is already in progress.");
        try
        {
            before=Inspect(workspace,language,selected);
            if(before.ModelSourceSha!=reference)
                return Result(ContractRunStatus.ReferenceModelMismatch,"The current Rattle library differs from the built-in contract model; no combined claim or runtime execution.");
            proof=await rattle.CheckAsync(workspace,ct);
            if(proof.Status!=RattleProofStatus.CheckedLibrary||proof.SourceSha!=reference||proof.Snapshot?.SourceSha!=reference)
                return Result(ContractRunStatus.ModelProofNotEstablished,"Fresh verification of the exact reference model was not established.");
            // Avoid calling a different implementation if the user edited during the proof.
            if(!TryInspect(out var between)||between!=before)
                return Result(ContractRunStatus.SourcesChanged,"Model or implementation changed during proof; run again.");
            runtime=await conformance.CheckAsync(workspace,language,ct,selected);
            if(!TryInspect(out after)||after!=before||(runtime.Source is not null&&runtime.Source!=before.Implementation)||
                runtime.ModelSourceSha!=reference||runtime.Contract!=selected)
                return Result(ContractRunStatus.SourcesChanged,"Sources no longer match both captured snapshots; run again.");
            if(runtime.Status==ConformanceStatus.Mismatch)
                return Result(ContractRunStatus.RuntimeMismatch,"Reference model proved, but the runtime implementation has a counterexample.");
            if(runtime.Status!=ConformanceStatus.MatchedFiniteDomain||runtime.Source!=before.Implementation||runtime.CheckedPairs!=FiniteConformanceEngine.PairCount||runtime.Mismatches!=0)
                return Result(ContractRunStatus.RuntimeNotEstablished,"Reference model proved, but complete runtime conformance was not established.");
            var digest=ComputeEvidenceId(proof,runtime);
            return Result(ContractRunStatus.ReferenceProofAndRuntimeMatch,
                "Fresh Rattle proof of the fixed reference and complete matching runtime results. This is not a proof of the external implementation.",digest);
        }
        finally {gate.Release();}

        bool TryInspect(out ContractSources? sources)
        {
            try {sources=Inspect(workspace,language,selected);return true;}
            catch(Exception ex)when(ex is IOException or UnauthorizedAccessException or ArgumentException){sources=null;return false;}
        }
    }

    // Stable digest excludes timestamps, temporary paths and timings. Replay always re-runs both engines;
    // equality only means reproduced evidence on the included identities, not a signed certificate.
    internal static string ComputeEvidenceId(RattleProofResult proof,ConformanceResult runtime)
    {
        var stable=new{
            schemaVersion=1,contract=runtime.Contract,language=runtime.Language,scope=proof.Scope,
            modelSourceSha=proof.SourceSha,compilerSha=proof.CompilerSha,stage=proof.Stage,pin=proof.UpstreamPin,
            theoremSha=proof.TheoremSha,typingSha=proof.TypingSha,
            implementationPath=runtime.Source?.Path,implementationSha=runtime.Source?.Sha256,
            harnessSha=runtime.HarnessSha,runtimeVersion=runtime.RuntimeVersion,outputSha=runtime.OutputSha,
            checkedPairs=runtime.CheckedPairs,mismatches=runtime.Mismatches
        };
        return Convert.ToHexString(SHA256.HashData(Utf8.GetBytes(JsonSerializer.Serialize(stable)))).ToLowerInvariant();
    }
}
