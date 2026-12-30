using RattleStudio.Core;

if (args.Length > 0 && args[0] == "--child")
{
    switch (args[1])
    {
        case "echo": Console.Write(args[2]); Console.Error.Write("stderr"); return 0;
        case "utf8":
            Console.OpenStandardOutput().Write(System.Text.Encoding.UTF8.GetBytes("Đã tải dữ liệu mẫu"));
            Console.OpenStandardError().Write(System.Text.Encoding.UTF8.GetBytes("Thiếu mục kiểm tra — 確認する"));
            return 0;
        case "fail": Console.Error.Write("expected failure"); return 7;
        case "large": Console.Write(new string('x', 80000)); Console.Error.Write(new string('y', 80000)); return 0;
        case "sleep": await Task.Delay(TimeSpan.FromSeconds(30)); return 0;
        default: return 1;
    }
}

var runner = new ProcessRunner();
var folder = Directory.GetCurrentDirectory();
var dll = typeof(Program).Assembly.Location;
ProcessSpec Child(string mode, TimeSpan timeout, params string[] values) =>
    new("dotnet", new[] { dll, "--child", mode }.Concat(values).ToArray(), folder, timeout, 1024);
var normal = TimeSpan.FromSeconds(10);
var cases = new List<(string Name, Func<Task> Check)>
{
    ("real process exit and exact arguments", async () => {
        var input = "space ; & | $(not-a-shell) \"quoted\"";
        var r = await runner.RunAsync(Child("echo", normal, input));
        Assert(r.ProcessSucceeded && r.StandardOutput == input && r.StandardError == "stderr");
    }),
    ("UTF-8 child stdout and stderr are preserved", async () => {
        var r = await runner.RunAsync(Child("utf8", normal));
        Assert(r.ProcessSucceeded && !r.OutputTruncated && r.StandardOutput == "Đã tải dữ liệu mẫu" &&
               r.StandardError == "Thiếu mục kiểm tra — 確認する");
    }),
    ("nonzero exit is not success", async () => {
        var r = await runner.RunAsync(Child("fail", normal));
        Assert(r.Outcome == RunOutcome.Completed && r.ExitCode == 7 && !r.ProcessSucceeded && r.StandardError.Contains("expected failure"));
    }),
    ("bounded stdout and stderr", async () => {
        var r = await runner.RunAsync(Child("large", normal));
        Assert(r.ProcessSucceeded && r.OutputTruncated && r.StandardOutput.Length == 1024 && r.StandardError.Length == 1024);
    }),
    ("timeout stops long command", async () => {
        var r = await runner.RunAsync(Child("sleep", TimeSpan.FromMilliseconds(300)));
        Assert(r.Outcome == RunOutcome.TimedOut && !r.ProcessSucceeded && r.Duration < TimeSpan.FromSeconds(5));
    }),
    ("cancelled command", async () => {
        using var cancel = new CancellationTokenSource(300);
        var r = await runner.RunAsync(Child("sleep", normal), cancel.Token);
        Assert(r.Outcome == RunOutcome.Cancelled && !r.ProcessSucceeded && r.Duration < TimeSpan.FromSeconds(5));
    }),
    ("already cancelled does not launch", async () => {
        using var cancel = new CancellationTokenSource();
        cancel.Cancel();
        var r = await runner.RunAsync(Child("echo", normal, "not run"), cancel.Token);
        Assert(r.Outcome == RunOutcome.Cancelled && r.ExitCode == null && r.StandardOutput == "");
    }),
    ("missing executable fails honestly", async () => {
        var r = await runner.RunAsync(new("rattle-studio-missing-tool-42f9709", Array.Empty<string>(), folder, normal));
        Assert(r.Outcome == RunOutcome.StartFailed && r.ExitCode == null && !r.ProcessSucceeded);
    }),
    ("invalid working directory rejected", async () => {
        try { await runner.RunAsync(new("dotnet", new[] { "--version" }, "relative", normal)); }
        catch (ArgumentException) { return; }
        throw new Exception("Expected rejection");
    })
};
cases.AddRange(Module02Tests.Cases());
cases.AddRange(Module03Tests.Cases());
cases.AddRange(WorkspaceEditorTests.Cases());
cases.AddRange(StructuredAdapterTests.Cases());
cases.AddRange(RattleProofAssessmentTests.Cases());
int failed = 0;
foreach (var (name, check) in cases)
{
    try { await check(); Console.WriteLine($"PASS {name}"); }
    catch (Exception ex) { Console.WriteLine($"FAIL {name}: {ex.Message}"); failed++; }
}
Console.WriteLine($"TOTAL {cases.Count} PASS {cases.Count - failed} FAIL {failed}");
return failed == 0 ? 0 : 1;
static void Assert(bool condition) { if (!condition) throw new Exception("Unexpected result"); }
