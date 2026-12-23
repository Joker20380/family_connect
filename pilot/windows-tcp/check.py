"""Windows CI only: local Wintun/VLESS data path, no Internet/default-route changes."""
import hashlib,http.client,http.server,json,os,secrets,subprocess,sys,tempfile,threading,time,uuid
from pathlib import Path
PREFIX='198.18.0.1/32';LOCAL='198.18.0.2';TARGET='198.18.0.1'
# Signed activation version 3: HTTP/2 over TLS (TCP) and HTTP/3 over QUIC (UDP). These rounds run
# the engine configuration the Windows client itself builds (clients/windows/Tests
# --windows-http-configs) against a real XHTTP edge, through the same adapter and process owner.
HTTP=('h2/stream-one','h2/packet-up','h3/stream-one','h3/packet-up')
LAB=dict(server='192.0.2.1',port=443,id='00000000-0000-4000-8000-000000000001',server_name='edge.example.com',path='/fc_test_only_path_1234/')
def lab_certificate(folder):
    """One self-signed certificate for the lab name, valid for two hours. It is trusted only while
    it is in the machine root store, which the caller removes again; the key never leaves the runner."""
    import datetime
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes,serialization
    from cryptography.hazmat.primitives.asymmetric import rsa
    from cryptography.x509.oid import NameOID
    key=rsa.generate_private_key(public_exponent=65537,key_size=2048)
    name=x509.Name([x509.NameAttribute(NameOID.COMMON_NAME,'Family Connect disposable CI lab '+secrets.token_hex(4))])
    now=datetime.datetime.now(datetime.timezone.utc)
    certificate=(x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key())
        .serial_number(x509.random_serial_number()).not_valid_before(now-datetime.timedelta(minutes=10)).not_valid_after(now+datetime.timedelta(hours=2))
        .add_extension(x509.BasicConstraints(ca=True,path_length=0),critical=True)
        .add_extension(x509.SubjectAlternativeName([x509.DNSName(LAB['server_name'])]),critical=False)
        .sign(key,hashes.SHA256()))
    (folder/'cert.pem').write_bytes(certificate.public_bytes(serialization.Encoding.PEM))
    (folder/'key.pem').write_bytes(key.private_bytes(serialization.Encoding.PEM,serialization.PrivateFormat.TraditionalOpenSSL,serialization.NoEncryption()))
    return certificate.fingerprint(hashes.SHA1()).hex()
def ps(code):
    p=subprocess.run(['powershell.exe','-NoProfile','-NonInteractive','-Command',"$ErrorActionPreference='Stop'; "+code+"; exit 0"],capture_output=True,text=True,timeout=30)
    if p.returncode:raise RuntimeError('Windows network operation failed: '+p.stderr[-500:])
    return p.stdout.strip()
def snapshot():
    return ps("Get-NetRoute | Where-Object { $_.DestinationPrefix -in @('0.0.0.0/0','::/0') } | Sort-Object InterfaceIndex,DestinationPrefix,NextHop | Select-Object InterfaceIndex,DestinationPrefix,NextHop,RouteMetric | ConvertTo-Json -Compress")
def adapter(name):
    out=ps("Get-NetAdapter -Name '"+name+"' -IncludeHidden -ErrorAction SilentlyContinue | Select-Object -ExpandProperty ifIndex")
    return int(out) if out else None
def stop(process):
    if process and process.poll() is None:
        process.kill();process.wait(timeout=10)
