"""Instrument an exact retained public diagnostic probe, never production sources."""
import hashlib
import json
from pathlib import Path
import shutil
import sys

source_root = Path(sys.argv[1])
inventory = {}
for path in sorted(source_root.rglob('*')):
    if path.is_symlink() or not (path.is_dir() or path.is_file()):
        raise ValueError('REGULAR_SOURCE_REQUIRED')
    if path.is_file():
        inventory[path.relative_to(source_root).as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()
encoded_inventory = json.dumps(inventory, sort_keys=True, separators=(',', ':')).encode()
if hashlib.sha256(encoded_inventory).hexdigest() != '9f3340d6a69af54759433e2196373270b4c5f78cc39461c8f6f374945d1a7a19':
    raise ValueError('EXACT_SOURCE_CLOSURE_REQUIRED')
root = source_root / 'cmd/telemost-binary'
preimages = {
    'tcp.go': 'bc8075b15b02b50bc9af5c32942afb89e7c859d3a891f8e75b50eaad632faf3a',
    'mux.go': '157d14185989c7738cc1d301eab7e06287ed704dab6a679439eb23191b23e13a',
    'main.go': '9d474f86b4208d987e56588334dd701f13e348f68e9b49826ed528c3d8f738d2',
}
for name, expected in preimages.items():
    if hashlib.sha256((root / name).read_bytes()).hexdigest() != expected:
        raise ValueError(f'EXACT_SOURCE_REQUIRED:{name}')
if (root / 'diagnostic.go').exists():
    raise ValueError('ALREADY_INSTRUMENTED')
sources = {name: (root / name).read_text() for name in preimages}

def change(name, old, new):
    source = sources[name]
    if source.count(old) != 1:
        raise ValueError(f'EXACT_SOURCE_REQUIRED:{name}:{old[:70]}')
    sources[name] = source.replace(old, new)

change('tcp.go', 'secure := tls.Client(tlsStream{stream},', 'result["path"] = config.Path\n\tdiagnosticStage(ctx, result, stream, "tls_begin", nil)\n\tsecure := tls.Client(tlsStream{stream},')
change('tcp.go', 'if err := secure.HandshakeContext(ctx); err != nil {\n\t\treturn', 'if err := secure.HandshakeContext(ctx); err != nil {\n\t\tdiagnosticStage(ctx, result, stream, "tls", err)\n\t\treturn')
change('tcp.go', 'result["end_site_tls_verified"],', 'diagnosticStage(ctx, result, stream, "tls", nil)\n\tresult["end_site_tls_verified"],')
change('tcp.go', 'if err := request.Write(secure); err != nil {\n\t\treturn err\n\t}', 'if err := request.Write(secure); err != nil {\n\t\tdiagnosticStage(ctx, result, stream, "request_write", err)\n\t\treturn err\n\t}\n\tdiagnosticStage(ctx, result, stream, "request_write", nil)')
change('tcp.go', 'response, err := http.ReadResponse(bufio.NewReaderSize(secure, 16<<10), request)\n', 'response, err := http.ReadResponse(bufio.NewReaderSize(secure, 16<<10), request)\n\tdiagnosticStage(ctx, result, stream, "response_headers", err)\n')
change('tcp.go', 'count, err := io.Copy(io.MultiWriter(digest, &body), io.LimitReader(response.Body, 16<<20+1))', 'count, err := io.Copy(io.MultiWriter(digest, &body), io.LimitReader(response.Body, 16<<20+1))\n diagnosticStage(ctx, result, stream, "body", err)\n result["diagnostic_body_bytes"] = count')
change('tcp.go', '_, err = io.Copy(io.Discard, io.LimitReader(secure, 65537))\n', '_, err = io.Copy(io.Discard, io.LimitReader(secure, 65537))\n\tdiagnosticStage(ctx, result, stream, "tls_drain", err)\n')
change('tcp.go', 'if err := stream.CloseWrite(); err != nil {\n\t\treturn err\n\t}\n\t_, err = io.Copy(io.Discard, io.LimitReader(stream, 65537))\n\treturn err', 'if err := stream.CloseWrite(); err != nil {\n\t\tdiagnosticStage(ctx, result, stream, "close_write", err)\n\t\treturn err\n\t}\n\tdiagnosticStage(ctx, result, stream, "close_write", nil)\n\t_, err = io.Copy(io.Discard, io.LimitReader(stream, 65537))\n\tdiagnosticStage(ctx, result, stream, "stream_drain", err)\n\treturn err')
change('mux.go', 'err := tcpHTTPS(ctx, stream, configs[index], result)\n', 'err := tcpHTTPS(ctx, diagnosticMuxStream{stream, mux}, configs[index], result)\n\t\t\tdiagnosticStage(ctx, result, diagnosticMuxStream{stream, mux}, "https_return", err)\n\t\t\tresult["before_cleanup"] = diagnosticTerminal(ctx, mux, err)\n')
change('mux.go', 'err = stream.Close()\n\t\t\t}\n\t\t\tresult["passed"]', 'err = stream.Close()\n\t\t\t\tdiagnosticStage(ctx, result, diagnosticMuxStream{stream, mux}, "stream_close", err)\n\t\t\t}\n\t\t\tresult["passed"]')
change('main.go', 'ctx, cancel := context.WithTimeout(signalContext, *duration)\n', 'ctx, cancel := context.WithTimeout(signalContext, *duration)\n\tdiagnosticSession(ctx, "original_context_created")\n')
change('main.go', 'descriptor, err = bootstrapRoom(ctx, *familyConfig, *bootstrapCache, *brokerURL, *bootstrapRefresh)\n', 'descriptor, err = bootstrapRoom(ctx, *familyConfig, *bootstrapCache, *brokerURL, *bootstrapRefresh)\n\t\tdiagnosticSession(ctx, "bootstrap_returned")\n\t\tif err == nil { diagnosticDescriptor(ctx, descriptor.SetupID) }\n')
for name, source in sources.items():
    (root / name).write_text(source)
shutil.copyfile(Path(__file__).with_name('diagnostic.go'), root / 'diagnostic.go')
print({name: hashlib.sha256((root / name).read_bytes()).hexdigest() for name in ('tcp.go', 'mux.go', 'main.go', 'diagnostic.go')})
