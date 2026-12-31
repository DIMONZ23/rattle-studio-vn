namespace RattleStudio.Core;

/// <summary>Only directories under an explicitly trusted root are selectable; no arbitrary external paths.</summary>
public sealed class WorkspaceCatalog
{
    private readonly string root;
    public WorkspaceCatalog(string trustedRoot)
    {
        if (!Path.IsPathFullyQualified(trustedRoot) || !Directory.Exists(trustedRoot))
            throw new ArgumentException("Trusted workspace root must be an existing absolute directory.");
        root = Path.GetFullPath(trustedRoot);
        if ((File.GetAttributes(root) & FileAttributes.ReparsePoint) != 0)
            throw new ArgumentException("Workspace root cannot be a symbolic link or junction.");
    }

    public string CreateProject(string name)=>CreateProject(name,null);

    internal string CreateProject(string name,IReadOnlyDictionary<string,byte[]>? files)
    {
        // WorkspaceEditor validates names; this method also enforces its direct-child boundary.
        ArgumentException.ThrowIfNullOrWhiteSpace(name);
        if (name.Length > 128 || name.StartsWith('.') || name.EndsWith('.') ||
            name.Trim() != name || name.IndexOfAny(Path.GetInvalidFileNameChars()) >= 0 ||
            name.Contains('/') || name.Contains('\\') || name.Contains(':'))
            throw new ArgumentException("Invalid project name.");
        if ((File.GetAttributes(root) & FileAttributes.ReparsePoint) != 0)
            throw new ArgumentException("Linked workspace root.");
        var path = Path.Combine(root,name);
        if (Directory.Exists(path) || File.Exists(path)) throw new WorkspaceConflictException();
        if(files is null){Directory.CreateDirectory(path);return name;}
        // Fixed resources only; reject unexpected file names even for future callers.
        var allowed=new HashSet<string>(StringComparer.Ordinal){"src/lib.rt","proofs/Lib.antt","proofs/Invariants.antt","implementation.mjs","implementation.py","implementation.cs"};
        if(files.Count is <2 or >6||!files.ContainsKey("src/lib.rt")||!files.ContainsKey("proofs/Lib.antt")
            ||files.Keys.Any(f=>!allowed.Contains(f)))throw new ArgumentException("Invalid template files.");
        var stage=Path.Combine(root,".rattle-studio-create-"+Guid.NewGuid().ToString("N"));
        var folders=new[]{Path.Combine(stage,"src"),Path.Combine(stage,"proofs")};
        Directory.CreateDirectory(stage);
        try
        {
            foreach(var folder in folders)Directory.CreateDirectory(folder);
            foreach(var (relative,content) in files)
            {
                var destination=Path.Combine(stage,relative.Replace('/',Path.DirectorySeparatorChar));
                using var output=new FileStream(destination,FileMode.CreateNew,FileAccess.Write,FileShare.None);
                output.Write(content);
            }
            // Atomic publish in the same parent. Directory.Move cannot overwrite an existing project.
            try{Directory.Move(stage,path);}
            catch(IOException) when(Directory.Exists(path)||File.Exists(path)){throw new WorkspaceConflictException();}
            return name;
        }
        finally
        {
            // Only delete our known staging files/folders, never a user's project or unknown content.
            if(Directory.Exists(stage)&&(File.GetAttributes(stage)&FileAttributes.ReparsePoint)==0)
            {
                try
                {
                    foreach(var folder in folders)
                    {
                        if(!Directory.Exists(folder)||(File.GetAttributes(folder)&FileAttributes.ReparsePoint)!=0)continue;
                        foreach(var relative in files.Keys)
                        {
                            var destination=Path.Combine(stage,relative.Replace('/',Path.DirectorySeparatorChar));
                            if(Path.GetDirectoryName(destination)==folder&&File.Exists(destination)&&(File.GetAttributes(destination)&FileAttributes.ReparsePoint)==0)
                                File.Delete(destination);
                        }
                        Directory.Delete(folder,false);
                    }
                    foreach(var relative in files.Keys)
                    {
                        if(relative.Contains('/'))continue;
                        var destination=Path.Combine(stage,relative);
                        if(File.Exists(destination)&&(File.GetAttributes(destination)&FileAttributes.ReparsePoint)==0)
                            File.Delete(destination);
                    }
                    Directory.Delete(stage,false);
                }
                catch(IOException){}catch(UnauthorizedAccessException){}
            }
        }
    }

    public string Resolve(string relativeName)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(relativeName);
        if ((File.GetAttributes(root) & FileAttributes.ReparsePoint) != 0) throw new ArgumentException("Linked workspace root.");
        if (Path.IsPathRooted(relativeName) || relativeName.Contains(':'))
            throw new ArgumentException("Use a relative workspace path.");
        var parts = relativeName.Split(new[] { '/', '\\' }, StringSplitOptions.None);
        var current = root;
        foreach (var part in parts)
        {
            if (string.IsNullOrWhiteSpace(part) || part.StartsWith('.') || part.Trim() != part)
                throw new ArgumentException("Invalid workspace path segment.");
            current = Path.GetFullPath(Path.Combine(current, part));
            var relative = Path.GetRelativePath(root, current);
            if (Path.IsPathRooted(relative) || relative == "." || relative == ".." ||
                relative.StartsWith(".." + Path.DirectorySeparatorChar, StringComparison.Ordinal))
                throw new ArgumentException("Workspace is outside the trusted root.");
            if (!Directory.Exists(current))
                throw new DirectoryNotFoundException("Workspace does not exist.");
            if ((File.GetAttributes(current) & FileAttributes.ReparsePoint) != 0)
                throw new ArgumentException("Linked workspaces are not supported.");
        }
        return current;
    }
}
