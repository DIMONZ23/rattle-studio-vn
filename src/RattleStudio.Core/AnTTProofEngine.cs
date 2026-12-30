using System.Text.Json;

namespace RattleStudio.Core;

public enum ProofStatus { AcceptedClean, AcceptedWithTrust, Incomplete, Rejected, Indeterminate, Unavailable, Cancelled, TimedOut, Busy }
public sealed record ProofDiagnostic(string Kind, string Message, int? Line, int? Column);
public sealed record ProofAssessment(ProofStatus Status, string? Verdict, int Declarations, int Rejected,
    int Holes, bool TrustClean, IReadOnlyList<ProofDiagnostic> Diagnostics, string? Detail = null);
public sealed record ProofMetrics(long? ElabMicros, long? KernelMicros, long? ElabPeakBytes, long? KernelPeakBytes, long? KernelSteps);
public sealed record ProofCheckResult(ProofAssessment Assessment, TimeSpan Duration, int? ExitCode,
    bool OutputTruncated, string? EngineVersion, ProofMetrics? Metrics = null);
public sealed record EngineAvailability(bool AnTTConfigured, bool AnTTReady, string? AnTTVersion,
    bool RattleCompilerReady, string? Detail);
public sealed record AnTTOptions(string? Executable, string? WslDistribution = null, string? WslUser = null)
{
    public bool Configured => !string.IsNullOrWhiteSpace(Executable);
}

/// <summary>AnTT file checker, separate from framework tests and the not-yet-integrated Rattle compiler.
/// Only run with trusted local workspaces and an executable set by the machine operator.</summary>
public sealed class AnTTProofEngine(WorkspaceCatalog catalog, AnTTOptions options)
{
    private readonly ProcessRunner runner = new();
    private readonly SemaphoreSlim gate = new(1,1);

    public async Task<EngineAvailability> ProbeAsync(CancellationToken ct = default)
    {
        if (!options.Configured) return new(false,false,null,false,"AnTT executable not configured.");
        var result = await RunAsync(new[] {"--version"}, Environment.CurrentDirectory, TimeSpan.FromSeconds(10), ct);
        var version = result.StandardOutput.Trim();
        var ready = result.ProcessSucceeded && !result.OutputTruncated && version.StartsWith("antt ",StringComparison.Ordinal);
        return new(true, ready, ready?version:null, false, ready?null:"AnTT version probe did not succeed.");
    }

    public async Task<ProofCheckResult> CheckAsync(string workspace, string file, CancellationToken ct = default)
    {
        if (!await gate.WaitAsync(0, ct)) return new(new(ProofStatus.Busy,null,0,0,0,false,Array.Empty<ProofDiagnostic>(),"Checker already running."),TimeSpan.Zero,null,false,null);
        try {
        var root = catalog.Resolve(workspace);
        var target = ResolveFile(root,file);
        if(!options.Configured) return Unavailable("AnTT executable not configured.");
        string toolPath=target;
        if(IsWsl)
        {
            var translated=await runner.RunAsync(new ProcessSpec("wsl.exe",WslArguments("wslpath",new[]{"-a","-u",target}),root,TimeSpan.FromSeconds(10)),ct);
            if(!translated.ProcessSucceeded) return Unavailable("Unable to translate workspace path for WSL.");
            toolPath=translated.StandardOutput.Trim();
            if(!toolPath.StartsWith('/') || toolPath.Contains('\n') || toolPath.Contains('\r')) return Unavailable("Invalid WSL path translation.");
        }
        // File report does not support -j. No allow-holes, allow-axioms, native-extension override or cache.
        var result=await RunAsync(new[]{"report","--no-cache","--process-memory","2GiB",toolPath},root,TimeSpan.FromMinutes(2),ct);
        var parsed=Assess(result);
        return new(parsed,result.Duration,result.ExitCode,result.OutputTruncated,GetBuild(result.StandardOutput),ReadMetrics(result.StandardOutput));
        } finally { gate.Release(); }
    }

