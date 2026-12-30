using System.Text.Json;

namespace RattleStudio.Core;

/// <summary>Local bounded completed-job history. No active job is replayed on restart.</summary>
public sealed class JobHistoryStore : IDisposable
{
    public const string StateDirectory = ".rattle-studio-state";
    private const long MaxBytes = 96L * 1024 * 1024;
    private readonly string root;
    private FileStream? lease;
    public bool Available { get; private set; } = true;
    public JobHistoryStore(string workspaceRoot)
    {
        root = Path.GetFullPath(workspaceRoot);
    }

    private string PathForHistory(bool create)
    {
        if ((File.GetAttributes(root) & FileAttributes.ReparsePoint) != 0)
            throw new ArgumentException("Linked workspace root.");
        var folder = Path.Combine(root, StateDirectory);
        if (File.Exists(folder)) throw new InvalidDataException("State directory is not a directory.");
        if (create) Directory.CreateDirectory(folder);
        if (Directory.Exists(folder) && (File.GetAttributes(folder) & FileAttributes.ReparsePoint) != 0)
            throw new ArgumentException("Linked state directory.");
        var path = Path.Combine(folder, "job-history.json");
        if (File.Exists(path) && (File.GetAttributes(path) & FileAttributes.ReparsePoint) != 0)
            throw new ArgumentException("Linked history file.");
        return path;
    }

    public IReadOnlyList<JobSnapshot> Load(int limit)
    {
        try
        {
            var path=PathForHistory(true);
            var lockPath=Path.Combine(Path.GetDirectoryName(path)!, "job-history.lock");
            if(File.Exists(lockPath) && (File.GetAttributes(lockPath)&FileAttributes.ReparsePoint)!=0) throw new ArgumentException("Linked history lock.");
            lease=new FileStream(lockPath,FileMode.OpenOrCreate,FileAccess.ReadWrite,FileShare.None);
            if (!File.Exists(path)) return [];
            using var stream = new FileStream(path, FileMode.Open, FileAccess.Read, FileShare.Read);
            if (stream.Length > MaxBytes) throw new InvalidDataException("History too large.");
            var jobs = JsonSerializer.Deserialize<JobSnapshot[]>(stream) ?? throw new InvalidDataException("Invalid history.");
            if (jobs.Any(j => j is null || j.Phase != JobPhase.Finished || j.Assessment is null || j.FinishedAt is null)
                || jobs.Select(j=>j.Id).Distinct().Count()!=jobs.Length)
                throw new InvalidDataException("Invalid history records.");
            return jobs.OrderByDescending(j=>j.FinishedAt).Take(limit).ToArray();
        }
        catch (Exception ex) when (ex is IOException or UnauthorizedAccessException or ArgumentException or JsonException or InvalidDataException)
        { Available=false; return []; }
    }

    public void Save(IEnumerable<JobSnapshot> jobs, int limit)
    {
        if (!Available || lease is null) return;
        string? temp = null;
        try
        {
            var path=PathForHistory(true);
            temp=Path.Combine(Path.GetDirectoryName(path)!, ".job-history-"+Guid.NewGuid().ToString("N")+".tmp");
            using (var stream=new FileStream(temp,FileMode.CreateNew,FileAccess.Write,FileShare.None))
            {
                JsonSerializer.Serialize(stream,jobs.Where(j=>j.Phase==JobPhase.Finished).OrderByDescending(j=>j.FinishedAt).Take(limit).ToArray());
                if(stream.Length>MaxBytes) throw new InvalidDataException("History too large.");
                stream.Flush(true);
            }
            File.Move(temp,PathForHistory(true),overwrite:true);
        }
        catch (Exception ex) when (ex is IOException or UnauthorizedAccessException or ArgumentException or JsonException or InvalidDataException)
        { Available=false; }
        finally
        {
            if(temp is not null) try { if(File.Exists(temp))File.Delete(temp); }
            catch(Exception ex) when(ex is IOException or UnauthorizedAccessException) { Available=false; }
        }
    }
    public void Dispose() => lease?.Dispose();
}
