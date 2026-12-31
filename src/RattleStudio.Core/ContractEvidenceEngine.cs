

using System.Diagnostics;
using System.Text.Json.Serialization;

namespace RattleStudio.Core;

public enum ContractRunStatus { ReferenceProofAndRuntimeMatch, ReferenceModelMismatch, ModelProofNotEstablished, RuntimeMismatch, RuntimeNotEstablished, SourcesChanged, Busy }
public enum EvidenceReplayStatus { NotRequested, Matched, Different, NoCompleteEvidence }
public sealed record ContractSources(string ModelSourceSha,ConformanceSource Implementation);
public sealed record ContractEvidenceResult(ContractRunStatus Status,string Contract,string Language,
    string ReferenceModelSha,ContractSources? Before,ContractSources? After,
    RattleProofResult? ModelProof,ConformanceResult? RuntimeTest,string? EvidenceId,
    EvidenceReplayStatus ReplayStatus,string? ExpectedEvidenceId,DateTimeOffset CompletedAt,string Detail)
{
    [JsonIgnore(Condition=JsonIgnoreCondition.WhenWritingNull)]
    public Envelope? PortableEvidence=>RattleStudio.Core.PortableEvidence.Create(this);
}

public sealed record BatchRuntimeEvidence(string Language,ContractSources Before,ContractSources? After,
    ConformanceResult? RuntimeTest,string? EvidenceId);
public sealed record ContractBatchResult(ContractRunStatus Status,string Contract,string ReferenceModelSha,
    RattleProofResult? ModelProof,IReadOnlyList<BatchRuntimeEvidence> Runs,int ProofInvocations,
    TimeSpan Duration,DateTimeOffset CompletedAt,string Detail)
{
    [JsonIgnore(Condition=JsonIgnoreCondition.WhenWritingNull)]
    public BatchEnvelope? PortableEvidence=>RattleStudio.Core.PortableEvidence.Create(this);
}

/// <summary>Connects a fresh proof of the fixed reference model with a fresh independent finite runtime test.
/// No equivalence theorem for the non-Rattle implementation is claimed.</summary>
public sealed class ContractEvidenceEngine(RattleProofEngine rattle,FiniteConformanceEngine conformance)
{
    private readonly SemaphoreSlim gate=new(1,1);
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

    // One fresh proof for one fixed model; each runtime still executes its entire domain independently.
    // This is an atomic batch: if any selected source or result fails, no batch evidence ID is issued.
    public async Task<ContractBatchResult> CheckBatchAsync(string workspace,CancellationToken ct=default,string? contract=null)
    {
        var selected=FiniteConformanceEngine.NormalizeContract(contract);
        var reference=FiniteConformanceEngine.ReferenceModelSha(selected);
        var languages=new[]{"javascript","python","csharp"};
        var timer=Stopwatch.StartNew();
        var runs=new List<BatchRuntimeEvidence>();
        RattleProofResult? proof=null;
        var invocations=0;
        ContractBatchResult Result(ContractRunStatus status,string detail)=>
            new(status,selected,reference,proof,runs.ToArray(),invocations,timer.Elapsed,DateTimeOffset.UtcNow,detail);
        if(!await gate.WaitAsync(0,ct))
            return Result(ContractRunStatus.Busy,"A combined contract run is already in progress.");
        try
        {
            foreach(var language in languages)
                runs.Add(new(language,Inspect(workspace,language,selected),null,null,null));
            if(runs.Any(run=>run.Before.ModelSourceSha!=reference))
                return Result(ContractRunStatus.ReferenceModelMismatch,"The current Rattle library differs from the built-in contract model.");
            invocations++;
            proof=await rattle.CheckAsync(workspace,ct);
            if(proof.Status!=RattleProofStatus.CheckedLibrary||proof.SourceSha!=reference||proof.Snapshot?.SourceSha!=reference)
                return Result(ContractRunStatus.ModelProofNotEstablished,"Fresh verification of the exact reference model was not established.");
            for(var i=0;i<runs.Count;i++)
            {
                ct.ThrowIfCancellationRequested();
                if(!SnapshotsMatch())
                    return Result(ContractRunStatus.SourcesChanged,"One or more sources changed during the batch.");
                var row=runs[i];
                var runtime=await conformance.CheckAsync(workspace,row.Language,ct,selected);
                runs[i]=row with {RuntimeTest=runtime};
                if((runtime.Source is not null&&runtime.Source!=row.Before.Implementation)||
                    runtime.ModelSourceSha!=reference||runtime.Contract!=selected||runtime.Language!=row.Language)
                    return Result(ContractRunStatus.SourcesChanged,"Runtime did not use the captured batch source identity.");
            }
            // Re-read every source after all three runtime executions; only publish IDs after all checks.
            for(var i=0;i<runs.Count;i++)
            {
                var row=runs[i];
                if(!TryInspect(row.Language,out var current)||current!=row.Before)
                    return Result(ContractRunStatus.SourcesChanged,"One or more sources changed during the batch.");
                runs[i]=row with {After=current};
            }
            ct.ThrowIfCancellationRequested();
            if(runs.Any(row=>row.RuntimeTest?.Status==ConformanceStatus.Mismatch))
                return Result(ContractRunStatus.RuntimeMismatch,"At least one runtime has a counterexample; batch evidence withheld.");
            var identities=new List<ContractEvidenceIdentity>();
            foreach(var row in runs)
            {
                var runtime=row.RuntimeTest;
                if(runtime is null||runtime.Status!=ConformanceStatus.MatchedFiniteDomain||
                    runtime.Source!=row.Before.Implementation||runtime.CheckedPairs!=FiniteConformanceEngine.PairCount||runtime.Mismatches!=0)
                    return Result(ContractRunStatus.RuntimeNotEstablished,"At least one runtime lacks complete evidence; batch evidence withheld.");
                var identity=ContractEvidenceIdentity.FromResults(proof,runtime);
                if(!identity.IsComplete())
                    return Result(ContractRunStatus.RuntimeNotEstablished,"At least one runtime lacks a complete evidence identity.");
                identities.Add(identity);
            }
            for(var i=0;i<runs.Count;i++)runs[i]=runs[i] with {EvidenceId=identities[i].Digest()};
            return Result(ContractRunStatus.ReferenceProofAndRuntimeMatch,
                "One fresh proof of the exact reference model and three independent complete runtime results. Not a proof of the external implementations.");
        }
        finally {gate.Release();}

        bool SnapshotsMatch()=>runs.All(row=>TryInspect(row.Language,out var sources)&&sources==row.Before);
        bool TryInspect(string language,out ContractSources? sources)
        {
            try {sources=Inspect(workspace,language,selected);return true;}
            catch(Exception ex)when(ex is IOException or UnauthorizedAccessException or ArgumentException){sources=null;return false;}
        }
    }

    // Stable digest excludes timestamps, temporary paths and timings. Replay always re-runs both engines;
    // equality only means reproduced evidence on the included identities, not a signed certificate.
    internal static string ComputeEvidenceId(RattleProofResult proof,ConformanceResult runtime)=>
        ContractEvidenceIdentity.FromResults(proof,runtime).Digest();
}
