using System.Diagnostics;
using System.Security.Cryptography;
using System.Text;

namespace FamilyConnect;

// Framed pipes of one worker process. The caller starts the process with all three
// standard streams redirected and owns its executable; nothing here chooses a path.
// A redirected pipe read cannot be cancelled, so every deadline ends by killing the worker.
internal sealed class MeshProcess : IMeshWorker, IDisposable
{
    static readonly TimeSpan CallDeadline = TimeSpan.FromSeconds(4), ExitDeadline = TimeSpan.FromSeconds(2);
    readonly Process process;
    readonly IDisposable? resources;
    ulong identifier;
    bool closed;

    internal MeshProcess(Process process, IDisposable? resources = null)
    {
        this.process = process;
        this.resources = resources;
        _ = Drain(process.StandardError.BaseStream);
    }

    // Standard streams are binary frames; no shell, no arguments beyond the fixed mode.
    internal static ProcessStartInfo StartInfo(string executable, string mode)
    {
        if (mode is not ("--stdio" or "--materials-stdio")) throw new ArgumentException("Invalid MESH worker mode");
        var info = new ProcessStartInfo(executable)
        {
            UseShellExecute = false, CreateNoWindow = true,
            RedirectStandardInput = true, RedirectStandardOutput = true, RedirectStandardError = true,
            StandardInputEncoding = new UTF8Encoding(false)
        };
        info.ArgumentList.Add(mode);
        return info;
    }

    static async Task Drain(Stream stream)
    {
        try { await stream.CopyToAsync(Stream.Null); }
        catch (IOException) { }
        catch (ObjectDisposedException) { }
    }

    static void Kill(Process process)
    {
        try { if (!process.HasExited) process.Kill(true); }
        catch (InvalidOperationException) { }
        catch (System.ComponentModel.Win32Exception) { }
    }

    static async Task<bool> Exited(Process process, TimeSpan limit)
    {
        using var deadline = new CancellationTokenSource(limit);
        try { await process.WaitForExitAsync(deadline.Token); }
        catch (OperationCanceledException) { }
        return process.HasExited;
    }

    static async Task<byte[]> RoundTrip(Process process, byte[] frame, bool last, TimeSpan budget, CancellationToken token)
    {
        try
        {
            if (budget <= TimeSpan.Zero) throw new TimeoutException("MESH IPC deadline");
            if (process.HasExited) throw new EndOfStreamException("MESH worker exited");
            var exchange = Task.Run(async () =>
            {
                var input = process.StandardInput.BaseStream;
                await input.WriteAsync(frame);
                await input.FlushAsync();
                if (last) process.StandardInput.Close();
                return await MeshWire.Read(process.StandardOutput.BaseStream, MeshWire.MaxReply, CancellationToken.None);
            });
            using var waiting = CancellationTokenSource.CreateLinkedTokenSource(token);
            var timer = Task.Delay(budget, waiting.Token);
            if (await Task.WhenAny(exchange, timer) != exchange)
            {
                Kill(process);
                try { await exchange; } catch (Exception) { }
                token.ThrowIfCancellationRequested();
                throw new TimeoutException("MESH IPC deadline");
            }
            waiting.Cancel();
            return await exchange;
        }
        finally { CryptographicOperations.ZeroMemory(frame); }
    }

    async Task<MeshWorkerReply> Send(Func<ulong, byte[]> frame)
    {
        ulong current = ++identifier;
        var raw = await RoundTrip(process, frame(current), false, CallDeadline, CancellationToken.None);
        return MeshWire.WorkerReply(raw, current);
    }

    public Task<MeshWorkerReply> Start(MeshIdentity materials, byte[] readiness, string? meetings, long attempt, long budget, int underlying) =>
        Send(current => MeshWire.Start(current, materials, readiness, meetings, attempt, budget, underlying));

    public Task<MeshWorkerReply> Call(string action) => Send(current => MeshWire.Command(current, action));

    public async Task Close()
    {
        if (closed) return;
        try
        {
            if (!process.HasExited)
            {
                bool drained;
                try
                {
                    var reply = await Call("stop");
                    drained = reply.Ok && reply.State == "DISCONNECTED";
                }
                catch (Exception) { drained = false; }
                if (drained && await Exited(process, ExitDeadline)) return;
            }
            Kill(process);
            if (await Exited(process, ExitDeadline)) return;
            // Closing the owner's job handle ends every process in it.
            resources?.Dispose();
            if (!await Exited(process, ExitDeadline)) throw new IOException("MESH worker did not stop");
        }
        finally { Dispose(); }
    }

    public void Dispose()
    {
        if (closed) return;
        closed = true;
        Kill(process);
        resources?.Dispose();
        process.Dispose();
    }

    // One command to a fresh --materials-stdio process: request, end of input, one reply, exit 0.
    internal static async Task<byte[]> Exchange(Process process, IDisposable? resources, byte[] frame, TimeSpan budget, CancellationToken token)
    {
        try
        {
            _ = Drain(process.StandardError.BaseStream);
            var reply = await RoundTrip(process, frame, true, budget, token);
            if (!await Exited(process, ExitDeadline) || process.ExitCode != 0) throw new MeshFailure("MATERIALS_WORKER_FAILED");
            return reply;
        }
        catch (OperationCanceledException) { throw new MeshFailure("CANCELLED"); }
        catch (TimeoutException) { throw new MeshFailure("DEADLINE"); }
        catch (Exception fault) when (fault is IOException or MeshProtocolException or InvalidOperationException or System.ComponentModel.Win32Exception)
        {
            throw new MeshFailure("MATERIALS_WORKER_FAILED");
        }
        finally
        {
            Kill(process);
            await Exited(process, ExitDeadline);
            resources?.Dispose();
            process.Dispose();
        }
    }
}
