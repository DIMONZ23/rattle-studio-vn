using RattleStudio.Core;

if (args.Length != 1) { Console.Error.WriteLine("Usage: integration <fixture root>"); return 2; }
var catalog = new WorkspaceCatalog(Path.GetFullPath(args[0]));
var adapter = new FrameworkAdapters().Get("dotnet-test");
var runner = new ProcessRunner();
var expected = new[] { ("vstest-positive", TestStatus.Passed, 1, 0), ("vstest-negative", TestStatus.Failed, 0, 1) };
int failures=0;
foreach(var (name,status,pass,fail) in expected)
{
    var result = await runner.RunAsync(adapter.Plan(catalog.Resolve(name), TimeSpan.FromMinutes(2)));
    var actual = adapter.Assess(result);
    var ok = actual.Status == status && actual.Total == 1 && actual.Passed == pass && actual.Failed == fail &&
        (status == TestStatus.Passed ? result.ExitCode == 0 : result.ExitCode != 0);
    Console.WriteLine($"{(ok ? "PASS" : "FAIL")} integration {name}: actual={actual.Status}, expected={status}, test count={actual.Total}, passed={actual.Passed}, failed={actual.Failed}, exit={result.ExitCode}");
    Console.WriteLine(result.StandardOutput); Console.Error.WriteLine(result.StandardError);
    if(!ok)failures++;
}
Console.WriteLine($"VSTEST INTEGRATION TOTAL 2 PASS {2-failures} FAIL {failures}");
return failures==0?0:1;
