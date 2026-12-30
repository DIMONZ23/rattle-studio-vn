using System.ComponentModel;
using System.Diagnostics;
using System.Text;

namespace RattleStudio.Core;

/// <summary>Execution outcome only. Exit code 0 never by itself means a formal proof.</summary>
public enum RunOutcome { Completed, TimedOut, Cancelled, StartFailed }

public sealed record ProcessSpec(string FileName, IReadOnlyList<string> Arguments,
    string WorkingDirectory, TimeSpan Timeout, int MaxOutputChars = 64_000);

public sealed record ProcessResult(RunOutcome Outcome, int? ExitCode, string StandardOutput,
    string StandardError, bool OutputTruncated, TimeSpan Duration)
{
    public bool ProcessSucceeded => Outcome == RunOutcome.Completed && ExitCode == 0;
}

/// <summary>Runs trusted local tools. This is not a security sandbox.</summary>
public sealed class ProcessRunner
{
    public async Task<ProcessResult> RunAsync(ProcessSpec spec, CancellationToken cancellationToken = default)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(spec.FileName);
        ArgumentNullException.ThrowIfNull(spec.Arguments);
        if (!Path.IsPathFullyQualified(spec.WorkingDirectory) || !Directory.Exists(spec.WorkingDirectory))
            throw new ArgumentException("Working directory must be an existing absolute path.");
        if (spec.Timeout <= TimeSpan.Zero || spec.MaxOutputChars < 1)
            throw new ArgumentOutOfRangeException(nameof(spec));
        var clock = Stopwatch.StartNew();
        if (cancellationToken.IsCancellationRequested)
            return new(RunOutcome.Cancelled, null, "", "", false, clock.Elapsed);
        using var process = new Process();
        process.StartInfo = new ProcessStartInfo
        {
            FileName = spec.FileName, WorkingDirectory = spec.WorkingDirectory,
            UseShellExecute = false, RedirectStandardOutput = true, RedirectStandardError = true,
            // Supported runners emit UTF-8; Windows console code pages (for example CP932)
            // must not reinterpret those bytes, especially for Vietnamese/Japanese diagnostics.
            StandardOutputEncoding = Encoding.UTF8, StandardErrorEncoding = Encoding.UTF8,
            CreateNoWindow = true
        };
        foreach (var argument in spec.Arguments) process.StartInfo.ArgumentList.Add(argument);
        try { if (!process.Start()) return new(RunOutcome.StartFailed, null, "", "Unable to start process.", false, clock.Elapsed); }
        catch (Exception ex) when (ex is Win32Exception or InvalidOperationException)
        { return new(RunOutcome.StartFailed, null, "", ex.Message, false, clock.Elapsed); }

        using var timeout = new CancellationTokenSource(spec.Timeout);
        using var linked = CancellationTokenSource.CreateLinkedTokenSource(timeout.Token, cancellationToken);
        using var drain = new CancellationTokenSource();
        var stdout = ReadBoundedAsync(process.StandardOutput, spec.MaxOutputChars, drain.Token);
        var stderr = ReadBoundedAsync(process.StandardError, spec.MaxOutputChars, drain.Token);
        var outcome = RunOutcome.Completed;
        try { await process.WaitForExitAsync(linked.Token).ConfigureAwait(false); }
        catch (OperationCanceledException)
        {
            outcome = cancellationToken.IsCancellationRequested ? RunOutcome.Cancelled : RunOutcome.TimedOut;
            try { if (!process.HasExited) process.Kill(entireProcessTree: true); }
            catch (InvalidOperationException) { /* exit race */ }
            catch (Win32Exception) { /* outcome remains non-success */ }
        }
        // Do not let descendants retaining an inherited pipe hang the runner forever.
        drain.CancelAfter(TimeSpan.FromSeconds(2));
        var streams = await Task.WhenAll(stdout, stderr).ConfigureAwait(false);
        var exitCode = process.HasExited ? process.ExitCode : (int?)null;
        return new(outcome, exitCode, streams[0].Text, streams[1].Text,
            streams.Any(s => s.Truncated), clock.Elapsed);
    }

    private static async Task<(string Text, bool Truncated)> ReadBoundedAsync(
        StreamReader reader, int limit, CancellationToken cancellationToken)
    {
        var text = new StringBuilder(Math.Min(limit, 4096));
        var buffer = new char[4096];
        bool truncated = false;
        try
        {
            while (true)
            {
                int count = await reader.ReadAsync(buffer.AsMemory(), cancellationToken).ConfigureAwait(false);
                if (count == 0) break;
                int take = Math.Min(count, limit - text.Length);
                if (take > 0) text.Append(buffer, 0, take);
                if (take < count) truncated = true;
            }
        }
        catch (OperationCanceledException) { truncated = true; }
        return (text.ToString(), truncated);
    }
}
