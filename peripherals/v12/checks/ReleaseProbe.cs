// Read assembly metadata and embedded bytes without launching the UI.
using System;
using System.IO;
using System.Linq;
using System.Reflection;
class ReleaseProbe {
    public static void Main(string[] args) {
        var a=Assembly.LoadFile(Path.GetFullPath(args[0]));
        Console.WriteLine(a.FullName+" "+a.GetName().ProcessorArchitecture);
        foreach (var r in a.GetReferencedAssemblies()) Console.WriteLine(r.Name+" "+r.Version);
        using(var s=a.GetManifestResourceStream("Studio.html"))
        using(var bytes=new MemoryStream()){
            s.CopyTo(bytes);
            if(!File.ReadAllBytes(args[1]).SequenceEqual(bytes.ToArray()))throw new Exception("resource mismatch");
            Console.WriteLine("Embedded app matches offline HTML, "+bytes.Length+" bytes.");
        }
    }
}
