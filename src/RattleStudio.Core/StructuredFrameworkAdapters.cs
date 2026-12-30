using System.Text.Json;

namespace RattleStudio.Core;

/// <summary>Only a complete, coherent structured result from the runner can count as a test pass.</summary>
public abstract class StructuredFrameworkAdapter : IFrameworkAdapter
{
    protected const string Prefix = "RATTLE_FRAMEWORK_RESULT ";
    public abstract string Id { get; }
    protected abstract string Script { get; }
    protected virtual bool IsEmptyBlocked(JsonElement root, ProcessResult result) => false;

    public ProcessSpec Plan(string workspace, TimeSpan timeout) =>
        new("node", ["--input-type=commonjs", "-e", Script], workspace, timeout, 128000);

    public TestAssessment Assess(ProcessResult result)
    {
        if (result.Outcome == RunOutcome.StartFailed) return new(TestStatus.Blocked);
        if (result.Outcome == RunOutcome.Cancelled) return new(TestStatus.Cancelled);
        if (result.Outcome == RunOutcome.TimedOut) return new(TestStatus.TimedOut);
        if (result.OutputTruncated) return new(TestStatus.NoEvidence);
        var lines = result.StandardOutput.Split('\n').Select(s=>s.TrimEnd('\r')).Where(s=>s.StartsWith(Prefix,StringComparison.Ordinal)).ToArray();
        if (lines.Length!=1) return new(result.ProcessSucceeded?TestStatus.NoEvidence:TestStatus.Blocked);
        try
        {
            using var doc = JsonDocument.Parse(lines[0][Prefix.Length..]);
            var root = doc.RootElement;
            if(root.GetProperty("adapter").GetString()!=Id) return new(TestStatus.NoEvidence);
            var kind=root.GetProperty("kind").GetString();
            if(kind=="blocked") return IsEmptyBlocked(root,result)?new(TestStatus.NoEvidence,0,0,0,0):new(TestStatus.Blocked);
            if(kind=="empty") return new(TestStatus.NoEvidence,0,0,0,0);
            if(kind!="completed") return new(TestStatus.NoEvidence);
            int total=root.GetProperty("total").GetInt32(), pass=root.GetProperty("passed").GetInt32(),
                fail=root.GetProperty("failed").GetInt32(), skip=root.GetProperty("skipped").GetInt32();
            if(total<0||pass<0||fail<0||skip<0||(long)pass+fail+skip!=total) return new(TestStatus.NoEvidence);
            var status=total==0?TestStatus.NoEvidence:fail>0?TestStatus.Failed:
                !result.ProcessSucceeded?TestStatus.Blocked:skip>0?TestStatus.Incomplete:TestStatus.Passed;
            return new(status,total,pass,fail,skip);
        }
        catch(Exception ex) when(ex is JsonException or InvalidOperationException or KeyNotFoundException or FormatException or OverflowException)
        { return new(TestStatus.NoEvidence); }
    }
}

public sealed class CypressTestAdapter : StructuredFrameworkAdapter
{
    public override string Id => "cypress-e2e";
    protected override bool IsEmptyBlocked(JsonElement root, ProcessResult result) =>
        root.TryGetProperty("detail",out var detail) && detail.GetString()=="Could not find Cypress test run results" &&
        result.StandardOutput.Contains("Can't run because no spec files were found.",StringComparison.Ordinal);
    protected override string Script => """
        const fs=require('node:fs'), os=require('node:os'), path=require('node:path');
        const emit=(kind, extra={})=>console.log('RATTLE_FRAMEWORK_RESULT '+JSON.stringify({adapter:'cypress-e2e',kind,...extra}));
        (async()=>{
          try {
            const cypress=require('cypress');
            // Local e2e only; never record to a third-party service.
            const r=await cypress.run({project:process.cwd(),testingType:'e2e',record:false,headed:false});
            if(!r || r.failures || !Array.isArray(r.runs)) {
              const detail=String(r?.message||'Cypress runner returned no completed result');
              const empty=/no spec files (were )?found|no specs found/i.test(detail);
              emit(empty?'empty':'blocked',{detail:detail.slice(0,1000)});process.exitCode=1;return;
            }
            if(r.runs.some(run=>run.error)) {emit('blocked',{detail:'One or more specs did not run successfully'});process.exitCode=1;return;}
            const total=r.totalTests, passed=r.totalPassed, failed=r.totalFailed, skipped=r.totalPending+r.totalSkipped;
            if(![total,passed,failed,skipped].every(Number.isSafeInteger)||total!==passed+failed+skipped) {
              emit('blocked',{detail:'Incomplete Cypress result counts'});process.exitCode=1;return;
            }
            const tests=r.runs.flatMap(run=>(run.tests||[]).map(t=>({spec:run.spec?.relative||run.spec?.name||'',title:t.title,state:t.state})));
            const meta={total,passed,failed,skipped,version:r.cypressVersion,browser:r.browserName,tests:tests.slice(0,100)};
            const folder=fs.mkdtempSync(path.join(os.tmpdir(),'rattle-cypress-'));
            const report=path.join(folder,'summary.json');
            fs.writeFileSync(report,JSON.stringify({...meta,tests}),{encoding:'utf8',flag:'wx'});
            emit(total?'completed':'empty',{...meta,report});
            process.exitCode=failed?1:0;
          } catch(e) {
            const detail=String(e?.message||e);
            emit(/no spec files (were )?found|no specs found/i.test(detail)?'empty':'blocked',{detail:detail.slice(0,1000)});process.exitCode=1;
          }
        })();
        """;
}

