using System.Text.RegularExpressions;

namespace RattleStudio.Core;

// Non-formal framework results deliberately have no Verified state.
public enum TestStatus { Passed, Failed, Incomplete, NoEvidence, Blocked, Cancelled, TimedOut }
public sealed record TestAssessment(TestStatus Status, int? Total = null, int? Passed = null, int? Failed = null, int? Skipped = null);
public interface IFrameworkAdapter
{
    string Id { get; }
    ProcessSpec Plan(string workspace, TimeSpan timeout);
    TestAssessment Assess(ProcessResult result);
}

public sealed class FrameworkAdapters
{
    private readonly IReadOnlyDictionary<string, IFrameworkAdapter> adapters =
        new IFrameworkAdapter[] { new NodeTestAdapter(), new PythonTestAdapter(), new DotNetTestAdapter(), new CypressTestAdapter(), new VitestAdapter(), new MavenTestAdapter() }
        .ToDictionary(a => a.Id, StringComparer.Ordinal);
    public IEnumerable<string> SupportedIds => adapters.Keys.OrderBy(id => id, StringComparer.Ordinal);
    public IFrameworkAdapter Get(string id) => adapters.TryGetValue(id, out var adapter)
        ? adapter : throw new ArgumentException("Unknown framework adapter.");
}

public abstract class TestAdapterBase : IFrameworkAdapter
{
    public abstract string Id { get; }
    public abstract ProcessSpec Plan(string workspace, TimeSpan timeout);
    protected abstract (int? Total, int? Pass, int? Fail, int? Skip) ReadCounts(string output);
    public TestAssessment Assess(ProcessResult result)
    {
        if (result.Outcome == RunOutcome.StartFailed) return new(TestStatus.Blocked);
        if (result.Outcome == RunOutcome.Cancelled) return new(TestStatus.Cancelled);
        if (result.Outcome == RunOutcome.TimedOut) return new(TestStatus.TimedOut);
        if (result.OutputTruncated) return new(result.ProcessSucceeded ? TestStatus.NoEvidence : TestStatus.Failed);
        var (total, pass, fail, skip) = ReadCounts(result.StandardOutput + "\n" + result.StandardError);
        // A process exiting zero without all counts is not enough to claim a test pass.
        if (total is null || pass is null || fail is null || skip is null ||
            total < 0 || pass < 0 || fail < 0 || skip < 0 ||
            (long)pass + fail + skip != total)
            return new(result.ProcessSucceeded ? TestStatus.NoEvidence : TestStatus.Failed);
        var status = !result.ProcessSucceeded || fail > 0 ? TestStatus.Failed
            : total == 0 ? TestStatus.NoEvidence
            : skip > 0 ? TestStatus.Incomplete
            : TestStatus.Passed;
        return new(status, total, pass, fail, skip);
    }

    protected static int? MatchInt(string input, string pattern)
    {
        var matches = Regex.Matches(input, pattern, RegexOptions.Multiline | RegexOptions.CultureInvariant, TimeSpan.FromSeconds(1));
        return matches.Count == 1 && int.TryParse(matches[0].Groups[1].Value, out int value) ? value : null;
    }
}

public sealed class NodeTestAdapter : TestAdapterBase
{
    public override string Id => "node-test";
    public override ProcessSpec Plan(string workspace, TimeSpan timeout) => new("node", new[] { "--test", "--test-reporter=tap" }, workspace, timeout);
    protected override (int?, int?, int?, int?) ReadCounts(string output)
    {
        int? total = MatchInt(output, @"^# tests (\d+)\s*$");
        int? passed = MatchInt(output, @"^# pass (\d+)\s*$");
        int? failed = MatchInt(output, @"^# fail (\d+)\s*$");
        int? skipped = MatchInt(output, @"^# skipped (\d+)\s*$");
        int? todo = MatchInt(output, @"^# todo (\d+)\s*$");
        return (total, passed, failed, skipped + todo);
    }
}

public sealed class PythonTestAdapter : TestAdapterBase
{
    public override string Id => "python-unittest";
    public override ProcessSpec Plan(string workspace, TimeSpan timeout) => new(OperatingSystem.IsWindows() ? "python" : "python3", new[] { "-X", "utf8", "-m", "unittest", "discover" }, workspace, timeout);
    protected override (int?, int?, int?, int?) ReadCounts(string output)
    {
        var total = MatchInt(output, @"^Ran (\d+) tests? in .*");
        // Only support the standard unittest summary for now. Any expected/unexpected failures are indeterminate.
        if (!Regex.IsMatch(output, @"^OK(?: \(skipped=\d+\))?\s*$", RegexOptions.Multiline))
            return (total, null, null, null);
        var skip = MatchInt(output, @"^OK \(skipped=(\d+)\)\s*$") ?? 0;
        return (total, total - skip, 0, skip);
    }
}

public sealed class DotNetTestAdapter : TestAdapterBase
{
    public override string Id => "dotnet-test";
    public override ProcessSpec Plan(string workspace, TimeSpan timeout) => new("dotnet", new[] { "test", "--no-restore", "--logger", "console;verbosity=minimal" }, workspace, timeout);
    protected override (int?, int?, int?, int?) ReadCounts(string output)
    {
        // VSTest single-project summary. Multiple summaries remain NoEvidence until aggregated explicitly.
        var summary = Regex.Matches(output, @"^\s*(?:Passed!|Failed!)\s*-\s*Failed:\s*(\d+),\s*Passed:\s*(\d+),\s*Skipped:\s*(\d+),\s*Total:\s*(\d+)", RegexOptions.Multiline, TimeSpan.FromSeconds(1));
        if (summary.Count == 1 && int.TryParse(summary[0].Groups[1].Value, out int f) &&
            int.TryParse(summary[0].Groups[2].Value, out int p) && int.TryParse(summary[0].Groups[3].Value, out int s) &&
            int.TryParse(summary[0].Groups[4].Value, out int t)) return (t, p, f, s);
        return (null, null, null, null);
    }
}
