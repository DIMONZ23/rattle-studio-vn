using System.Threading.Channels;

namespace RattleStudio.Core;

public enum JobPhase { Queued, Running, Finished }
public sealed record JobSnapshot(Guid Id, string Workspace, string AdapterId, JobPhase Phase,
    DateTimeOffset CreatedAt, DateTimeOffset? StartedAt = null, DateTimeOffset? FinishedAt = null,
    TestAssessment? Assessment = null, ProcessResult? Process = null, string? Error = null);

/// <summary>Bounded queue for trusted local test jobs. No command-line input from API callers.</summary>
public sealed class JobScheduler : IAsyncDisposable
{
    private sealed class Entry(JobSnapshot initial, IFrameworkAdapter? adapter, ProcessSpec? spec)
    {
        public JobSnapshot Snapshot = initial;
        public readonly IFrameworkAdapter? Adapter = adapter;
        public readonly ProcessSpec? Spec = spec;
        public readonly CancellationTokenSource Cancellation = new();
    }

    private readonly object gate = new();
    private readonly WorkspaceCatalog catalog;
    private readonly FrameworkAdapters adapters = new();
    private readonly Channel<Entry> channel;
    private readonly Dictionary<Guid, Entry> jobs = new();
    private readonly Task[] workers;
    private readonly int historyLimit;
    private readonly TimeSpan timeout;
    private readonly Func<ProcessSpec, CancellationToken, Task<ProcessResult>> execute;
    private bool stopping;
    private readonly JobHistoryStore? historyStore;
    public bool HistoryAvailable { get { lock (gate) return historyStore?.Available == true; } }
    private void Persist() => historyStore?.Save(jobs.Values.Select(x=>x.Snapshot),historyLimit);

    public JobScheduler(WorkspaceCatalog catalog, int parallelism = 2, int queueCapacity = 16,
        int historyLimit = 100, TimeSpan? timeout = null,
        Func<ProcessSpec, CancellationToken, Task<ProcessResult>>? execute = null, JobHistoryStore? historyStore = null)
    {
        ArgumentNullException.ThrowIfNull(catalog);
        if (parallelism < 1 || queueCapacity < 1 || historyLimit < parallelism + queueCapacity)
            throw new ArgumentOutOfRangeException(nameof(parallelism));
        this.catalog = catalog;
        this.historyLimit = historyLimit;
        this.timeout = timeout ?? TimeSpan.FromMinutes(2);
        if (this.timeout <= TimeSpan.Zero) throw new ArgumentOutOfRangeException(nameof(timeout));
        this.execute = execute ?? new ProcessRunner().RunAsync;
        this.historyStore=historyStore;
        if(historyStore is not null) foreach(var snapshot in historyStore.Load(historyLimit)) { var entry=new Entry(snapshot,null,null); entry.Cancellation.Dispose(); jobs.Add(snapshot.Id,entry); }
        channel = Channel.CreateBounded<Entry>(new BoundedChannelOptions(queueCapacity) {
            FullMode = BoundedChannelFullMode.Wait, SingleReader = parallelism == 1, SingleWriter = false
        });
        workers = Enumerable.Range(0, parallelism).Select(_ => WorkAsync()).ToArray();
    }

    /// <returns>A queued job snapshot, or null when the scheduler is full or shutting down.</returns>
    public JobSnapshot? Submit(string workspace, string adapterId)
    {
        var adapter = adapters.Get(adapterId);
        var spec = adapter.Plan(catalog.Resolve(workspace), timeout);
        var initial = new JobSnapshot(Guid.NewGuid(), workspace, adapterId, JobPhase.Queued, DateTimeOffset.UtcNow);
        lock (gate)
        {
            if (stopping) return null;
            // Keep active jobs; prune only completed records when the history reaches its bound.
            while (jobs.Count >= historyLimit)
            {
                var former = jobs.Values.Where(x => x.Snapshot.Phase == JobPhase.Finished)
                    .OrderBy(x => x.Snapshot.FinishedAt).FirstOrDefault();
                if (former is null) return null;
                jobs.Remove(former.Snapshot.Id);
            }
            var entry = new Entry(initial, adapter, spec);
            if (!channel.Writer.TryWrite(entry)) { entry.Cancellation.Dispose(); return null; }
            jobs.Add(initial.Id, entry);
            Persist();
            return initial;
        }
    }

    public JobSnapshot? Get(Guid id) { lock (gate) return jobs.TryGetValue(id, out var e) ? e.Snapshot : null; }
    public IReadOnlyList<JobSnapshot> List() { lock (gate) return jobs.Values.Select(x => x.Snapshot).OrderByDescending(x => x.CreatedAt).ToArray(); }

    public bool Cancel(Guid id)
    {
        lock (gate)
        {
            if (!jobs.TryGetValue(id, out var entry) || entry.Snapshot.Phase == JobPhase.Finished) return false;
            if (entry.Snapshot.Phase == JobPhase.Queued)
                entry.Snapshot = entry.Snapshot with { Phase = JobPhase.Finished, FinishedAt = DateTimeOffset.UtcNow, Assessment = new(TestStatus.Cancelled) };
            entry.Cancellation.Cancel();
            Persist();
            return true;
        }
    }

    private async Task WorkAsync()
    {
        await foreach (var entry in channel.Reader.ReadAllAsync().ConfigureAwait(false))
        {
            lock (gate)
            {
                if (entry.Snapshot.Phase == JobPhase.Finished)
                {
                    // Queued cancellation has already produced the outcome.
                    entry.Cancellation.Dispose();
                    continue;
                }
                entry.Snapshot = entry.Snapshot with { Phase = JobPhase.Running, StartedAt = DateTimeOffset.UtcNow };
            }
            ProcessResult? result = null;
            TestAssessment assessment;
            string? error = null;
            try
            {
                result = await execute(entry.Spec!, entry.Cancellation.Token).ConfigureAwait(false);
                assessment = entry.Adapter!.Assess(result);
            }
            catch (OperationCanceledException) { assessment = new(TestStatus.Cancelled); }
            catch (Exception ex)
            {
                assessment = new(TestStatus.Blocked);
                // Limit diagnostic length; unexpected infrastructure errors cannot count as PASS.
                error = ex.Message[..Math.Min(ex.Message.Length, 2000)];
            }
            lock (gate)
            {
                entry.Snapshot = entry.Snapshot with {
                    Phase = JobPhase.Finished, FinishedAt = DateTimeOffset.UtcNow,
                    Assessment = assessment, Process = result, Error = error
                };
                Persist();
                entry.Cancellation.Dispose();
            }
        }
    }

    public async ValueTask DisposeAsync()
    {
        lock (gate)
        {
            if (!stopping)
            {
                stopping = true;
                foreach (var entry in jobs.Values.Where(x => x.Snapshot.Phase != JobPhase.Finished))
                {
                    if (entry.Snapshot.Phase == JobPhase.Queued)
                        entry.Snapshot = entry.Snapshot with { Phase = JobPhase.Finished, FinishedAt = DateTimeOffset.UtcNow, Assessment = new(TestStatus.Cancelled) };
                    entry.Cancellation.Cancel();
                }
                Persist();
                channel.Writer.TryComplete();
            }
        }
        await Task.WhenAll(workers).ConfigureAwait(false);
        historyStore?.Dispose();
    }
}
