
using System.Diagnostics;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;

namespace RattleStudio.Core;

public enum ConformanceStatus { MatchedFiniteDomain, Mismatch, NoEvidence, ExecutionFailed, Unavailable, Busy, Cancelled, TimedOut }
public sealed record ConformanceSource(string Path,string Sha256);
public sealed record ConformanceCounterexample(int Base,int Delta,int? Expected,string Actual);
public sealed record ConformanceResult(ConformanceStatus Status,string Contract,string Language,
    string? RuntimeVersion,ConformanceSource? Source,string? HarnessSha,string ModelSourceSha,
    int ExpectedPairs,int CheckedPairs,int? Mismatches,ConformanceCounterexample? Counterexample,
    string? OutputSha,int? ExitCode,TimeSpan Duration,string? Detail);

/// <summary>Exhaustive finite-domain runtime conformance, not a proof of an external-language program.
/// Only trusted local source is executed, through fixed harnesses and an independent result oracle.</summary>
public sealed class FiniteConformanceEngine(WorkspaceEditor editor)
{
    public const string ContractId="iterative-add-u8-v1";
    public const string DivisionContractId="euclidean-divrem-u8-v1";
    public const string IntervalContractId="interval-overlap-nibble-v1";
    public const string AllocationContractId="priority-allocation-u8-v1";
    public static string NormalizeContract(string? contract)=>contract switch
    {
        null or ContractId=>ContractId, DivisionContractId=>DivisionContractId, IntervalContractId=>IntervalContractId, AllocationContractId=>AllocationContractId,
        _=>throw new ArgumentException("Unsupported mathematical contract.")
    };
    private static int? IntervalOracle(int a,int b)
    {
        int s1=a/16,e1=a%16,s2=b/16,e2=b%16;
        return s1>e1||s2>e2 ? null : Math.Max(0,Math.Min(e1,e2)-Math.Max(s1,s2));
    }
    private static int AllocationOracle(int available,int packed)
    {
        int x=Math.Min(available,packed/16);
        int y=Math.Min(available-x,packed%16);
        return x*65536+y*256+(available-x-y);
    }
    public const int PairCount=256*256;
    private static readonly UTF8Encoding Utf8=new(false,true);
    private readonly ProcessRunner runner=new();
    private readonly SemaphoreSlim gate=new(1,1);
    private const int OutputLimit=1_000_000;
    private const string JsHarness="""
        import { iterativeAdd } from './implementation.mjs';
        const values=[];
        for(let a=0;a<256;a++)for(let b=0;b<256;b++){
            const v=iterativeAdd(a,b);
            if(v!==null&&(!Number.isInteger(v)||!Number.isSafeInteger(v)))throw new Error('Expected integer or null');
            values.push(v);
        }
        console.log(JSON.stringify({runtimeVersion:process.version,values}));
        """;
    private const string PyHarness="""
        import json, platform
        from implementation import iterative_add
        values=[]
        for a in range(256):
            for b in range(256):
                v=iterative_add(a,b)
                if v is not None and type(v) is not int:
                    raise TypeError("Expected integer or None")
                values.append(v)
        print(json.dumps({"runtimeVersion":platform.python_version(),"values":values},separators=(",",":")))
        """;
    private const string CsHarness="""
        using System.Text.Json;
        var values = new int?[65536];
        for(int a=0;a<256;a++)for(int b=0;b<256;b++)values[a*256+b]=Implementation.IterativeAdd(a,b);
        Console.WriteLine(JsonSerializer.Serialize(new {runtimeVersion=Environment.Version.ToString(),values}));
        """;
    private const string CsProject="""
        <Project Sdk="Microsoft.NET.Sdk">
          <PropertyGroup><OutputType>Exe</OutputType><TargetFramework>net10.0</TargetFramework>
            <ImplicitUsings>enable</ImplicitUsings><Nullable>enable</Nullable><EnableDefaultCompileItems>false</EnableDefaultCompileItems>
            <NuGetAudit>false</NuGetAudit></PropertyGroup>
          <ItemGroup><Compile Include="Program.cs"/><Compile Include="implementation.cs"/></ItemGroup>
        </Project>
        """;

