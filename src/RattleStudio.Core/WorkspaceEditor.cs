using System.Security.Cryptography;
using System.Text;
using System.Text.Json;

namespace RattleStudio.Core;

public sealed record WorkspaceFile(string Path, long Bytes);
public sealed record FileSnapshot(string Path, string Text, string Revision, bool HasBom);
public sealed record FileRevision(string Revision, DateTimeOffset SavedAt, long Bytes);
public sealed record SaveResult(FileSnapshot File, bool HistoryRecorded);
public sealed class WorkspaceConflictException : Exception
{
    public WorkspaceConflictException() : base("The file changed on disk; reload before saving.") { }
}

/// <summary>Bounded local UTF-8 editor. Revision hashes are computed from actual disk bytes.
/// Saves from this service are serialized; an unrelated OS process is not a participant in the lock.</summary>
public sealed class WorkspaceEditor(WorkspaceCatalog catalog)
{
    public const int MaxBytes = 1024 * 1024;
    private const string HistoryDirectory = ".rattle-studio-history";
    private readonly object gate = new();
    private static readonly UTF8Encoding Utf8 = new(false, true);
    private static readonly HashSet<string> Skipped = new(StringComparer.OrdinalIgnoreCase)
        { "node_modules", "bin", "obj", "dist", "build", "target", "coverage", "vendor", "__pycache__" };
    private static readonly HashSet<string> Extensions = new(StringComparer.OrdinalIgnoreCase)
        { ".rt", ".antt", ".cs", ".fs", ".vb", ".csproj", ".sln", ".java", ".kt", ".gradle",
          ".js", ".cjs", ".mjs", ".jsx", ".ts", ".tsx", ".vue", ".html", ".css", ".scss", ".py", ".rs", ".go",
          ".json", ".yaml", ".yml", ".toml", ".xml", ".md", ".txt", ".sql", ".sh", ".ps1", ".config" };

    private static void Segment(string s)
    {
        if (s.Contains('/') || s.Contains((char)92) || s.Length == 0 || s.Length > 128 || s[0] == '.' || s.Trim() != s ||
            s.EndsWith('.') || s.IndexOfAny(Path.GetInvalidFileNameChars()) >= 0 ||
            s.IndexOfAny([':', '*', '?', '"', '<', '>', '|']) >= 0)
            throw new ArgumentException("Invalid file path.");
        var stem = s.Split('.')[0];
        if (new[] { "CON", "PRN", "AUX", "NUL", "CONIN$", "CONOUT$" }.Contains(stem, StringComparer.OrdinalIgnoreCase) ||
            (stem.Length == 4 && (stem.StartsWith("COM", StringComparison.OrdinalIgnoreCase) ||
             stem.StartsWith("LPT", StringComparison.OrdinalIgnoreCase)) && "123456789¹²³".Contains(stem[3])))
            throw new ArgumentException("Reserved file name.");
    }

