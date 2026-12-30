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
        const string own="//build/studio-proof-jobs/job_AbCd1234:studio_lib";
        string FailedRecord(string target=own)=>"RATTLE_PROOF_RECORD "+JsonSerializer.Serialize(new{kind="failed",compilerSha=compiler,stage,sourceSha=source,target,theoremSha="",typingSha="",logPath="/local/test",scope="whole-library",checkedMode="off",buildExit=1});
        string Counterexample(string target=own)=>"ERROR: Checking the theorem of "+target+" failed: (Exit 1): rattle failed: error executing RattleTheorem command\nerror: identity has goals that its tactic doesn't prove\n --> build/studio-proof-jobs/job_AbCd1234/src/lib.rt:2:1\n -- the goal does not follow.\n -- The hypotheses hold, and the goal fails";
        ProcessResult Failure(string log)=>new(RunOutcome.Completed,1,FailedRecord(),log,false,TimeSpan.Zero);
        yield return Case("Rattle observed own theorem counterexample is rejected",()=>Must(Assess(Failure(Counterexample())).Status==RattleProofStatus.Rejected));
        yield return Case("Rattle dependency theorem error cannot reject user proof",()=>Must(Assess(Failure(Counterexample("//library/core:core"))).Status==RattleProofStatus.Indeterminate));
        yield return Case("Rattle own theorem startup error remains indeterminate",()=>Must(Assess(Failure("ERROR: Checking the theorem of "+own+" failed: (Exit 1): rattle failed: error executing RattleTheorem command")).Status==RattleProofStatus.Indeterminate));
        yield return Case("Rattle mismatch diagnostic path cannot reject user proof",()=>Must(Assess(Failure(Counterexample().Replace("job_AbCd1234/src/","job_Other123/src/"))).Status==RattleProofStatus.Indeterminate));
    }
    private static (string,Func<Task>) Case(string name,Action action)=>(name,()=>{action();return Task.CompletedTask;});
    private static void Must(bool valid){if(!valid)throw new Exception("Unexpected Rattle proof classification");}
}
