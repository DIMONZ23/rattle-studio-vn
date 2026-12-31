using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Text.RegularExpressions;

namespace RattleStudio.Core;

public enum RattleProofStatus { CheckedLibrary, Rejected, Indeterminate, Unavailable, Cancelled, TimedOut, Busy }
public sealed record RattleAvailability(bool Ready,string? CompilerSha,string? Stage,string? UpstreamPin,string? Detail);
public sealed record ProofSourceFile(string Path,string Sha256);
public sealed record ProofSourceSnapshot(string SourceSha,IReadOnlyList<ProofSourceFile> Files);
public sealed record RattleProofResult(RattleProofStatus Status,string Scope,string? CompilerSha,string? Stage,string? SourceSha,
    string? Target,string? TheoremSha,string? TypingSha,string? LogPath,int? ExitCode,TimeSpan Duration,string? Detail,
    ProofSourceSnapshot? Snapshot=null,string? UpstreamPin=null);
public sealed record RattleOptions(string? Root,string? Bazel,string? CompilerSha,string? Stage,string? Cache,string? Distribution,string? User)
{
    public bool Configured => !string.IsNullOrWhiteSpace(Root)&&!string.IsNullOrWhiteSpace(Bazel)&&
        CompilerSha is {Length:64} && CompilerSha.All(Uri.IsHexDigit) && Stage is "stage2" or "final";
}

/// <summary>Proofs one controlled local Rattle library snapshot, not arbitrary Bazel rules.
/// A successful checker run proves this scope within upstream's trust model, not the compiler itself.</summary>
public sealed class RattleProofEngine(WorkspaceCatalog catalog,RattleOptions options)
{
    private const string Pin="3237c1496bb7566637d2bacf51c67d8c984d4e56";
    private const string ProbePrefix="RATTLE_PROBE ";
    private const string ResultPrefix="RATTLE_PROOF_RECORD ";
    private readonly ProcessRunner runner=new();
    private readonly SemaphoreSlim gate=new(1,1);
    private static readonly UTF8Encoding StrictUtf8=new(false,true);
    private bool IsWsl=>!string.IsNullOrWhiteSpace(options.Distribution);
    private static string RunnerPath=>Path.Combine(AppContext.BaseDirectory,"rattle-proof-runner.sh");

    private static RattleProofResult Empty(RattleProofStatus status,string detail,string? source=null,int? exit=null,TimeSpan duration=default)=>
        new(status,"whole-library",null,null,source,null,null,null,null,exit,duration,detail);

    public async Task<RattleAvailability> ProbeAsync(CancellationToken ct=default)
    {
        if(!options.Configured||!File.Exists(RunnerPath)) return new(false,null,null,null,"Configure a trusted Rattle compiler and SHA256.");
        var process=await InvokeAsync("probe",null,null,TimeSpan.FromSeconds(20),ct);
        if(!process.ProcessSucceeded||process.OutputTruncated)return new(false,null,null,null,"Rattle compiler fingerprint or toolchain probe failed.");
        try
        {
            using var doc=Parse(process.StandardOutput,ProbePrefix);
            var r=doc.RootElement;
            var sha=r.GetProperty("compilerSha").GetString();
            var stage=r.GetProperty("stage").GetString();
            if(string.Equals(sha,options.CompilerSha,StringComparison.OrdinalIgnoreCase)&&stage==options.Stage&&r.GetProperty("upstreamPin").GetString()==Pin)
                return new(true,sha,stage,Pin,null);
        }
        catch(Exception ex) when(ex is JsonException or KeyNotFoundException or InvalidOperationException or ArgumentException){}
        return new(false,null,null,null,"Compiler identity was not established.");
    }