    public string CreateProject(string name,string? template=null)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(name);
        Segment(name);
        if (Skipped.Contains(name)) throw new ArgumentException("Excluded project name.");
        lock (gate) return catalog.CreateProject(name,string.IsNullOrEmpty(template)?null:FormalTemplates.Read(template));
    }

    private string ResolveWorkspace(string workspace)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(workspace);
        Segment(workspace);
        if (Skipped.Contains(workspace)) throw new ArgumentException("Excluded project.");
        return catalog.Resolve(workspace);
    }


    private static bool Editable(string name) => Extensions.Contains(Path.GetExtension(name)) &&
        !name.Contains("secret", StringComparison.OrdinalIgnoreCase) &&
        !name.Contains("credential", StringComparison.OrdinalIgnoreCase) &&
        !name.Contains("password", StringComparison.OrdinalIgnoreCase) &&
        !name.StartsWith("appsettings.", StringComparison.OrdinalIgnoreCase);

    private static void NotLinked(string path)
    {
        if ((File.GetAttributes(path) & FileAttributes.ReparsePoint) != 0)
            throw new ArgumentException("Linked files and directories are not editable.");
    }

    private (string Root, string Path, string Relative) Resolve(string workspace, string relative, bool create = false)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(relative);
        if (Path.IsPathRooted(relative) || relative.Length > 512) throw new ArgumentException("Use a relative file path.");
        var root = ResolveWorkspace(workspace);
        var parts = relative.Split(new char[]{'/', '\\'}, StringSplitOptions.None);
        if (parts.Length > 12) throw new ArgumentException("File path too deep.");
        var path = root;
        for (var i = 0; i < parts.Length; i++)
        {
            var name = parts[i];
            Segment(name);
            if (Skipped.Contains(name)) throw new ArgumentException("Excluded directory.");
            path = Path.Combine(path, name);
            if (i < parts.Length-1)
            {
                if (!Directory.Exists(path)) throw new DirectoryNotFoundException();
                NotLinked(path);
            }
            else
            {
                if (!Editable(name)) throw new ArgumentException("Unsupported file type.");
                if (!create || File.Exists(path) || Directory.Exists(path)) NotLinked(path);
            }
        }
        return (root, path, string.Join('/', parts));
    }

    public IReadOnlyList<WorkspaceFile> List(string workspace)
    {
        lock (gate)
        {
            var root = ResolveWorkspace(workspace);
            var result = new List<WorkspaceFile>();
            var visited = 0;
            void Visit(string folder, int depth)
            {
                if (depth > 11 || result.Count >= 1000 || visited >= 10000) return;
                foreach (var entry in Directory.EnumerateFileSystemEntries(folder))
                {
                    if (result.Count >= 1000 || ++visited > 10000) break;
                    var name = Path.GetFileName(entry);
                    try { Segment(name); NotLinked(entry); }
                    catch (ArgumentException) { continue; }
                    catch (FileNotFoundException) { continue; }
                    if (Skipped.Contains(name)) continue;
                    if (Directory.Exists(entry)) Visit(entry, depth+1);
                    else if (Editable(name))
                    {
                        var size = new FileInfo(entry).Length;
                        if (size <= MaxBytes) result.Add(new(Path.GetRelativePath(root, entry).Replace('\\','/'), size));
                    }
                }
            }
            Visit(root, 0);
            return result.OrderBy(f => f.Path, StringComparer.Ordinal).ToArray();
        }
    }

    private static string Hash(byte[] bytes) => Convert.ToHexString(SHA256.HashData(bytes));
    private static FileSnapshot ReadFile(string file, string relative)
    {
        using var stream = new FileStream(file, FileMode.Open, FileAccess.Read, FileShare.Read);
        if (stream.Length > MaxBytes) throw new ArgumentException("File is larger than 1 MiB.");
        var bytes = new byte[(int)stream.Length];
        stream.ReadExactly(bytes);
        var bom = bytes.AsSpan().StartsWith(new byte[]{0xef,0xbb,0xbf});
        var text = Utf8.GetString(bytes, bom ? 3 : 0, bytes.Length - (bom ? 3 : 0));
        if (text.Contains('\0')) throw new ArgumentException("Binary files are not editable.");
        return new(relative, text, Hash(bytes), bom);
    }

    public FileSnapshot Read(string workspace, string relative)
    {
        lock (gate) { var p = Resolve(workspace, relative); return ReadFile(p.Path, p.Relative); }
    }

    private static string HistoryPath(string root, string relative, bool create)
    {
        var folder = Path.Combine(root, HistoryDirectory);
        if (create) Directory.CreateDirectory(folder);
        if (Directory.Exists(folder)) NotLinked(folder);
        var key = OperatingSystem.IsWindows() ? relative.ToUpperInvariant() : relative;
        var path = Path.Combine(folder, Hash(Utf8.GetBytes(key)) + ".jsonl");
        if (File.Exists(path)) NotLinked(path);
        return path;
    }

    public IReadOnlyList<FileRevision> History(string workspace, string relative)
    {
        lock (gate)
        {
            var p = Resolve(workspace, relative);
            var path = HistoryPath(p.Root, p.Relative, false);
            if (!File.Exists(path)) return [];
            // Do not allocate unbounded history on read.
            if (new FileInfo(path).Length > MaxBytes) throw new ArgumentException("History size limit reached.");
            return File.ReadLines(path).Select(line => JsonSerializer.Deserialize<FileRevision>(line) ??
                throw new InvalidDataException("Invalid history.")).TakeLast(100).Reverse().ToArray();
        }
    }

    public SaveResult Save(string workspace, string relative, string text, string? expectedRevision, bool create)
    {
        ArgumentNullException.ThrowIfNull(text);
        if (text.Contains('\0') || text.Length > MaxBytes || Utf8.GetByteCount(text) > MaxBytes)
            throw new ArgumentException("Unsupported file contents.");
        if (create ? expectedRevision is not null : string.IsNullOrWhiteSpace(expectedRevision))
            throw new ArgumentException("An existing file requires its disk revision.");
        lock (gate)
        {
            var p = Resolve(workspace, relative, create);
            if (create && (File.Exists(p.Path) || Directory.Exists(p.Path))) throw new WorkspaceConflictException();
            var prior = create ? null : ReadFile(p.Path, p.Relative);
            if (!create && !string.Equals(prior!.Revision, expectedRevision, StringComparison.OrdinalIgnoreCase))
                throw new WorkspaceConflictException();
            var bytes = Utf8.GetBytes(text);
            if (prior?.HasBom == true) bytes = new byte[]{0xef,0xbb,0xbf}.Concat(bytes).ToArray();
            if (bytes.Length > MaxBytes) throw new ArgumentException("File is larger than 1 MiB.");
            var rev = Hash(bytes);
            if (prior?.Revision == rev) return new(prior, true);
            // Stage in the same directory and volume, never in a system temp folder.
            var temp = Path.Combine(Path.GetDirectoryName(p.Path)!, ".rattle-save-" + Guid.NewGuid().ToString("N") + ".tmp");
            try
            {
                using (var stream = new FileStream(temp, FileMode.CreateNew, FileAccess.Write, FileShare.None))
                { stream.Write(bytes); stream.Flush(true); }
                p = Resolve(workspace, relative, create);
                if (!create && ReadFile(p.Path, p.Relative).Revision != prior!.Revision)
                    throw new WorkspaceConflictException();
                File.Move(temp, p.Path, overwrite: !create);
            }
            finally { if (File.Exists(temp)) File.Delete(temp); }
            var historyRecorded = true;
            try
            {
                var history = HistoryPath(p.Root, p.Relative, true);
                if (File.Exists(history) && new FileInfo(history).Length > MaxBytes-1024)
                    historyRecorded = false;
                else File.AppendAllText(history, JsonSerializer.Serialize(new FileRevision(rev, DateTimeOffset.UtcNow, bytes.Length)) + "\n", Utf8);
            }
            catch (IOException) { historyRecorded = false; }
            catch (UnauthorizedAccessException) { historyRecorded = false; }
            catch (ArgumentException) { historyRecorded = false; }
            return new(new(p.Relative, text, rev, prior?.HasBom ?? false), historyRecorded);
        }
    }
}
