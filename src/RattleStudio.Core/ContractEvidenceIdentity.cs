using System.Security.Cryptography;
using System.Text.Json;

namespace RattleStudio.Core;

/// <summary>Portable, deterministic evidence identity. Integrity is not authenticity or a proof.</summary>
public sealed record ContractEvidenceIdentity(int schemaVersion,string contract,string language,string scope,
    string? modelSourceSha,string? compilerSha,string? stage,string? pin,string? theoremSha,string? typingSha,
    string? implementationPath,string? implementationSha,string? harnessSha,string? runtimeVersion,string? outputSha,
    int checkedPairs,int? mismatches)
{
    public static ContractEvidenceIdentity FromResults(RattleProofResult proof,ConformanceResult runtime)=>
        new(1,runtime.Contract,runtime.Language,proof.Scope,proof.SourceSha,proof.CompilerSha,proof.Stage,proof.UpstreamPin,
            proof.TheoremSha,proof.TypingSha,runtime.Source?.Path,runtime.Source?.Sha256,runtime.HarnessSha,
            runtime.RuntimeVersion,runtime.OutputSha,runtime.CheckedPairs,runtime.Mismatches);

    public string Digest()=>Convert.ToHexString(SHA256.HashData(JsonSerializer.SerializeToUtf8Bytes(this))).ToLowerInvariant();
    public static bool IsDigest(string? value,int length=64)=>value is not null&&value.Length==length&&
        value.All(c=>c is >= '0' and <= '9' or >= 'a' and <= 'f');

    public bool IsComplete()
    {
        try
        {
            return schemaVersion==1&&contract==FiniteConformanceEngine.NormalizeContract(contract)&&
                scope=="whole-library"&&modelSourceSha==FiniteConformanceEngine.ReferenceModelSha(contract)&&
                implementationPath==FiniteConformanceEngine.SourcePath(language)&&stage is "stage2" or "final"&&
                IsDigest(pin,40)&&new[]{modelSourceSha,compilerSha,theoremSha,typingSha,implementationSha,harnessSha,outputSha}.All(s=>IsDigest(s))&&
                runtimeVersion is {Length:>0 and <=128}&&runtimeVersion.All(c=>char.IsAsciiLetterOrDigit(c)||c is '.' or '+' or '-' or '_')&&
                checkedPairs==FiniteConformanceEngine.PairCount&&mismatches==0;
        }
        catch(ArgumentException){return false;}
    }
}