    public async Task<RattleProofResult> CheckAsync(string workspace,CancellationToken ct=default)
    {
        if(!options.Configured||!File.Exists(RunnerPath))return Empty(RattleProofStatus.Unavailable,"Configure trusted Rattle and Bazel paths plus compiler SHA256.");
        if(!await gate.WaitAsync(0,ct))return Empty(RattleProofStatus.Busy,"A Rattle proof is already running.");
        var stage=Path.Combine(Path.GetTempPath(),"rattle-studio-proof-"+Guid.NewGuid().ToString("N"));
        try
        {
            var root=catalog.Resolve(workspace);
            Directory.CreateDirectory(stage);
            var snapshot=Snapshot(root,stage);
            var source=snapshot.SourceSha;
            var timeout=1800;
            var configured=Environment.GetEnvironmentVariable("RATTLE_STUDIO_RATTLE_TIMEOUT_SECONDS");
            if(configured is not null&&(!int.TryParse(configured,out timeout)||timeout<60||timeout>7200))
                return Empty(RattleProofStatus.Unavailable,"Proof timeout must be between 60 and 7200 seconds.");
            var result=await InvokeAsync("check",stage,source,TimeSpan.FromSeconds(timeout+45),ct,timeout);
            var assessment=Assess(result,options.CompilerSha!,options.Stage!,source);
            return assessment with { Snapshot=snapshot, UpstreamPin=assessment.CompilerSha is null?null:Pin };
        }
        finally
        {
            try { if(Directory.Exists(stage)) Directory.Delete(stage,true); } catch(IOException){} catch(UnauthorizedAccessException){}
            gate.Release();
        }
    }

    public ProofSourceSnapshot InspectSource(string workspace)=>Snapshot(catalog.Resolve(workspace),null);

    private static ProofSourceSnapshot Snapshot(string root,string? dest)
    {
        var entries=new SortedDictionary<string,string>(StringComparer.Ordinal);
        long bytes=0;
        void Visit(string folder,string relative,int depth)
        {
            if(depth>12)throw new ArgumentException("Rattle source depth limit.");
            if((File.GetAttributes(folder)&FileAttributes.ReparsePoint)!=0)throw new ArgumentException("Linked proof folder.");
            foreach(var entry in Directory.EnumerateFileSystemEntries(folder))
            {
                var name=Path.GetFileName(entry);
                if(!Regex.IsMatch(name,@"^[A-Za-z0-9][A-Za-z0-9_.-]{0,127}$")||name.EndsWith('.')||name.Contains("..",StringComparison.Ordinal))
                    throw new ArgumentException("Unsupported proof filename.");
                var rel=relative+"/"+name;
                if((File.GetAttributes(entry)&FileAttributes.ReparsePoint)!=0)throw new ArgumentException("Linked proof source.");
                if(Directory.Exists(entry)){Visit(entry,rel,depth+1);continue;}
                var ext=Path.GetExtension(name);
                if((relative.StartsWith("src",StringComparison.Ordinal)&&ext!=".rt")||(!relative.StartsWith("src",StringComparison.Ordinal)&&ext!=".antt"))
                    throw new ArgumentException("Controlled proof accepts .rt in src and .antt in specs/proofs/lemmas.");
                if(entries.Count>=128)throw new ArgumentException("Proof source file count limit.");
                using var file=new FileStream(entry,FileMode.Open,FileAccess.Read,FileShare.Read);
                if(file.Length>1024*1024||bytes+file.Length>4*1024*1024)throw new ArgumentException("Proof source size limit.");
                var data=new byte[(int)file.Length];file.ReadExactly(data);bytes+=data.Length;
                var content=StrictUtf8.GetString(data);
                if(content.Contains('\r')||content.Contains('\0')||content.StartsWith('\uFEFF'))throw new ArgumentException("Use UTF-8 without BOM and LF line endings for Rattle source.");
                if(dest is not null)
                {
                    var output=Path.Combine(dest,rel.Replace('/',Path.DirectorySeparatorChar));
                    Directory.CreateDirectory(Path.GetDirectoryName(output)!);File.WriteAllBytes(output,data);
                }
                entries.Add(rel,Convert.ToHexString(SHA256.HashData(data)).ToLowerInvariant());
            }
        }
        foreach(var name in new[]{"src","specs","proofs","lemmas"})
        {
            var folder=Path.Combine(root,name);
            if(Directory.Exists(folder))Visit(folder,name,0);
        }
        if(!entries.ContainsKey("src/lib.rt"))throw new FileNotFoundException("Controlled proof requires src/lib.rt.");
        var manifest=StrictUtf8.GetBytes(string.Concat(entries.Select(e=>e.Value+"  "+e.Key+"\n")));
        if(dest is not null)File.WriteAllBytes(Path.Combine(dest,"source.sha256"),manifest);
        return new(Convert.ToHexString(SHA256.HashData(manifest)).ToLowerInvariant(),entries.Select(e=>new ProofSourceFile(e.Key,e.Value)).ToArray());
    }

