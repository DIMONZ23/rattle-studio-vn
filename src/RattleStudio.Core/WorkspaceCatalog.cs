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

    public string Resolve(string relativeName)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(relativeName);
        if (Path.IsPathRooted(relativeName) || relativeName.Contains(':'))
            throw new ArgumentException("Use a relative workspace path.");
        var parts = relativeName.Split(new[] { '/', '\\' }, StringSplitOptions.None);
        var current = root;
        foreach (var part in parts)
        {
            if (string.IsNullOrWhiteSpace(part) || part == "." || part == ".." || part.Trim() != part)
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
