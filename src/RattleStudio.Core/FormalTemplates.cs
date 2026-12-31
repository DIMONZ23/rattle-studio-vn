namespace RattleStudio.Core;

/// <summary>Fixed, built-in project templates. The exact verified fixture bytes are embedded at build.</summary>
internal static class FormalTemplates
{
    public static IReadOnlyDictionary<string,byte[]> Read(string template)
    {
        var paths=template switch
        {
            "arithmetic"=>new[]{"src/lib.rt","proofs/Lib.antt"},
            "loop"=>new[]{"src/lib.rt","proofs/Lib.antt","proofs/Invariants.antt"},
            "conformance" or "division" or "interval" or "allocation"=>new[]{"implementation.mjs","implementation.py","implementation.cs"},
            "division-model" or "interval-model" or "allocation-model"=>new[]{"src/lib.rt","proofs/Lib.antt"},
            _=>throw new ArgumentException("Unknown formal template.")
        };
        var files=template switch
        {
            "conformance"=>new Dictionary<string,byte[]>(Read("loop"),StringComparer.Ordinal),
            "division"=>new Dictionary<string,byte[]>(Read("division-model"),StringComparer.Ordinal),
            "interval"=>new Dictionary<string,byte[]>(Read("interval-model"),StringComparer.Ordinal),
            "allocation"=>new Dictionary<string,byte[]>(Read("allocation-model"),StringComparer.Ordinal),
            _=>new Dictionary<string,byte[]>(StringComparer.Ordinal)
        };
        foreach(var path in paths)
        {
            var resource="Templates."+template+"."+path.Replace('/','.');
            using var stream=typeof(FormalTemplates).Assembly.GetManifestResourceStream(resource)
                ??throw new InvalidOperationException("Missing built-in formal template.");
            using var buffer=new MemoryStream();
            stream.CopyTo(buffer);
            files.Add(path,buffer.ToArray());
        }
        return files;
    }
}