    private bool IsWsl => !string.IsNullOrWhiteSpace(options.WslDistribution);
    private IReadOnlyList<string> WslArguments(string command,IReadOnlyList<string> arguments) =>
        new[]{"--distribution",options.WslDistribution!,"--user",options.WslUser??"rattle-build","--exec",command}.Concat(arguments).ToArray();

    private Task<ProcessResult> RunAsync(IReadOnlyList<string> args,string root,TimeSpan timeout,CancellationToken ct)
    {
        if(IsWsl && !OperatingSystem.IsWindows()) return Task.FromResult(new ProcessResult(RunOutcome.StartFailed,null,"","WSL requires Windows.",false,TimeSpan.Zero));
        var executable=options.Executable!;
        if(IsWsl && !executable.StartsWith('/')) return Task.FromResult(new ProcessResult(RunOutcome.StartFailed,null,"","WSL tool path must be absolute.",false,TimeSpan.Zero));
        if(!IsWsl && !Path.IsPathFullyQualified(executable)) return Task.FromResult(new ProcessResult(RunOutcome.StartFailed,null,"","AnTT tool path must be absolute.",false,TimeSpan.Zero));
        return runner.RunAsync(new ProcessSpec(IsWsl?"wsl.exe":executable,IsWsl?WslArguments(executable,args):args,
            root,timeout,512_000),ct);
    }