    public static string SourcePath(string language)=>language switch
    {
        "javascript"=>"implementation.mjs", "python"=>"implementation.py","csharp"=>"implementation.cs",
        _=>throw new ArgumentException("Unsupported conformance language.")
    };
    private static string Sha(byte[] bytes)=>Convert.ToHexString(SHA256.HashData(bytes)).ToLowerInvariant();
    public static string ReferenceModelSha(string? contract=null)
    {
        var files=FormalTemplates.Read(NormalizeContract(contract) switch { DivisionContractId=>"division-model", IntervalContractId=>"interval-model", AllocationContractId=>"allocation-model", _=>"loop" });
        var manifest=string.Concat(files.OrderBy(e=>e.Key,StringComparer.Ordinal).Select(e=>Sha(e.Value)+"  "+e.Key+"\n"));
        return Sha(Utf8.GetBytes(manifest));
    }
    private (ConformanceSource Source,byte[] Bytes) Snapshot(string workspace,string language)
    {
        var path=SourcePath(language);
        var read=editor.Read(workspace,path);
        var bytes=Utf8.GetBytes(read.Text);
        if(read.HasBom)bytes=new byte[]{0xef,0xbb,0xbf}.Concat(bytes).ToArray();
        var sha=Sha(bytes);
        if(!string.Equals(sha,read.Revision,StringComparison.OrdinalIgnoreCase))
            throw new IOException("Source snapshot identity mismatch.");
        return(new(path,sha),bytes);
    }
    public ConformanceSource InspectSource(string workspace,string language)=>Snapshot(workspace,language).Source;