def main():
    assert sys.platform=='win32' and os.environ.get('GITHUB_ACTIONS')=='true','Isolated Windows CI runner required'
    engine=Path(sys.argv[1]).resolve();output=Path(sys.argv[2]);exe=engine/'xray.exe';owner=Path(sys.argv[3]).resolve()
    configs=json.loads(Path(sys.argv[4]).read_text(encoding='utf-8')) if len(sys.argv)>4 else None
    assert configs is None or set(HTTP)<=set(configs),'Windows HTTP engine configurations missing'
    record=json.loads((engine/'build.json').read_text(encoding='utf-8-sig'))
    for name,digest in record['files'].items():assert hashlib.sha256((engine/name).read_bytes()).hexdigest()==digest
    assert not ps("Get-NetRoute -DestinationPrefix '"+PREFIX+"' -ErrorAction SilentlyContinue | Select-Object -ExpandProperty InterfaceIndex"),'Test route already exists'
    before=snapshot();dns_before=ps('Get-DnsClientServerAddress | Where-Object { $_.ServerAddresses.Count -gt 0 } | Sort-Object InterfaceIndex,AddressFamily | Select-Object InterfaceIndex,AddressFamily,ServerAddresses | ConvertTo-Json -Compress')
    # Tampered files must be rejected before creating an engine or adapter.
    import shutil
    refused=[]
    with tempfile.TemporaryDirectory(prefix='fc-engine-tamper-') as folder:
        target=Path(folder)
        for name in ('xray.exe','wintun.dll'):shutil.copyfile(engine/name,target/name)
        for name in ('xray.exe','wintun.dll'):
            with (target/name).open('r+b') as file:
                original=file.read(1);file.seek(0);file.write(bytes([original[0]^1]))
            failed=subprocess.run([str(owner),str(target)],input='{}\n',capture_output=True,text=True,timeout=20)
            assert failed.returncode!=0 and 'checksum mismatch' in failed.stderr,'Tampered binary accepted'
            refused.append(name)
            with (target/name).open('r+b') as file:file.write(original)
    token=secrets.token_hex(16).encode();result={'source':record['xray_revision'],'rounds':[],'tamper_refused':refused,'default_routes_unchanged':False}
    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200);self.send_header('Content-Length',str(len(token)));self.end_headers();self.wfile.write(token)
        def do_POST(self):
            data=self.rfile.read(int(self.headers['Content-Length']))
            self.send_response(200);self.send_header('Content-Length',str(len(data)));self.end_headers();self.wfile.write(data)
        def log_message(self,*args):pass
    fixture=http.server.ThreadingHTTPServer(('127.0.0.1',0),Handler);thread=threading.Thread(target=fixture.serve_forever,daemon=True);thread.start()
    labels=(None,None,None)+(HTTP if configs else ());trusted=None;tls=None;loopback=None
    try:
        if configs:
            sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
            from scripts.xhttp_gateway_config import direct_config
            import socket
            tls=Path(tempfile.mkdtemp(prefix='fc-win-http-tls-'));fingerprint=lab_certificate(tls)
            # The engine verifies the edge against the Windows root store, as it does in production.
            added=subprocess.run(['certutil.exe','-f','-addstore','Root',str(tls/'cert.pem')],capture_output=True,text=True,timeout=60)
            assert added.returncode==0,'Lab certificate not trusted: '+added.stdout[-400:]
            trusted=fingerprint
            loopback=ps("(Get-NetIPAddress -IPAddress '127.0.0.1' -AddressFamily IPv4).InterfaceAlias")
            assert loopback,'Loopback interface not found'
        for iteration,label in enumerate(labels):
            ident='fctcpci'+uuid.uuid4().hex[:8];assert adapter(ident) is None
            server=None;client=None;child_pid=None;index=None;row={'iteration':iteration+1,'transport':label or 'vless','https':False,'local_http':0,'echo_bytes':0,'stop_mode':('explicit','owner-crash','engine-crash')[iteration] if label is None else 'explicit','process_exit':False}
            with tempfile.TemporaryDirectory(prefix='fc-win-tcp-') as folder:
                root=Path(folder);server_port=fixture.server_port+iteration+1
                # Separate temporary VLESS listener; connection readiness is checked below.
                import socket
                with socket.socket() as listener:listener.bind(('127.0.0.1',0));server_port=listener.getsockname()[1]
                client_id=str(uuid.uuid4())
                server_config={'log':{'loglevel':'none'},'inbounds':[{'listen':'127.0.0.1','port':server_port,'protocol':'vless','settings':{'clients':[{'id':client_id}],'decryption':'none'}}],'outbounds':[{'protocol':'freedom','settings':{'redirect':'127.0.0.1:'+str(fixture.server_port)}}]}
                client_config={'log':{'loglevel':'none'},'inbounds':[{'protocol':'tun','settings':{'name':ident,'MTU':1280}}],'outbounds':[{'protocol':'vless','settings':{'vnext':[{'address':'127.0.0.1','port':server_port,'users':[{'id':client_id,'encryption':'none'}]}]}}]}
                if label:
                    kind,mode=label.split('/')
                    if kind=='h3':
                        # QUIC listens on UDP: take a port that is free there.
                        with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as listener:listener.bind(('127.0.0.1',0));server_port=listener.getsockname()[1]
                    server_config=direct_config([dict(LAB,type='vless-xhttp-'+kind+'-v1',mode=mode,port=server_port)],listen='127.0.0.1')
                    server_config['inbounds'][0]['streamSettings']['tlsSettings']['certificates']=[{'certificateFile':str(tls/'cert.pem'),'keyFile':str(tls/'key.pem')}]
                    # Test-only: everything the edge receives goes to the local fixture.
                    server_config.pop('routing');server_config['outbounds']=[{'protocol':'freedom','settings':{'redirect':'127.0.0.1:'+str(fixture.server_port)}}]
                    client_config=json.loads(json.dumps(configs[label]))
                    inbound,=client_config['inbounds'];outbound,=client_config['outbounds'];target,=outbound['settings']['vnext'];user,=target['users'];stream=outbound['streamSettings']
                    # The configuration must be the Windows client's own for this profile. Only what a
                    # loopback run cannot keep is replaced: adapter name, address and the uplink name.
                    assert inbound['protocol']=='tun' and inbound['settings']=={'name':'fctcp12345678','MTU':1280},'Unexpected tunnel inbound'
                    assert (target['address'],target['port'],user['id'])==(LAB['server'],LAB['port'],LAB['id']),'Unexpected endpoint'
                    assert stream['network']=='xhttp' and stream['security']=='tls' and stream['sockopt']=={'interface':'Ethernet'},'Unexpected transport'
                    assert stream['tlsSettings']==({'serverName':LAB['server_name'],'alpn':['h3']} if kind=='h3' else {'serverName':LAB['server_name'],'fingerprint':'chrome','alpn':['h2']}),'Unexpected TLS settings'
                    assert stream['xhttpSettings']=={'host':LAB['server_name'],'path':LAB['path'],'mode':mode},'Unexpected XHTTP settings'
                    inbound['settings']['name']=ident;target['address']='127.0.0.1';target['port']=server_port;stream['sockopt']['interface']=loopback
                try:
                    for name,config in [('server',server_config),('client',client_config)]:
                        if name=='server':
                            path=root/(name+'.json');path.write_text(json.dumps(config))
                            server=subprocess.Popen([str(exe),'run','-config',str(path)],cwd=engine,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
                        else:
                            client=subprocess.Popen([str(owner),str(engine)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
                            client.stdin.write(json.dumps(config)+'\n');client.stdin.flush()
                            from concurrent.futures import ThreadPoolExecutor
                            pool=ThreadPoolExecutor(1)
                            try:
                                line=pool.submit(client.stdout.readline).result(timeout=20)
                                assert line,'Owner failed: '+client.stderr.read()[-500:]
                                child_pid=json.loads(line)['pid']
                            finally:pool.shutdown(wait=False)
                    until=time.monotonic()+30
                    while time.monotonic()<until:
                        assert server.poll() is None,'Server exited before adapter readiness'
                        assert client.poll() is None,'Engine exited before adapter readiness: '+client.stderr.read()[-1500:]
                        index=adapter(ident)
                        if index is not None:break
                        time.sleep(.25)
                    assert index is not None,'No Wintun adapter'
                    ps(f"Set-NetIPInterface -InterfaceIndex {index} -AddressFamily IPv4 -Dhcp Disabled; New-NetIPAddress -InterfaceIndex {index} -IPAddress '{LOCAL}' -PrefixLength 32 -PolicyStore ActiveStore | Out-Null; New-NetRoute -InterfaceIndex {index} -DestinationPrefix '{PREFIX}' -NextHop 0.0.0.0 -PolicyStore ActiveStore | Out-Null")
                    # Windows address creation returns before duplicate-address detection finishes.
                    until=time.monotonic()+30
                    while time.monotonic()<until:
                        state=ps(f"Get-NetIPAddress -InterfaceIndex {index} -IPAddress '{LOCAL}' | Select-Object -ExpandProperty AddressState")
                        if state=='Preferred':break
                        assert state not in ('Duplicate','Invalid'), 'Test address state: '+state
                        time.sleep(.25)
                    assert state=='Preferred','Test address did not become usable: '+state
                    row['address_state']=state
                    assert snapshot()==before,'Default route changed'
                    for _ in range(6):
                        c=http.client.HTTPConnection(TARGET,fixture.server_port,timeout=5 if label is None else 15,source_address=(LOCAL,0))
                        try:c.request('GET','/');reply=c.getresponse();assert reply.status==200 and reply.read()==token;row['local_http']+=1
                        finally:c.close()
                    if label:
                        # Upload and download of the same megabyte: packet-up and stream-one send differently.
                        body=secrets.token_bytes(1048576)
                        c=http.client.HTTPConnection(TARGET,fixture.server_port,timeout=60,source_address=(LOCAL,0))
                        try:c.request('POST','/echo',body=body);reply=c.getresponse();assert reply.status==200 and reply.read()==body;row['echo_bytes']=len(body)
                        finally:c.close()
                    # Exercise production process ownership with a real adapter and local traffic.
                    if row['stop_mode']=='explicit':
                        client.stdin.write('stop\n');client.stdin.flush();client.wait(timeout=15)
                        assert client.returncode==0,'Explicit stop failed'
                    elif row['stop_mode']=='owner-crash':stop(client)
                    else:
                        ps(f'Stop-Process -Id {child_pid} -Force')
                        client.wait(timeout=15)
                        assert client.returncode!=0,'Owner did not report engine crash'
                    assert not ps(f'Get-Process -Id {child_pid} -ErrorAction SilentlyContinue | Select-Object -ExpandProperty Id'),'Orphan Xray process'
                    row['process_exit']=True
                finally:
                    try:
                        if index is not None:
                            ps(f"Get-NetRoute -InterfaceIndex {index} -DestinationPrefix '{PREFIX}' -ErrorAction SilentlyContinue | Remove-NetRoute -Confirm:$false -ErrorAction SilentlyContinue; Get-NetIPAddress -InterfaceIndex {index} -IPAddress '{LOCAL}' -ErrorAction SilentlyContinue | Remove-NetIPAddress -Confirm:$false -ErrorAction SilentlyContinue")
                    finally:
                        try:stop(client)
                        finally:stop(server)
                    for _ in range(20):
                        if adapter(ident) is None:break
                        time.sleep(.25)
                    row['adapter_removed']=adapter(ident) is None;result['rounds'].append(row)
                    assert row['adapter_removed'],'Test adapter remains'
    finally:
        if trusted:
            removed=subprocess.run(['certutil.exe','-delstore','Root',trusted],capture_output=True,text=True,timeout=60)
            # Read the store through .NET: the Cert: drive is not available to Windows PowerShell started from PowerShell 7.
            left=ps("$s=New-Object Security.Cryptography.X509Certificates.X509Store('Root','LocalMachine');$s.Open('ReadOnly');@($s.Certificates | Where-Object {$_.Thumbprint -eq '"+trusted.upper()+"'}).Count;$s.Close()")
            result['lab_certificate_removed']=removed.returncode==0 and left=='0'
        if tls:shutil.rmtree(tls,ignore_errors=True)
        fixture.shutdown();fixture.server_close();thread.join(timeout=3)
        result['default_routes_unchanged']=snapshot()==before
        result['dns_unchanged']=dns_before==ps('Get-DnsClientServerAddress | Where-Object { $_.ServerAddresses.Count -gt 0 } | Sort-Object InterfaceIndex,AddressFamily | Select-Object InterfaceIndex,AddressFamily,ServerAddresses | ConvertTo-Json -Compress')
        result['test_route_absent']=not ps("Get-NetRoute -DestinationPrefix '"+PREFIX+"' -ErrorAction SilentlyContinue | Select-Object -ExpandProperty InterfaceIndex")
        result['passed']=len(result['rounds'])==len(labels) and all(x['local_http']==6 and x['process_exit'] and x['adapter_removed'] and (x['transport']=='vless' or x['echo_bytes']==1048576) for x in result['rounds']) and result['default_routes_unchanged'] and result['dns_unchanged'] and result['test_route_absent'] and (not configs or result.get('lab_certificate_removed') is True)
        result['http_transports']=[x['transport'] for x in result['rounds'] if x['transport']!='vless']
        output.write_text(json.dumps(result,indent=2));print(json.dumps(result),flush=True)
    assert result['passed']
if __name__=='__main__':
    try:main()
    except Exception as error:
        import traceback
        output=Path(sys.argv[2])
        result=json.loads(output.read_text()) if output.exists() else {}
        result.update(passed=False,error_type=type(error).__name__,error=str(error),traceback=traceback.format_exc())
        output.write_text(json.dumps(result,indent=2))
        raise
