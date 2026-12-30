using RattleStudio.Core;
using System.Text;

internal static class WorkspaceEditorTests
{
    public static IEnumerable<(string Name, Func<Task> Check)> Cases()
    {
        yield return Case("workspace UTF-8 save and disk revision", (root, editor) => {
            var file=editor.Read("demo","hello.txt");
            var saved=editor.Save("demo","hello.txt","Tiếng Việt mới",file.Revision,false);
            Must(saved.HistoryRecorded && saved.File.Revision!=file.Revision);
            Must(File.ReadAllText(Path.Combine(root,"demo","hello.txt"))=="Tiếng Việt mới");
            Must(editor.Read("demo","hello.txt")==saved.File);
        });
        yield return Case("workspace stale revision preserves latest save", (root, editor) => {
            var a=editor.Read("demo","hello.txt"); var b=editor.Read("demo","hello.txt");
            editor.Save("demo","hello.txt","B",a.Revision,false);
            Reject<WorkspaceConflictException>(()=>editor.Save("demo","hello.txt","C",b.Revision,false));
            Must(editor.Read("demo","hello.txt").Text=="B");
        });
        yield return Case("workspace external edit detected", (root, editor) => {
            var a=editor.Read("demo","hello.txt");
            File.WriteAllText(Path.Combine(root,"demo","hello.txt"),"external");
            Reject<WorkspaceConflictException>(()=>editor.Save("demo","hello.txt","draft",a.Revision,false));
            Must(editor.Read("demo","hello.txt").Text=="external");
        });
        yield return Case("workspace history survives new service", (root, editor) => {
            var a=editor.Read("demo","hello.txt");
            var b=editor.Save("demo","hello.txt","B",a.Revision,false);
            var c=editor.Save("demo","hello.txt","C",b.File.Revision,false);
            var restarted=new WorkspaceEditor(new WorkspaceCatalog(root));
            Must(restarted.Read("demo","hello.txt").Text=="C");
            var history=restarted.History("demo","hello.txt");
            Must(history.Count==2 && history[0].Revision==c.File.Revision && history[1].Revision==b.File.Revision);
        });
        yield return Case("workspace new file must not overwrite", (root, editor) => {
            var result=editor.Save("demo","new.txt","new",null,true);
            Must(result.HistoryRecorded && editor.Read("demo","new.txt").Text=="new");
            Reject<WorkspaceConflictException>(()=>editor.Save("demo","new.txt","overwritten",null,true));
            Must(editor.Read("demo","new.txt").Text=="new");
        });
        yield return Case("workspace traversal, hidden and generated paths denied", (root, editor) => {
            File.WriteAllText(Path.Combine(root,"outside.txt"),"outside");
            Directory.CreateDirectory(Path.Combine(root,"demo","node_modules"));
            File.WriteAllText(Path.Combine(root,"demo","node_modules","ignored.js"),"ignored");
            File.WriteAllText(Path.Combine(root,"demo",".env"),"hidden");
            Reject<ArgumentException>(()=>editor.Read("demo","../outside.txt"));
            Reject<ArgumentException>(()=>editor.Read("demo","node_modules/ignored.js"));
            Reject<ArgumentException>(()=>editor.Read("demo",".env"));
            Reject<ArgumentException>(()=>editor.Save("demo","CON.txt","x",null,true));
            Must(editor.List("demo").Select(x=>x.Path).SequenceEqual(new[]{"hello.txt"}));
        });
        yield return Case("workspace size and invalid encoding rejected", (root, editor) => {
            File.WriteAllBytes(Path.Combine(root,"demo","bad.txt"),new byte[]{0xF8});
            Reject<ArgumentException>(()=>editor.Read("demo","bad.txt"));
            Reject<ArgumentException>(()=>editor.Save("demo","big.txt",new string('x',WorkspaceEditor.MaxBytes+1),null,true));
            Must(!File.Exists(Path.Combine(root,"demo","big.txt")));
        });
        yield return Case("workspace BOM preserved and no-op unchanged", (root, editor) => {
            var path=Path.Combine(root,"demo","hello.txt");
            File.WriteAllText(path,"Chào",new UTF8Encoding(true));
            var a=editor.Read("demo","hello.txt");
            Must(a.HasBom && a.Text=="Chào");
            var b=editor.Save("demo","hello.txt","Mới",a.Revision,false);
            Must(b.File.HasBom && File.ReadAllBytes(path).AsSpan().StartsWith(new byte[]{0xef,0xbb,0xbf}));
            editor.Save("demo","hello.txt","Mới",b.File.Revision,false);
            Must(editor.History("demo","hello.txt").Count==1);
        });
    }

    private static (string,Func<Task>) Case(string name, Action<string,WorkspaceEditor> action) => (name, () => {
        var root=Path.Combine(Path.GetTempPath(),"rattle-editor-"+Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(Path.Combine(root,"demo"));
        try {
            File.WriteAllText(Path.Combine(root,"demo","hello.txt"),"Bản đầu",new UTF8Encoding(false));
            action(root,new WorkspaceEditor(new WorkspaceCatalog(root)));
        } finally { Directory.Delete(root,true); }
        return Task.CompletedTask;
    });
    private static void Must(bool ok) { if(!ok) throw new Exception("Unexpected workspace result"); }
    private static void Reject<T>(Action action) where T:Exception
    { try { action(); } catch(T) { return; } throw new Exception("Expected "+typeof(T).Name); }
}
