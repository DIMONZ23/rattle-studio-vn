using RattleStudio.Core;

internal static class StructuredAdapterTests
{
    public static IEnumerable<(string Name,Func<Task> Check)> Cases()
    {
        var vitest=new VitestAdapter();
        var cypress=new CypressTestAdapter();
        var maven=new MavenTestAdapter();
        const string prefix="RATTLE_FRAMEWORK_RESULT ";
        string Marker(string adapter,int total,int pass,int fail,int skip) =>
            prefix+System.Text.Json.JsonSerializer.Serialize(new {adapter,kind="completed",total,passed=pass,failed=fail,skipped=skip});
        var green=Marker("vitest",1,1,0,0);
        yield return Case("structured valid result pass",()=>Must(vitest.Assess(Process(green)).Status==TestStatus.Passed));
        yield return Case("structured successful exit without data is not pass",()=>Must(vitest.Assess(Process("plain output")).Status==TestStatus.NoEvidence));
        yield return Case("structured duplicate result rejected",()=>Must(vitest.Assess(Process(green+"\n"+green)).Status==TestStatus.NoEvidence));
        yield return Case("structured incoherent counts rejected",()=>Must(vitest.Assess(Process(Marker("vitest",4,2,1,0))).Status==TestStatus.NoEvidence));
        yield return Case("structured wrong adapter rejected",()=>Must(cypress.Assess(Process(green)).Status==TestStatus.NoEvidence));
        yield return Case("structured truncated output not pass",()=>Must(vitest.Assess(Process(green,truncated:true)).Status==TestStatus.NoEvidence));
        yield return Case("structured zero exit false positive denied without tests",()=>Must(vitest.Assess(Process(Marker("vitest",0,0,0,0))).Status==TestStatus.NoEvidence));
        yield return Case("structured fail or skip classified",()=>Must(vitest.Assess(Process(Marker("vitest",2,1,1,0),1)).Status==TestStatus.Failed&&vitest.Assess(Process(Marker("vitest",2,1,0,1))).Status==TestStatus.Incomplete));
        yield return Case("structured nonzero exit with all green blocked",()=>Must(vitest.Assess(Process(green,1)).Status==TestStatus.Blocked));
        yield return Case("structured generic Cypress startup error not empty",()=>Must(cypress.Assess(Process(prefix+"""{"adapter":"cypress-e2e","kind":"blocked","detail":"Could not find Cypress test run results"}""",1)).Status==TestStatus.Blocked));
        yield return Case("maven exact aggregate required",()=>{
            var p=Process("[INFO] Tests run: 1, Failures: 0, Errors: 0, Skipped: 0, Time elapsed: 0.05 s -- in Sample\n[INFO] Results:\n[INFO] Tests run: 1, Failures: 0, Errors: 0, Skipped: 0\n");
            Must(maven.Assess(p).Status==TestStatus.Passed&&maven.Assess(p).Total==1);
        });
        yield return Case("maven multi-module summaries do not pretend one total",()=>Must(maven.Assess(Process("[INFO] Tests run: 1, Failures: 0, Errors: 0, Skipped: 0\n[INFO] Tests run: 1, Failures: 0, Errors: 0, Skipped: 0\n")).Status==TestStatus.NoEvidence));
    }
    private static ProcessResult Process(string output,int exit=0,bool truncated=false)=>new(RunOutcome.Completed,exit,output,"",truncated,TimeSpan.Zero);
    private static (string,Func<Task>) Case(string name,Action check)=>(name,()=>{check();return Task.CompletedTask;});
    private static void Must(bool valid){if(!valid)throw new Exception("Unexpected framework result");}
}
