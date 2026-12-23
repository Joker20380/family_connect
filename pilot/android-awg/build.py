"""Build one pinned WG-compatible/AWG JNI runtime. No root tools or public UAPI."""
import argparse,hashlib,json,os,shutil,subprocess,tempfile,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];OUT=ROOT/'clients/android/awg-generated'
parser=argparse.ArgumentParser()
parser.add_argument('--out',type=Path,default=OUT)
parser.add_argument('--abi',choices=('all','arm64-v8a','x86_64'),default='all')
args=parser.parse_args();OUT=args.out.resolve()
os.environ.pop('YANDEX_TELEMOST_OAUTH_TOKEN',None)
ANDROID='5420011143f9dd42831cc95fcdb0d6ac9bde868f';ENGINE='b5928efb6ca19f0153958460c3d141f04abc5c2e'
def run(*args,**kw):subprocess.run(args,check=True,**kw)
def tidy(cwd,env):
 # A checksum service/HTTP2 outage may be transient; every retry still verifies sums.
 for attempt in range(3):
  try:run('go','mod','tidy',cwd=cwd,env=env);return
  except subprocess.CalledProcessError:
   if attempt==2:raise
   print('Retrying verified Go module resolution',flush=True);time.sleep(2*(attempt+1))
def replace(text,old,new):
 assert text.count(old)==1,old
 return text.replace(old,new)
def checkout(url,rev,path):
 run('git','clone','--quiet',url,str(path));run('git','-C',str(path),'checkout','--quiet','--detach',rev)
 assert subprocess.check_output(['git','-C',str(path),'rev-parse','HEAD'],text=True).strip()==rev
