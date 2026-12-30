using RattleStudio.Core;

internal static class Module03Tests
{
    public static IEnumerable<(string Name, Func<Task> Check)> Cases()
    {
        yield return ("scheduler actual node test through real adapter", () => InWorkspace(async (root, dir) => {
            await File.WriteAllTextAsync(Path.Combine(dir,"example.test.cjs"),"const {test}=require('node:test'); const a=require('node:assert/strict'); test('actual',()=>a.equal(5*5,25));");
            await using var scheduler = new JobScheduler(new WorkspaceCatalog(root), parallelism: 1);
            var job = scheduler.Submit("sample","node-test") ?? throw new Exception("Queue rejected");
            var finished = await Finished(scheduler, job.Id);
            Equal(TestStatus.Passed, finished.Assessment?.Status);
            Equal(1, finished.Assessment?.Total);
        }));
        yield return ("scheduler bounded queue and single worker (controlled executor)", () => InWorkspace(async (root, dir) => {
            var entered = new TaskCompletionSource(TaskCreationOptions.RunContinuationsAsynchronously);
            var release = new TaskCompletionSource(TaskCreationOptions.RunContinuationsAsynchronously);
            int started = 0;
            async Task<ProcessResult> Execute(ProcessSpec spec, CancellationToken ct) {
                if (Interlocked.Increment(ref started) == 1) entered.SetResult();
                await release.Task.WaitAsync(ct);
                return Passed();
            }
            await using var scheduler = new JobScheduler(new WorkspaceCatalog(root), 1, 1, 10, execute: Execute);
            var first=scheduler.Submit("sample","node-test") ?? throw new Exception("First rejected");
            await entered.Task.WaitAsync(TimeSpan.FromSeconds(3));
            var second=scheduler.Submit("sample","node-test") ?? throw new Exception("Second rejected");
            Equal(JobPhase.Queued,scheduler.Get(second.Id)?.Phase);
            Equal(1,Volatile.Read(ref started));
            if (scheduler.Submit("sample","node-test") != null) throw new Exception("Queue overflow");
            release.SetResult();
            Equal(TestStatus.Passed,(await Finished(scheduler,first.Id)).Assessment?.Status);
            Equal(TestStatus.Passed,(await Finished(scheduler,second.Id)).Assessment?.Status);
        }));
        yield return ("scheduler queued cancellation and running cancellation (controlled executor)", () => InWorkspace(async (root, dir) => {
            var entered=new TaskCompletionSource(TaskCreationOptions.RunContinuationsAsynchronously);
            int started=0;
            async Task<ProcessResult> Execute(ProcessSpec spec,CancellationToken ct) {
                Interlocked.Increment(ref started); entered.TrySetResult(); await Task.Delay(Timeout.InfiniteTimeSpan,ct); return Passed();
            }
            await using var scheduler=new JobScheduler(new WorkspaceCatalog(root),1,1,10,execute:Execute);
            var first=scheduler.Submit("sample","node-test") ?? throw new Exception("First rejected");
            await entered.Task.WaitAsync(TimeSpan.FromSeconds(3));
            var second=scheduler.Submit("sample","node-test") ?? throw new Exception("Second rejected");
            Equal(true,scheduler.Cancel(second.Id));
            Equal(TestStatus.Cancelled,(await Finished(scheduler,second.Id)).Assessment?.Status);
            Equal(true,scheduler.Cancel(first.Id));
            Equal(TestStatus.Cancelled,(await Finished(scheduler,first.Id)).Assessment?.Status);
            Equal(false,scheduler.Cancel(first.Id));
            Equal(1,Volatile.Read(ref started));
        }));
        yield return ("scheduler bounds parallel jobs at two (controlled executor)", () => InWorkspace(async (root,dir) => {
            var entered=new TaskCompletionSource(TaskCreationOptions.RunContinuationsAsynchronously);
            var release=new TaskCompletionSource(TaskCreationOptions.RunContinuationsAsynchronously);
            int active=0, max=0;
            async Task<ProcessResult> Execute(ProcessSpec spec,CancellationToken ct) {
                int value=Interlocked.Increment(ref active);
                lock (entered) { max=Math.Max(max,value); if (max==2) entered.TrySetResult(); }
                try { await release.Task.WaitAsync(ct); return Passed(); } finally { Interlocked.Decrement(ref active); }
            }
            await using var scheduler=new JobScheduler(new WorkspaceCatalog(root),2,4,10,execute:Execute);
            var jobs=Enumerable.Range(0,4).Select(_=>scheduler.Submit("sample","node-test") ?? throw new Exception("Queue rejected")).ToArray();
            await entered.Task.WaitAsync(TimeSpan.FromSeconds(3)); Equal(2,Volatile.Read(ref active));
            release.SetResult();
            foreach(var job in jobs) Equal(TestStatus.Passed,(await Finished(scheduler,job.Id)).Assessment?.Status);
            Equal(2,max);
        }));
        yield return ("scheduler infrastructure exception blocked, never passed", () => InWorkspace(async(root,dir)=>{
            await using var scheduler=new JobScheduler(new WorkspaceCatalog(root),1,1,3,execute:(_,_)=>throw new InvalidOperationException("executor unavailable"));
            var job=scheduler.Submit("sample","node-test") ?? throw new Exception("Queue rejected");
            var outcome=await Finished(scheduler,job.Id);
            Equal(TestStatus.Blocked,outcome.Assessment?.Status); Equal("executor unavailable",outcome.Error);
        }));
        yield return ("scheduler prunes only finished history", () => InWorkspace(async(root,dir)=>{
            await using var scheduler=new JobScheduler(new WorkspaceCatalog(root),1,1,2,execute:(_,_)=>Task.FromResult(Passed()));
            var a=scheduler.Submit("sample","node-test") ?? throw new Exception("Queue rejected"); await Finished(scheduler,a.Id);
            var b=scheduler.Submit("sample","node-test") ?? throw new Exception("Queue rejected"); await Finished(scheduler,b.Id);
            var c=scheduler.Submit("sample","node-test") ?? throw new Exception("Queue rejected"); await Finished(scheduler,c.Id);
            Equal(2,scheduler.List().Count); Equal<JobSnapshot?>(null,scheduler.Get(a.Id));
        }));
    }

    private static ProcessResult Passed() => new(RunOutcome.Completed,0,"# tests 1\n# pass 1\n# fail 0\n# skipped 0\n# todo 0","",false,TimeSpan.Zero);
    private static async Task<JobSnapshot> Finished(JobScheduler scheduler,Guid id)
    {
        using var timeout=new CancellationTokenSource(TimeSpan.FromSeconds(15));
        while(true) {
            var status=scheduler.Get(id) ?? throw new Exception("Job disappeared");
            if(status.Phase==JobPhase.Finished)return status;
            await Task.Delay(20,timeout.Token);
        }
    }
    private static void Equal<T>(T expected,T actual) { if(!EqualityComparer<T>.Default.Equals(expected,actual)) throw new Exception($"Expected {expected}, got {actual}"); }
    private static async Task InWorkspace(Func<string,string,Task> run)
    {
        var root=Path.Combine(Path.GetTempPath(),"rattle-studio-scheduler-"+Guid.NewGuid().ToString("N")); var dir=Path.Combine(root,"sample");
        Directory.CreateDirectory(dir);
        try { await run(root,dir); } finally { Directory.Delete(root,recursive:true); }
    }
}