    private async Task<ProcessResult> InvokeAsync(string mode,string? snapshot,string? source,TimeSpan timeout,CancellationToken ct,int limit=1800)
    {
        var script=RunnerPath;var input=snapshot??"";
        ProcessResult Unavailable(string detail)=>new(RunOutcome.StartFailed,null,"",detail,false,TimeSpan.Zero);
        if(IsWsl)
        {
            if(!OperatingSystem.IsWindows())return Unavailable("WSL configuration requires Windows.");
            async Task<string?> Translate(string path)
            {
                var response=await runner.RunAsync(new("wsl.exe",WslArgs("wslpath",["-a","-u",path]),AppContext.BaseDirectory,TimeSpan.FromSeconds(10)),ct);
                var value=response.StandardOutput.Trim();
                return response.ProcessSucceeded&&value.StartsWith('/')&&!value.Contains('\n')&&!value.Contains('\r')?value:null;
            }
            var translated=await Translate(script);
            if(translated is null)return Unavailable("Unable to translate trusted runner script for WSL.");
            script=translated;
            if(snapshot is not null)
            {
                translated=await Translate(snapshot);
                if(translated is null)return Unavailable("Unable to translate proof snapshot.");
                input=translated;
            }
        }
        else if(OperatingSystem.IsWindows())return Unavailable("Rattle requires Linux or WSL.");
        var args=new[]{script,mode,options.Root!,options.Bazel!,options.CompilerSha!,options.Stage!,string.IsNullOrWhiteSpace(options.Cache)?"-":options.Cache,input,source??"",limit.ToString(System.Globalization.CultureInfo.InvariantCulture)};
        return await runner.RunAsync(new(IsWsl?"wsl.exe":"/bin/bash",IsWsl?WslArgs("/bin/bash",args):args,
            AppContext.BaseDirectory,timeout,128000),ct);
    }
    private IReadOnlyList<string> WslArgs(string executable,IReadOnlyList<string> arguments)=>
        new[]{"--distribution",options.Distribution!,"--user",options.User??"rattle-build","--exec",executable}.Concat(arguments).ToArray();

    private static JsonDocument Parse(string text,string prefix)
    {
        var lines=text.Split('\n').Select(l=>l.TrimEnd('\r')).Where(l=>l.StartsWith(prefix,StringComparison.Ordinal)).ToArray();
        if(lines.Length!=1)throw new ArgumentException("Missing/duplicate proof evidence.");
        return JsonDocument.Parse(lines[0][prefix.Length..]);
    }
    // Observed on the pinned upstream final compiler: a theorem action of this exact
    // generated target, followed by a counterexample. A dependency error, timeout,
    // compilation error or missing artifacts is never a rejection of user proof.
    private static bool IsOwnCounterexample(string? target,string diagnostic)
    {
        if(target is null||!Regex.IsMatch(target,@"^//build/studio-proof-jobs/job_[A-Za-z0-9]{8}:studio_lib$",RegexOptions.CultureInvariant))
            return false;
        var own=target[2..target.IndexOf(':')];
        return diagnostic.Contains("Checking the theorem of "+target+" failed: (Exit 1): rattle failed: error executing RattleTheorem command",StringComparison.Ordinal)
            && Regex.IsMatch(diagnostic,"^error: .+ has goals that its tactic doesn't prove\\r?$",RegexOptions.Multiline|RegexOptions.CultureInvariant,TimeSpan.FromSeconds(1))
            && diagnostic.Contains(" --> "+own+"/",StringComparison.Ordinal)
            && diagnostic.Contains("The hypotheses hold, and the goal fails",StringComparison.Ordinal)
            && diagnostic.Contains("the goal does not follow.",StringComparison.Ordinal);
    }

