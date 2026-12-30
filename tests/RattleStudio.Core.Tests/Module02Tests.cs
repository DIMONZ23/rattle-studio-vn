using RattleStudio.Core;

internal static class Module02Tests
{
    public static IEnumerable<(string Name, Func<Task> Check)> Cases()
    {
        yield return ("workspace resolve existing nested dir", () => InWorkspace(async (root, dir) => {
            var catalog = new WorkspaceCatalog(root); Equal(dir, catalog.Resolve("sample")); await Task.CompletedTask;
        }));
        yield return ("workspace traversal and absolute path denied", () => InWorkspace(async (root, dir) => {
            var catalog = new WorkspaceCatalog(root);
            foreach (var bad in new[] { "..", "sample/../sample", dir, "sample//nested", "sample/.", "C:bad" })
            { try { catalog.Resolve(bad); } catch (ArgumentException) { continue; } throw new Exception($"accepted {bad}"); }
            await Task.CompletedTask;
        }));
        yield return ("workspace missing dir denied", () => InWorkspace((root, dir) => {
            try { new WorkspaceCatalog(root).Resolve("missing"); } catch (DirectoryNotFoundException) { return Task.CompletedTask; }
            throw new Exception("missing directory accepted");
        }));
        yield return ("registry rejects unknown command adapter", () => {
            var adapters = new FrameworkAdapters();
            Equal("cypress-e2e,dotnet-test,maven-test,node-test,python-unittest,vitest", string.Join(",", adapters.SupportedIds));
            try { adapters.Get("exec"); } catch (ArgumentException) { return Task.CompletedTask; }
            throw new Exception("unknown adapter accepted");
        });
        yield return ("zero-exit with no test evidence not passed", () => {
            var adapter = new NodeTestAdapter();
            Equal(TestStatus.NoEvidence, adapter.Assess(Result(0, "")).Status); return Task.CompletedTask;
        });
        yield return ("truncated test output not passed", () => {
            Equal(TestStatus.NoEvidence, new NodeTestAdapter().Assess(Result(0,"# tests 1\n# pass 1\n# fail 0\n# skipped 0\n# todo 0",true)).Status); return Task.CompletedTask;
        });
        yield return ("node real valid and invalid tests", () => InWorkspace(async (root, dir) => {
            var adapter = new NodeTestAdapter();
            var runner = new ProcessRunner();
            var file = Path.Combine(dir,"example.test.cjs");
            await File.WriteAllTextAsync(file, "const {test}=require('node:test'); const a=require('node:assert/strict'); test('good',()=>a.equal(2+2,4));");
            var good=adapter.Assess(await runner.RunAsync(adapter.Plan(dir, TimeSpan.FromSeconds(30))));
            Equal(TestStatus.Passed, good.Status); Equal(1, good.Total);
            await File.WriteAllTextAsync(file, "const {test}=require('node:test'); const a=require('node:assert/strict'); test('bad',()=>a.equal(2+2,5));");
            var bad=adapter.Assess(await runner.RunAsync(adapter.Plan(dir, TimeSpan.FromSeconds(30))));
            Equal(TestStatus.Failed, bad.Status);
        }));
        yield return ("python real valid test", () => InWorkspace(async (root, dir) => {
            var adapter = new PythonTestAdapter();
            await File.WriteAllTextAsync(Path.Combine(dir,"test_sample.py"),"import unittest\nclass Sample(unittest.TestCase):\n def test_good(self):\n  self.assertEqual(2+2,4)\n");
            var result=adapter.Assess(await new ProcessRunner().RunAsync(adapter.Plan(dir, TimeSpan.FromSeconds(30))));
            Equal(TestStatus.Passed, result.Status); Equal(1, result.Total);
        }));
        yield return ("node skipped is incomplete", () => {
            var r=new NodeTestAdapter().Assess(Result(0,"# tests 2\n# pass 1\n# fail 0\n# skipped 1\n# todo 0"));
            Equal(TestStatus.Incomplete,r.Status); Equal(1,r.Skipped); return Task.CompletedTask;
        });
        yield return ("dotnet summary unit test, no claim of real VSTest run", () => {
            var adapter=new DotNetTestAdapter();
            Equal(TestStatus.Passed,adapter.Assess(Result(0,"Passed! - Failed: 0, Passed: 2, Skipped: 0, Total: 2")).Status);
            Equal(TestStatus.NoEvidence,adapter.Assess(Result(0,"Build succeeded.")).Status); return Task.CompletedTask;
        });
    }

    private static ProcessResult Result(int code, string output, bool truncated=false) =>
        new(RunOutcome.Completed,code,output,"",truncated,TimeSpan.Zero);
    private static void Equal<T>(T expected, T actual) { if (!EqualityComparer<T>.Default.Equals(expected,actual)) throw new Exception($"Expected {expected}, got {actual}"); }
    private static async Task InWorkspace(Func<string,string,Task> run)
    {
        var root=Path.Combine(Path.GetTempPath(),"rattle-studio-tests-"+Guid.NewGuid().ToString("N"));
        var dir=Path.Combine(root,"sample");
        Directory.CreateDirectory(dir);
        try { await run(root,dir); }
        finally { Directory.Delete(root,recursive:true); }
    }
}
