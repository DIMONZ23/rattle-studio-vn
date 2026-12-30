using RattleStudio.Core;
using System.Text.Json;

internal static class RattleProofAssessmentTests
{
    public static IEnumerable<(string Name,Func<Task> Check)> Cases()
    {
        string compiler=new('a',64), source=new('b',64), theorem=new('c',64), typing=new('d',64);
        const string stage="stage2";
        string Record(string sha,string? t,string? ty,int exit=0,string scope="whole-library") =>
            "RATTLE_PROOF_RECORD "+JsonSerializer.Serialize(new{kind="checked",compilerSha=sha,stage,sourceSha=source,target="//build/studio-proof-jobs/job_a:studio_lib",theoremSha=t,typingSha=ty,logPath="/local/test",scope,checkedMode="off",buildExit=exit});
        ProcessResult Process(string output,int exit=0,bool truncated=false)=>new(RunOutcome.Completed,exit,output,"",truncated,TimeSpan.Zero);
        RattleProofResult Assess(ProcessResult process)=>RattleProofEngine.Assess(process,compiler,stage,source);
        yield return Case("Rattle scope classifier requires both proof artifacts",()=>Must(Assess(Process(Record(compiler,theorem,typing))).Status==RattleProofStatus.CheckedLibrary));
        yield return Case("Rattle exit 0 missing typing is indeterminate",()=>Must(Assess(Process(Record(compiler,theorem,null))).Status==RattleProofStatus.Indeterminate));
        yield return Case("Rattle compiler identity mismatch is indeterminate",()=>Must(Assess(Process(Record(new string('e',64),theorem,typing))).Status==RattleProofStatus.Indeterminate));
        yield return Case("Rattle partial scope is indeterminate",()=>Must(Assess(Process(Record(compiler,theorem,typing,scope:"partial"))).Status==RattleProofStatus.Indeterminate));
        yield return Case("Rattle nonzero exit cannot verify",()=>Must(Assess(Process(Record(compiler,theorem,typing,1),1)).Status==RattleProofStatus.Indeterminate));
        yield return Case("Rattle absent evidence never verified",()=>Must(Assess(Process("build success")).Status==RattleProofStatus.Indeterminate));
        yield return Case("Rattle truncated evidence never verified",()=>Must(Assess(Process(Record(compiler,theorem,typing),truncated:true)).Status==RattleProofStatus.Indeterminate));
        yield return Case("Rattle timeout not rejection",()=>Must(Assess(Process("",124)).Status==RattleProofStatus.TimedOut));
    }
    private static (string,Func<Task>) Case(string name,Action action)=>(name,()=>{action();return Task.CompletedTask;});
    private static void Must(bool valid){if(!valid)throw new Exception("Unexpected Rattle proof classification");}
}
