using RattleStudio.Core;
if(args.Length!=1) {Console.Error.WriteLine("Usage: integration <fixture root>");return 2;}
var catalog=new WorkspaceCatalog(Path.GetFullPath(args[0]));
var options=new AnTTOptions(Environment.GetEnvironmentVariable("RATTLE_STUDIO_ANTT_EXECUTABLE"),Environment.GetEnvironmentVariable("RATTLE_STUDIO_ANTT_WSL_DISTRO"),Environment.GetEnvironmentVariable("RATTLE_STUDIO_ANTT_WSL_USER"));
var engine=new AnTTProofEngine(catalog,options);
int pass=0,fail=0;
void Check(string name,bool ok){Console.WriteLine($"{(ok?"PASS":"FAIL")} {name}");if(ok)pass++;else fail++;}
var probe=await engine.ProbeAsync();
Check("real AnTT probe; full Rattle not claimed",probe.AnTTReady&&!probe.RattleCompilerReady);
foreach(var (workspace,expected) in new[]{
    ("antt-good",ProofStatus.AcceptedClean),("antt-bad",ProofStatus.Rejected),("antt-hole",ProofStatus.Rejected)})
{
    var actual=await engine.CheckAsync(workspace,"Lib.antt");
    Check($"real {workspace}: {actual.Assessment.Status}, verdict={actual.Assessment.Verdict}, exit={actual.ExitCode}",actual.Assessment.Status==expected);
    foreach(var d in actual.Assessment.Diagnostics)Console.WriteLine($"  {d.Kind} at {d.Line}:{d.Column} — {d.Message}");
}
var invalid=await engine.CheckAsync("antt-invalid-project","Lib.antt");
Check("real invalid project reports NoModule, never proof",invalid.Assessment.Status==ProofStatus.Indeterminate&&invalid.Assessment.Diagnostics.Any(d=>d.Kind=="NoModule"));
try{await engine.CheckAsync("antt-good","../antt-bad/Lib.antt");Check("traversal rejected",false);}catch(ArgumentException){Check("traversal rejected",true);}
var unavailable=await new AnTTProofEngine(catalog,new AnTTOptions(null)).CheckAsync("antt-good","Lib.antt");
Check("unconfigured checker never passes",unavailable.Assessment.Status==ProofStatus.Unavailable);
var empty=AnTTProofEngine.Assess(new ProcessResult(RunOutcome.Completed,0,"{}","",false,TimeSpan.Zero));
Check("exit 0 without evidence never passes",empty.Status==ProofStatus.Indeterminate);
Console.WriteLine($"ANTT INTEGRATION TOTAL {pass+fail} PASS {pass} FAIL {fail}");
return fail==0?0:1;