    public static string ResolveFile(string root,string relativeFile)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(relativeFile);
        if(Path.IsPathRooted(relativeFile)||relativeFile.Contains(':'))throw new ArgumentException("Relative file required.");
        var parts=relativeFile.Split(new[]{'/','\\'},StringSplitOptions.None);
        if(parts.Any(x=>string.IsNullOrWhiteSpace(x)||x=="."||x==".."||x.Trim()!=x))
            throw new ArgumentException("Invalid path segment.");
        if(!parts[^1].EndsWith(".antt",StringComparison.OrdinalIgnoreCase))throw new ArgumentException("Expected .antt source.");
        var current=Path.GetFullPath(root);
        foreach(var part in parts)
        {
            current=Path.GetFullPath(Path.Combine(current,part));
            var relative=Path.GetRelativePath(root,current);
            if(Path.IsPathRooted(relative)||relative==".."||relative.StartsWith(".."+Path.DirectorySeparatorChar,StringComparison.Ordinal))
                throw new ArgumentException("File is outside workspace.");
            if(!File.Exists(current)&&!Directory.Exists(current))throw new FileNotFoundException("Source file not found.");
            if((File.GetAttributes(current)&FileAttributes.ReparsePoint)!=0)throw new ArgumentException("Linked paths are not supported.");
        }
        if(!File.Exists(current))throw new FileNotFoundException("Source file not found.");
        return current;
    }

    private static ProofCheckResult Unavailable(string detail)=>new(new(ProofStatus.Unavailable,null,0,0,0,false,Array.Empty<ProofDiagnostic>(),detail),TimeSpan.Zero,null,false,null);
    private static string? GetBuild(string json)
    { try{using var doc=JsonDocument.Parse(json);return doc.RootElement.GetProperty("antt").GetProperty("kernel_build").GetString();}catch(Exception ex) when(ex is JsonException or KeyNotFoundException or InvalidOperationException){return null;} }

    private static ProofMetrics? ReadMetrics(string json)
    {
        try {
            using var doc=JsonDocument.Parse(json);
            var c=doc.RootElement.GetProperty("counters");
            long? Read(string key)=>c.TryGetProperty(key,out var v)&&v.TryGetInt64(out long n)?n:null;
            return new(Read("elab_micros"),Read("kernel_micros"),Read("elab_peak_bytes"),Read("kernel_peak_bytes"),Read("kernel_steps"));
        } catch(Exception ex) when(ex is JsonException or KeyNotFoundException or InvalidOperationException) { return null; }
    }
    public static ProofAssessment Assess(ProcessResult process)
    {
        ProofAssessment Empty(ProofStatus status,string detail)=>new(status,null,0,0,0,false,Array.Empty<ProofDiagnostic>(),detail);
        if(process.Outcome==RunOutcome.StartFailed)return Empty(ProofStatus.Unavailable,"Checker could not be started.");
        if(process.Outcome==RunOutcome.TimedOut)return Empty(ProofStatus.TimedOut,"Checker timed out.");
        if(process.Outcome==RunOutcome.Cancelled)return Empty(ProofStatus.Cancelled,"Checker cancelled.");
        if(process.OutputTruncated)return Empty(ProofStatus.Indeterminate,"Checker output truncated.");
        try
        {
            using var doc=JsonDocument.Parse(process.StandardOutput);
            var root=doc.RootElement;
            var verdict=root.GetProperty("verdict").GetString();
            var decls=root.GetProperty("declarations").EnumerateArray().ToArray();
            var total=decls.Length;
            var rejected=decls.Count(d=>d.GetProperty("status").GetString()=="rejected");
            var holes=root.GetProperty("holes");
            int holeCount=Math.Max(holes.GetProperty("declarations").GetInt32(),holes.GetProperty("goals").GetInt32());
            var trust=root.GetProperty("trust");
            var clean=trust.GetProperty("clean").GetBoolean() &&
                trust.GetProperty("assumed").GetArrayLength()==0 &&
                trust.GetProperty("native_extensions").GetArrayLength()==0 &&
                trust.GetProperty("on_trust").GetArrayLength()==0 &&
                trust.GetProperty("on_trust_elsewhere").GetInt32()==0;
            var checkedAll=total>0&&decls.All(d=>d.GetProperty("status").GetString()=="admitted"&&d.GetProperty("kernel_checked").GetBoolean()&&!d.GetProperty("reused").GetBoolean());
            var diagnostics=new List<ProofDiagnostic>();
            if(root.TryGetProperty("stopped",out var stopped)&&stopped.ValueKind==JsonValueKind.Object)
            {
                int? line=null,column=null;
                if(stopped.TryGetProperty("span",out var span)&&span.ValueKind==JsonValueKind.Object&&span.TryGetProperty("start",out var start)&&start.ValueKind==JsonValueKind.Array&&start.GetArrayLength()==2)
                {line=start[0].GetInt32();column=start[1].GetInt32();}
                diagnostics.Add(new(stopped.GetProperty("kind").GetString()??"Unknown",stopped.GetProperty("message").GetString()??"",line,column));
            }
            foreach(var decl in decls)
                foreach(var err in decl.GetProperty("errors").EnumerateArray())
                {
                    int? line=null,column=null;
                    if(err.TryGetProperty("span",out var span)&&span.ValueKind==JsonValueKind.Object&&span.TryGetProperty("start",out var start)&&start.ValueKind==JsonValueKind.Array&&start.GetArrayLength()==2)
                    {line=start[0].GetInt32();column=start[1].GetInt32();}
                    diagnostics.Add(new(err.GetProperty("kind").GetString()??"Unknown",err.GetProperty("message").GetString()??"",line,column));
                }
            var status=(verdict,process.ExitCode) switch {
                ("accepted",0) when holeCount==0&&rejected==0&&checkedAll&&clean=>ProofStatus.AcceptedClean,
                ("accepted",0) when !clean=>ProofStatus.AcceptedWithTrust,
                ("accepted:with-axioms",0)=>ProofStatus.AcceptedWithTrust,
                ("accepted:with-holes",0)=>ProofStatus.Incomplete,
                ("rejected:user",1)=>ProofStatus.Rejected,
                _=>ProofStatus.Indeterminate
            };
            return new(status,verdict,total,rejected,holeCount,clean,diagnostics);
        }
        catch(Exception ex) when(ex is JsonException or InvalidOperationException or KeyNotFoundException or FormatException or OverflowException)
        {return Empty(ProofStatus.Indeterminate,"Incomplete or unrecognized structured checker result.");}
    }
}