public sealed class VitestAdapter : StructuredFrameworkAdapter
{
    public override string Id => "vitest";
    protected override string Script => """
        const fs=require('node:fs'),os=require('node:os'),path=require('node:path'),cp=require('node:child_process');
        const emit=(kind,extra={})=>console.log('RATTLE_FRAMEWORK_RESULT '+JSON.stringify({adapter:'vitest',kind,...extra}));
        try {
          const pkgFile=require.resolve('vitest/package.json'), pkg=JSON.parse(fs.readFileSync(pkgFile,'utf8'));
          const cli=path.resolve(path.dirname(pkgFile),typeof pkg.bin==='string'?pkg.bin:pkg.bin.vitest);
          const folder=fs.mkdtempSync(path.join(os.tmpdir(),'rattle-vitest-'));
          const report=path.join(folder,'result.json');
          const child=cp.spawnSync(process.execPath,[cli,'run','--reporter=json','--outputFile='+report,'--passWithNoTests','--maxWorkers=2'],{cwd:process.cwd(),encoding:'utf8',maxBuffer:1024*1024,windowsHide:true});
          if(child.stdout)process.stdout.write(child.stdout.slice(0,40000)+'\n');
          if(child.stderr)process.stderr.write(child.stderr.slice(0,40000)+'\n');
          if(child.error||child.signal||child.status===null) {emit('blocked',{detail:'Vitest process did not complete',report});process.exitCode=1;}
          else if(!fs.existsSync(report)){
            // A successful explicit no-tests run may intentionally produce no report.
            const empty=child.status===0&&/no test files found/i.test((child.stdout||'')+(child.stderr||''));
            emit(empty?'empty':'blocked',{detail:'No fresh Vitest JSON report',report});process.exitCode=empty?0:1;
          } else {
            if(fs.statSync(report).size>16*1024*1024)throw Error('Report size exceeds limit');
            const r=JSON.parse(fs.readFileSync(report,'utf8'));
            if(!Array.isArray(r.testResults))throw Error('Invalid testResults');
            const tests=r.testResults.flatMap(s=>(s.assertionResults||[]).map(t=>({spec:path.relative(process.cwd(),s.name),title:t.fullName||t.title,state:t.status})));
            const total=r.numTotalTests,passed=r.numPassedTests,failed=r.numFailedTests;
            const skipped=r.numPendingTests+(r.numTodoTests||0);
            const states=tests.map(t=>t.state);
            const countsMatch=[total,passed,failed,skipped].every(Number.isSafeInteger)&&total===passed+failed+skipped&&
              tests.length===total&&states.filter(s=>s==='passed').length===passed&&states.filter(s=>s==='failed').length===failed&&
              states.filter(s=>['pending','skipped','todo','disabled'].includes(s)).length===skipped;
            if(!countsMatch||r.testResults.some(s=>s.status==='failed'&&!(s.assertionResults||[]).some(t=>t.status==='failed'))||
                (child.status!==0&&failed===0)) {
              emit('blocked',{detail:'Incomplete suite or startup failure',report});process.exitCode=1;
            } else {
              emit(total?'completed':'empty',{total,passed,failed,skipped,version:pkg.version,report,tests:tests.slice(0,100)});
              process.exitCode=child.status;
            }
          }
        } catch(e) {emit('blocked',{detail:String(e?.message||e).slice(0,1000)});process.exitCode=1;}
        """;
}