    public static RattleProofResult Assess(ProcessResult process,string compiler,string stage,string source)
    {
        if(process.Outcome==RunOutcome.Cancelled)return Empty(RattleProofStatus.Cancelled,"Cancelled.",source,null,process.Duration);
        if(process.Outcome==RunOutcome.TimedOut||process.ExitCode==124)return Empty(RattleProofStatus.TimedOut,"Proof timed out.",source,process.ExitCode,process.Duration);
        if(process.Outcome==RunOutcome.StartFailed)return Empty(RattleProofStatus.Unavailable,"Checker could not start.",source,null,process.Duration);
        if(process.OutputTruncated)return Empty(RattleProofStatus.Indeterminate,"Proof output was truncated.",source,process.ExitCode,process.Duration);
        try
        {
            using var doc=Parse(process.StandardOutput,ResultPrefix);
            var r=doc.RootElement;
            string? Str(string key)=>r.TryGetProperty(key,out var v)?v.GetString():null;
            var kind=Str("kind");
            if(kind=="busy")return Empty(RattleProofStatus.Busy,"Another checker owns the local proof lock.",source,process.ExitCode,process.Duration);
            if(!string.Equals(Str("compilerSha"),compiler,StringComparison.OrdinalIgnoreCase)||Str("stage")!=stage||Str("sourceSha")!=source||
                Str("scope")!="whole-library"||Str("checkedMode")!="off"||r.GetProperty("buildExit").GetInt32()!=process.ExitCode)
                return Empty(RattleProofStatus.Indeterminate,"Mismatched proof identity.",source,process.ExitCode,process.Duration);
            var theorem=Str("theoremSha");var typing=Str("typingSha");
            static bool Hash(string? s)=>s is {Length:64}&&s.All(Uri.IsHexDigit);
            var target=Str("target");
            var status=kind=="checked"&&process.ProcessSucceeded&&Hash(theorem)&&Hash(typing)
                ?RattleProofStatus.CheckedLibrary:
                kind=="failed"&&process.ExitCode==1&&IsOwnCounterexample(target,process.StandardError)
                ?RattleProofStatus.Rejected:RattleProofStatus.Indeterminate;
            return new(status,"whole-library",compiler,stage,source,target,theorem,typing,Str("logPath"),
                process.ExitCode,process.Duration,status==RattleProofStatus.CheckedLibrary?
                "Thư viện đã qua kiểm chứng theorem và typing. Không chứng nhận compiler hoặc toàn bộ chương trình.":
                status==RattleProofStatus.Rejected?
                "Checker từ chối chứng minh theorem của thư viện; xem phản ví dụ gốc bên dưới.\n"+process.StandardError:
                "Chưa xác nhận được proof; xem log của checker.\n"+process.StandardError);
        }
        catch(Exception ex) when(ex is JsonException or KeyNotFoundException or InvalidOperationException or ArgumentException or FormatException or OverflowException)
        {return Empty(RattleProofStatus.Indeterminate,"Missing or unrecognized checker result.\n"+process.StandardError,source,process.ExitCode,process.Duration);}
    }
}