    public async Task<ConformanceResult> CheckAsync(string workspace,string language,CancellationToken ct=default,string? contract=null)
    {
        _=SourcePath(language);
        var selected=NormalizeContract(contract);
        var division=selected==DivisionContractId;
        var interval=selected==IntervalContractId;
        var allocation=selected==AllocationContractId;
        var model=ReferenceModelSha(selected);var timer=Stopwatch.StartNew();
        ConformanceSource? source=null;string? harnessSha=null;
        ConformanceResult Empty(ConformanceStatus status,string? detail,int? exit=null)=>new(status,selected,language,null,
            source,harnessSha,model,PairCount,0,null,null,null,exit,timer.Elapsed,detail);
        if(!await gate.WaitAsync(0,ct))return Empty(ConformanceStatus.Busy,"A finite-domain check is already running.");
        var temp=Path.GetFullPath(Path.GetTempPath());
        var stage=Path.Combine(temp,"rattle-conformance-"+Guid.NewGuid().ToString("N"));
        try
        {
            var captured=Snapshot(workspace,language);
            source=captured.Source;
            Directory.CreateDirectory(stage);
            File.WriteAllBytes(Path.Combine(stage,source.Path),captured.Bytes);
            var (harnessName,harness,command,args)=language switch
            {
                "javascript"=>("run.mjs",JsHarness,"node",new[]{"run.mjs"}),
                "python"=>("run.py",PyHarness,OperatingSystem.IsWindows()?"python":"python3",new[]{"-B","-X","utf8","run.py"}),
                _=>("Program.cs",CsHarness,"dotnet",new[]{"bin/Release/net10.0/Conformance.dll"})
            };
            if(division)harness=language switch
            {
                "javascript"=>harness.Replace("iterativeAdd","dividePacked",StringComparison.Ordinal),
                "python"=>harness.Replace("iterative_add","divide_packed",StringComparison.Ordinal),
                _=>harness.Replace("IterativeAdd","DividePacked",StringComparison.Ordinal)
            };
            if(interval)harness=language switch
            {
                "javascript"=>harness.Replace("iterativeAdd","overlapPacked",StringComparison.Ordinal),
                "python"=>harness.Replace("iterative_add","overlap_packed",StringComparison.Ordinal),
                _=>harness.Replace("IterativeAdd","OverlapPacked",StringComparison.Ordinal)
            };
            if(allocation)harness=language switch
            {
                "javascript"=>harness.Replace("iterativeAdd","allocatePacked",StringComparison.Ordinal),
                "python"=>harness.Replace("iterative_add","allocate_packed",StringComparison.Ordinal),
                _=>harness.Replace("IterativeAdd","AllocatePacked",StringComparison.Ordinal)
            };
            harnessSha=Sha(Utf8.GetBytes(harnessName+"\n"+harness+(language=="csharp"?"\nConformance.csproj\n"+CsProject:"")));
            File.WriteAllText(Path.Combine(stage,harnessName),harness,Utf8);
            ConformanceResult Failed(ProcessResult p)
            {
                var status=p.Outcome switch {
                    RunOutcome.StartFailed=>ConformanceStatus.Unavailable,RunOutcome.TimedOut=>ConformanceStatus.TimedOut,
                    RunOutcome.Cancelled=>ConformanceStatus.Cancelled,_=>ConformanceStatus.ExecutionFailed};
                return Empty(status,p.StandardError+"\n"+p.StandardOutput,p.ExitCode);
            }
            if(language=="csharp")
            {
                File.WriteAllText(Path.Combine(stage,"Conformance.csproj"),CsProject,Utf8);
                var build=await runner.RunAsync(new("dotnet",["build","Conformance.csproj","-c","Release","--nologo","--ignore-failed-sources"],stage,TimeSpan.FromSeconds(90),40_000),ct);
                if(!build.ProcessSucceeded||build.OutputTruncated)return Failed(build);
            }
            var process=await runner.RunAsync(new(command,args,stage,TimeSpan.FromSeconds(60),OutputLimit),ct);
            if(!process.ProcessSucceeded)return Failed(process);
            if(process.OutputTruncated)return Empty(ConformanceStatus.NoEvidence,"Truncated runtime output.",process.ExitCode);
            try
            {
                using var doc=JsonDocument.Parse(process.StandardOutput,new JsonDocumentOptions{MaxDepth=4});
                var root=doc.RootElement;
                var version=root.GetProperty("runtimeVersion").GetString();
                var values=root.GetProperty("values");
                if(string.IsNullOrWhiteSpace(version)||version.Length>80||values.ValueKind!=JsonValueKind.Array||values.GetArrayLength()!=PairCount)
                    return Empty(ConformanceStatus.NoEvidence,"Expected exactly 65,536 ordered runtime results and runtime version.",process.ExitCode);
                int i=0,mismatch=0;ConformanceCounterexample? first=null;
                foreach(var item in values.EnumerateArray())
                {
                    var a=i/256;var b=i%256;
                    int? expected=allocation?AllocationOracle(a,b):interval?IntervalOracle(a,b):division?(b==0?null:(a/b)*256+a%b):(a+b<=255?a+b:null);
                    var equal=expected is null?item.ValueKind==JsonValueKind.Null:
                        item.ValueKind==JsonValueKind.Number&&item.TryGetInt32(out var actual)&&actual==expected.Value;
                    if(!equal)
                    {
                        mismatch++;
                        var raw=item.GetRawText();
                        first??=new(a,b,expected,raw.Length>120?raw[..120]+"…":raw);
                    }
                    i++;
                }
                return new(mismatch==0?ConformanceStatus.MatchedFiniteDomain:ConformanceStatus.Mismatch,
                    selected,language,version,source,harnessSha,model,PairCount,i,mismatch,first,
                    Sha(Utf8.GetBytes(process.StandardOutput)),process.ExitCode,timer.Elapsed,
                    "Runtime test of the finite domain, not a formal proof of this implementation.");
            }
            catch(Exception ex) when(ex is JsonException or InvalidOperationException or KeyNotFoundException)
            {return Empty(ConformanceStatus.NoEvidence,"Missing or invalid harness result.",process.ExitCode);}
        }
        finally
        {
            // Stage is a newly generated direct child of the temp directory.
            try{
                if(Directory.Exists(stage)&&Path.GetDirectoryName(stage)==temp.TrimEnd(Path.DirectorySeparatorChar)
                    &&(File.GetAttributes(stage)&FileAttributes.ReparsePoint)==0)Directory.Delete(stage,true);
            }catch(IOException){}catch(UnauthorizedAccessException){}
            gate.Release();
        }
    }
}