assert subprocess.check_output(['go','version'],text=True).strip()=='go version go1.26.1 linux/amd64'
assert not OUT.exists(),'Use a clean generated output directory'
OUT.mkdir(parents=True)
with tempfile.TemporaryDirectory(prefix='fc-android-awg-') as temporary:
 temp=Path(temporary);android=temp/'android';engine=temp/'engine'
 checkout('https://github.com/amnezia-vpn/amneziawg-android',ANDROID,android)
 checkout('https://github.com/amnezia-vpn/amneziawg-go',ENGINE,engine)
 run('git','apply','--check',str(ROOT/'pilot/awg31/patches/0001-refresh-s4-after-tun-read.patch'),cwd=engine)
 run('git','apply',str(ROOT/'pilot/awg31/patches/0001-refresh-s4-after-tun-read.patch'),cwd=engine)
 run('git','apply','--check',str(ROOT/'pilot/android-awg/awg31-interface.patch'),cwd=android)
 run('git','apply',str(ROOT/'pilot/android-awg/awg31-interface.patch'),cwd=android)
 xray=temp/'xray'
 checkout('https://github.com/XTLS/Xray-core','d2758a023cd7f4174a5a5fa4ff66e487d4342ba0',xray)
 run('python3',str(ROOT/'pilot/android-tcp/host-check/build.py'),'--core',str(xray),'--output',str(temp/'tcp-diagnostics-check'),'--tests-only')
 run('git','apply','--check',str(ROOT/'pilot/android-tcp/xray-connection-diagnostics.patch'),cwd=xray)
 run('git','apply',str(ROOT/'pilot/android-tcp/xray-connection-diagnostics.patch'),cwd=xray)
 tun=xray/'proxy/tun/tun_android.go';code=tun.read_text().replace('\terr = unix.SetNonblock(fd, true)','\tif err != nil || fd < 3 { return nil, errors.New("invalid Android TUN descriptor") }\n\terr = unix.SetNonblock(fd, true)').replace('\t\t_ = unix.Close(fd)\n','');tun.write_text(code)
 # A TUN inbound has no socket workers. Xray's pinned revision never closes its
 # proxy, leaving gVisor's blocked read alive after the Android descriptor closes.
 # Stop the stack before native fd release so repeated sessions cannot retain VPNs.
 handler=xray/'proxy/tun/handler.go';code=handler.read_text()
 assert 'func (t *Handler) Close()' not in code
 code+='\nfunc (t *Handler) Close() error {\n\tif t.stack == nil { return nil }; err := t.stack.Close(); t.stack = nil; return err\n}\n'
 handler.write_text(code)
 always=xray/'app/proxyman/inbound/always.go';code=always.read_text()
 needle='\terrs = append(errs, h.mux.Close())'
 assert code.count(needle)==1
 code=code.replace(needle,'\tif len(h.workers) == 0 { errs = append(errs, common.Close(h.proxy)) }\n'+needle)
 always.write_text(code)
 source=android/'tunnel/src/main/java';dest=OUT/'java'
 for file in source.rglob('*.java'):
  if file.name in ('AwgQuickBackend.java','RootShell.java','ToolsInstaller.java'):continue
  target=dest/file.relative_to(source);target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(file.read_bytes())
 backend=dest/'org/amnezia/awg/backend/GoBackend.java';text=backend.read_text().replace('"wg-go"','"fc-awg"')
 # The native start protects the sockets itself, before the first packet (protect-bind.go).
 # Upstream does it after the start, when the first handshake may already be lost in the tunnel.
 text=replace(text,'awgTurnOn(tunnel.getName(), tun.detachFd(), goConfig)','awgTurnOn(tunnel.getName(), tun.detachFd(), goConfig, android.text.TextUtils.join(",", config.getInterface().getAddresses()), service)')
 for family in ('4','6'):text=replace(text,'            service.protect(awgGetSocketV'+family+'(currentTunnelHandle));\n','')
 # Preserve the shutdown future across a failed cleanup retry (backend state is already DOWN).
 text=text.replace('public final class GoBackend implements Backend {', 'public final class GoBackend implements Backend {\n    private java.util.concurrent.CompletableFuture<Void> pendingShutdown;\n    public void awaitShutdown() throws Exception { if(pendingShutdown!=null)try { pendingShutdown.get(3, TimeUnit.SECONDS); } catch(final TimeoutException e) { throw new IllegalStateException("VPN service shutdown timed out"); } }')
 # Await Android service destruction before another backend can reuse its ready future.
 text=text.replace('                vpnService.get(0, TimeUnit.NANOSECONDS).stopSelf();', '                final VpnService stoppingService=vpnService.get(0, TimeUnit.NANOSECONDS);\n                pendingShutdown=stoppingService.destroyed;\n                stoppingService.stopSelf();\n                awaitShutdown();')
 text=text.replace('public static class VpnService extends android.net.VpnService {', 'public static class VpnService extends android.net.VpnService {\n        public final java.util.concurrent.CompletableFuture<Void> destroyed=new java.util.concurrent.CompletableFuture<>();')
 text=text.replace('            super.onDestroy();', '            super.onDestroy();\n            destroyed.complete(null);')
 text=text.replace('public final class GoBackend implements Backend {', 'public final class GoBackend implements Backend {\n    public int ownedHandle() { return currentTunnelHandle; }')
 backend.write_text(text)
 natives=dest/'org/amnezia/awg/GoBackend.java'
 natives.write_text(replace(natives.read_text(),'awgTurnOn(String ifName, int tunFd, String settings)','awgTurnOn(String ifName, int tunFd, String settings, String addresses, android.net.VpnService service)'))
 native=android/'tunnel/tools/libwg-go';api=native/'api-android.go';text=api.read_text()
 for imp in ('net','os','os/signal','runtime','runtime/debug','strings'):text=text.replace('\n\t"'+imp+'"','')
 text=text.replace('\n\t"unsafe"','\n\t"unsafe"\n\t"sync"').replace('\n\t"github.com/amnezia-vpn/amneziawg-go/ipc"','')
 start=text.index('func init()');end=text.index('//export awgTurnOn',start)
 text=text[:start]+'var handlesMu sync.RWMutex\nfunc init(){tunnelHandles=make(map[int32]TunnelHandle)}\n\n'+text[end:]
 start=text.index('\ttag := cstring');end=text.index('\n\ttun, name, err',start)
 text=text[:start]+'\tlogger := device.NewLogger(device.LogLevelSilent, "")\n'+text[end:]
 text=text.replace('\n\tuapi   net.Listener','')
 start=text.index('\tvar uapi net.Listener');end=text.index('\n\terr = device.Up()',start);text=text[:start]+text[end:]
 text=text.replace('\n\t\tuapiFile.Close()','').replace('TunnelHandle{device: device, uapi: uapi}','TunnelHandle{device: device}')
 text=text.replace('\n\tif handle.uapi != nil {\n\t\thandle.uapi.Close()\n\t}','')
 text=text.replace('err = device.IpcSet(settings)\n\tif err != nil {\n\t\tunix.Close(int(tunFd))', 'err = device.IpcSet(settings)\n\tif err != nil {\n\t\tdevice.Close()')
 for name in ('awgTurnOn','awgTurnOff','awgGetSocketV4','awgGetSocketV6','awgGetConfig'):
  start=text.index('func '+name+'(');brace=text.index('{',start);lock='Lock' if name in ('awgTurnOn','awgTurnOff') else 'RLock';unlock='Unlock' if lock=='Lock' else 'RUnlock'
  text=text[:brace+1]+'\n handlesMu.'+lock+'();defer handlesMu.'+unlock+'()'+text[brace+1:]
 start=text.index('func awgVersion()');end=text.index('\nfunc main()',start);text=text[:start]+'func awgVersion() *C.char {return C.CString("FamilyConnect/'+ENGINE+'") }\n'+text[end:];api.write_text(text)
 text=api.read_text().replace(' handlesMu.Lock();defer handlesMu.Unlock()',' handlesMu.Lock();defer handlesMu.Unlock()\n defer func(){if handle<0{vpnService(service).release()}}()\n if tcpRunning.Load(){unix.Close(int(tunFd));return -1}',1)
 text=replace(text,'func awgTurnOn(interfaceName string, tunFd int32, settings string) int32 {','func awgTurnOn(interfaceName string, tunFd int32, settings, addresses string, service uintptr) (handle int32) {')
 text=text.replace('device *device.Device', 'device *device.Device\n health *healthTun\n service vpnService')
 text=replace(text,'device.NewDevice(tun, conn.NewStdNetBind(), logger)', 'device.NewDevice(probeTun, &protectedBind{Bind: conn.NewStdNetBind(), protect: vpnService(service).protect}, logger)')
 text=replace(text,'\tdevice := device.NewDevice(probeTun', '\tcarried, err := newRefusingTun(tun, addresses)\n\tif err != nil {\n\t\ttun.Close()\n\t\treturn -1\n\t}\n\tprobeTun := newHealthTun(carried)\n\tdevice := device.NewDevice(probeTun')
 text=replace(text,'TunnelHandle{device: device}', 'TunnelHandle{device: device, health: probeTun, service: vpnService(service)}')
 text=replace(text,'\thandle.device.Close()\n','\thandle.device.Close()\n\thandle.service.release()\n')
 api.write_text(text.replace('github.com/amnezia-vpn/amneziawg-go/', 'github.com/amnezia-vpn/amneziawg-go/v3/'))
 bridge=native/'jni.c';text=bridge.read_text()
 text=replace(text,'#include <stdlib.h>\n','#include <stdint.h>\n#include <stdlib.h>\n')
 text=replace(text,'extern int awgTurnOn(struct go_string ifname, int tun_fd, struct go_string settings);','extern int awgTurnOn(struct go_string ifname, int tun_fd, struct go_string settings, struct go_string addresses, uintptr_t service);')
 text=replace(text,'jstring ifname, jint tun_fd, jstring settings)','jstring ifname, jint tun_fd, jstring settings, jstring addresses, jobject service)')
 text=replace(text,'\tint ret = awgTurnOn(','\tconst char *addresses_str = (*env)->GetStringUTFChars(env, addresses, 0);\n\tsize_t addresses_len = (*env)->GetStringUTFLength(env, addresses);\n\tint ret = awgTurnOn(')
 text=replace(text,'\t(*env)->ReleaseStringUTFChars(env, settings, settings_str);\n','\t(*env)->ReleaseStringUTFChars(env, settings, settings_str);\n\t(*env)->ReleaseStringUTFChars(env, addresses, addresses_str);\n')
 text=replace(text,'\t\t.n = settings_len\n\t});','\t\t.n = settings_len\n\t}, (struct go_string){\n\t\t.str = addresses_str,\n\t\t.n = addresses_len\n\t}, (uintptr_t)(*env)->NewGlobalRef(env, service));')
 bridge.write_text(text)
 for name in ('health-tun.go','health-android.go','protect-bind.go','protect-android.go','refuse-tun.go'):shutil.copy2(ROOT/'pilot/android-awg'/name,native/name)
 for name in ('tcp-android.go','tcp-jni.c'):shutil.copy2(ROOT/'pilot/android-tcp'/name,native/name)
 run('go','mod','edit','-replace','github.com/xtls/xray-core='+str(xray),cwd=native)
 run('go','mod','edit','-require','github.com/xtls/xray-core@v0.0.0',cwd=native)
 run('go','mod','edit','-droprequire','github.com/amnezia-vpn/amneziawg-go',cwd=native)
 run('go','mod','edit','-require','github.com/amnezia-vpn/amneziawg-go/v3@v3.0.0','-replace','github.com/amnezia-vpn/amneziawg-go/v3='+str(engine),cwd=native)
 env=os.environ.copy();env['GOTOOLCHAIN']='local'
 # Everything below runs with a Go runtime whose clock counts the sleep of the phone; the patch says why.
 goroot=temp/'go';shutil.copytree(subprocess.check_output(['go','env','GOROOT'],text=True).strip(),goroot)
 run('chmod','-R','u+w',str(goroot)) # A toolchain that Go downloaded itself is read-only.
 run('git','apply',str(ROOT/'pilot/android-awg/go-boottime.patch'),cwd=goroot,env=os.environ|{'GIT_CEILING_DIRECTORIES':str(temp)})
 for name in ('sys_linux_386','sys_linux_amd64','time_linux_amd64','sys_linux_arm','sys_linux_arm64'):
  code=(goroot/f'src/runtime/{name}.s').read_text();assert 'CLOCK_BOOTTIME' in code and 'CLOCK_MONOTONIC' not in code,name
 env['GOROOT']=str(goroot);tidy(native,env)
 for name in ('health-tun_test.go','protect-bind_test.go','refuse-tun_test.go'):shutil.copy2(ROOT/'pilot/android-awg'/name,native/name)
 run('go','test','-race','-count=1','health-tun.go','health-tun_test.go','protect-bind.go','protect-bind_test.go','refuse-tun.go','refuse-tun_test.go',cwd=native,env=env)
 run('go','build','-trimpath','-buildvcs=false','-o',str(OUT/'xray-peer'),'./main',cwd=xray,env=env)
 # Same in-memory encrypted UDP echo peer used for isolated Windows acceptance, portable source.
 peer=engine/'cmd/fc-android-peer';peer.mkdir(parents=True);(peer/'main.go').write_text((ROOT/'pilot/android-awg/peer.go').read_text().replace('github.com/amnezia-vpn/amneziawg-go/', 'github.com/amnezia-vpn/amneziawg-go/v3/'))
 run('go','build','-trimpath','-buildvcs=false','-o',str(OUT/'peer-fixture'),'./cmd/fc-android-peer',cwd=engine,env=env)
 app_peer=engine/'cmd/fc-app-vpn-peer';app_peer.mkdir(parents=True)
 (app_peer/'main.go').write_bytes((ROOT/'pilot/android-app-vpn/peer.go').read_bytes())
 run('go','build','-trimpath','-buildvcs=false','-o',str(OUT/'app-vpn-peer'),'./cmd/fc-app-vpn-peer',cwd=engine,env=env)
 wg=temp/'wireguard'
 checkout('https://github.com/WireGuard/wireguard-go','ecfc5a8d54462e18e13c72173e2623d16d8e25a0',wg)
 wgpeer=wg/'cmd/fc-android-peer';wgpeer.mkdir(parents=True)
 (wgpeer/'main.go').write_text((ROOT/'pilot/android-awg/peer.go').read_text().replace('github.com/amnezia-vpn/amneziawg-go','golang.zx2c4.com/wireguard'))
 run('go','build','-trimpath','-buildvcs=false','-o',str(OUT/'wg-peer-fixture'),'./cmd/fc-android-peer',cwd=wg,env=env)
 ndk=Path(os.environ['ANDROID_NDK_HOME'])/'toolchains/llvm/prebuilt/linux-x86_64/bin'
 hashes={};abis={'arm64-v8a':('arm64','aarch64-linux-android26-clang'),'armeabi-v7a':('arm','armv7a-linux-androideabi26-clang'),'x86':('386','i686-linux-android26-clang'),'x86_64':('amd64','x86_64-linux-android26-clang')}
 for abi,(arch,cc) in abis.items():
  if args.abi!='all' and abi!=args.abi:continue
  output=OUT/'jniLibs'/abi/'libfc-awg.so';output.parent.mkdir(parents=True)
  cross=env|{'GOOS':'android','GOARCH':arch,'CGO_ENABLED':'1','CC':str(ndk/cc),'CGO_LDFLAGS':'-Wl,-soname=libfc-awg.so -Wl,-z,max-page-size=16384'}
  if arch=='arm':cross['GOARM']='7'
  run('go','build','-trimpath','-buildvcs=false','-ldflags=-buildid=','-buildmode=c-shared','-o',str(output),cwd=native,env=cross)
  hashes[abi]=hashlib.sha256(output.read_bytes()).hexdigest()
 licenses=OUT/'assets/awg-licenses';licenses.mkdir(parents=True)
 shutil.copy2(xray/'LICENSE',licenses/'Xray.txt')
 shutil.copy2(ROOT/'pilot/android-tcp/xray-connection-diagnostics.patch',licenses/'xray-connection-diagnostics.patch')
 gvisor=Path(subprocess.check_output(['go','list','-m','-f','{{.Dir}}','gvisor.dev/gvisor'],cwd=native,env=env,text=True).strip());shutil.copy2(gvisor/'LICENSE',licenses/'gVisor.txt')
 shutil.copy2(android/'COPYING',licenses/'Android.txt');shutil.copy2(engine/'LICENSE',licenses/'Engine.txt')
 manifest={'android_revision':ANDROID,'engine_revision':ENGINE,'transport_version':'3.1','engine_patch_sha256':hashlib.sha256((ROOT/'pilot/awg31/patches/0001-refresh-s4-after-tun-read.patch').read_bytes()).hexdigest(),'interface_patch_sha256':hashlib.sha256((ROOT/'pilot/android-awg/awg31-interface.patch').read_bytes()).hexdigest(),'go':'1.26.1','ndk':'28.2.13676358','abis':hashes,'jni_source_sha256':hashlib.sha256(api.read_bytes()).hexdigest(),'public_uapi':False,'root_backend':False,'single_runtime':True,'xray_revision':'d2758a023cd7f4174a5a5fa4ff66e487d4342ba0','tcp_source_sha256':hashlib.sha256((native/'tcp-android.go').read_bytes()).hexdigest(),'tcp_jni_sha256':hashlib.sha256((native/'tcp-jni.c').read_bytes()).hexdigest(),'go_sum_sha256':hashlib.sha256((native/'go.sum').read_bytes()).hexdigest(),'wg_peer_revision':'ecfc5a8d54462e18e13c72173e2623d16d8e25a0'}
 manifest['health_tun_sha256']=hashlib.sha256((native/'health-tun.go').read_bytes()).hexdigest()
 manifest['health_android_sha256']=hashlib.sha256((native/'health-android.go').read_bytes()).hexdigest()
 manifest['protect_bind_sha256']=hashlib.sha256((native/'protect-bind.go').read_bytes()).hexdigest()
 manifest['protect_android_sha256']=hashlib.sha256((native/'protect-android.go').read_bytes()).hexdigest()
 manifest['refuse_tun_sha256']=hashlib.sha256((native/'refuse-tun.go').read_bytes()).hexdigest()
 manifest['go_boottime_patch_sha256']=hashlib.sha256((ROOT/'pilot/android-awg/go-boottime.patch').read_bytes()).hexdigest()
 manifest['tcp_diagnostics_patch_sha256']=hashlib.sha256((ROOT/'pilot/android-tcp/xray-connection-diagnostics.patch').read_bytes()).hexdigest()
 manifest['source_revision']=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()
 manifest['builder_sha256']=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
 manifest['ndk']=dict(line.strip().split(' = ',1) for line in (Path(os.environ['ANDROID_NDK_HOME'])/'source.properties').read_text().splitlines() if ' = ' in line)['Pkg.Revision']
 (OUT/'assets/awg-build.json').write_text(json.dumps(manifest,indent=2)+'\n')
print(json.dumps(manifest))
