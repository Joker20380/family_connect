using System.Diagnostics;
using System.Reflection;
using System.Text.RegularExpressions;
namespace FamilyConnect;

// Verified launch of the installed MESH worker. Like the other engines, nothing here takes
// a path, an argument or a configuration from the UI pipe.
internal static class MeshEngine
{
    const string Executable="fc-mesh.exe";
    // SHA-256 of the worker this build was packaged with. A build without MESH has none,
    // so no file placed in the folder later can become a worker.
    static readonly string Pinned=typeof(MeshEngine).Assembly.GetCustomAttributes<AssemblyMetadataAttribute>()
        .FirstOrDefault(item=>item.Key=="MeshWorkerSha256")?.Value??"";
    static string Folder=>Path.Combine(AppContext.BaseDirectory,"mesh");
    public static bool Installed=>Regex.IsMatch(Pinned,@"\A[0-9a-f]{64}\z")
        &&File.Exists(Path.Combine(Folder,Executable))&&File.Exists(Path.Combine(Folder,"wintun.dll"));

    // Mode is "--stdio" (one session attempt) or "--materials-stdio" (one access-material command).
    // The returned resources own the job and the verified files; disposing them ends the worker.
    public static (Process Process,IDisposable Resources) Launch(string mode)
    {
        if(!OperatingSystem.IsWindows())throw new PlatformNotSupportedException();
        if(!Regex.IsMatch(Pinned,@"\A[0-9a-f]{64}\z"))throw new IOException("MESH worker is not part of this build");
        string folder=Path.GetFullPath(Folder);
        if((File.GetAttributes(folder)&FileAttributes.ReparsePoint)!=0)throw new IOException("Unsafe engine directory");
        var files=new List<FileStream>();Process? child=null;ProcessJob? job=null;
        try {
            files.Add(TcpEngine.Verified(folder,Executable,Pinned));files.Add(TcpEngine.Verified(folder,"wintun.dll",TcpEngine.WintunSha));
            job=new ProcessJob();
            var start=MeshProcess.StartInfo(Path.Combine(folder,Executable),mode);
            start.WorkingDirectory=folder;
            TcpEngine.Sanitize(start);
            child=Process.Start(start)??throw new IOException("MESH worker start failed");
            // The worker reads one framed command before it opens a socket or creates an adapter.
            job.Attach(child);
            return(child,new Owned(job,files.ToArray()));
        }catch{
            job?.Dispose();
            if(child is not null){
                try{if(!child.HasExited){child.Kill();child.WaitForExit(10000);}}
                catch(InvalidOperationException){}
                finally{child.Dispose();}
            }
            foreach(var file in files)file.Dispose();throw;
        }
    }
    sealed class Owned(ProcessJob job,FileStream[] files):IDisposable
    {
        int released;
        public void Dispose()
        {
            if(Interlocked.Exchange(ref released,1)!=0)return;
            // Closing the job ends every process in it; only then may the binaries be replaced.
            job.Dispose();
            foreach(var file in files)file.Dispose();
        }
    }
}
