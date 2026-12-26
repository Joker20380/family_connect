"""Two synthetic Linux peers; tests run on a disposable emulator only."""
import json,os,subprocess,threading,queue,sys,traceback
from pathlib import Path
assert os.environ.get('GITHUB_ACTIONS')=='true'
r=Path(__file__).resolve().parents[2];processes=[];passed=False
sys.path.insert(0,str(r/'pilot/android-tcp'))
from fixture import peers
try:
 for awg,port in [(False,51820),(True,51821)]:
  params='jc=3\njmin=40\njmax=80\ns1=16\ns2=16\ns3=16\ns4=16\nh1=1\nh2=2\nh3=3\nh4=4\nheader_protection_key=0303030303030303030303030303030303030303030303030303030303030303\ncontent_padding_addition=0-32\nrandom_trailers=true\ndisable_cookies=false\ni1=<b 0x11223344><r 16>\n' if awg else ''
  address='10.78.0.4/32\nallowed_ip=fd78:92::4/128' if awg else '10.77.0.4/32\nallowed_ip=fd77:92::4/128'
  config='private_key='+'02'*32+'\nlisten_port='+str(port)+'\n'+params+'public_key=a4e09292b651c278b9772c569f5fa9bb13d906b46ab68c9df9dc2b4409f8a209\nallowed_ip='+address+'\n\n'
  peer=subprocess.Popen([str(r/'clients/android/awg-generated'/('peer-fixture' if awg else 'wg-peer-fixture'))],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True,env=os.environ|{"FC_PEER_DROP_FILE":str(r/("android-auto-awg.drop" if awg else "android-auto-wg.drop"))});processes.append(peer)
  peer.stdin.write(json.dumps({'config':config}));peer.stdin.close();q=queue.Queue();threading.Thread(target=lambda:q.put(peer.stdout.readline().strip()),daemon=True).start();assert q.get(timeout=20)=='ready'
 with peers(r) as counts,(r/'android-awg-runtime.log').open('w') as log:
  counts.begin_tests()
  # Android diagnostic acceptance does not build the MESH library and says so; everywhere else its test must run.
  without_mesh=['-Pandroid.testInstrumentationRunnerArguments.notClass=com.familyconnect.app.ProvisioningDiagnosticRuntimeTest'] if os.environ.get('FC_WITHOUT_MESH_LIBRARY')=='true' else []
  result=subprocess.run(['gradle','--no-daemon',':app:connectedDebugAndroidTest','-Pandroid.testInstrumentationRunnerArguments.fc_disposable=true',*without_mesh],cwd=r/'clients/android',stdout=log,stderr=subprocess.STDOUT)
 print((r/'android-awg-runtime.log').read_text(),flush=True)
 result.check_returncode()
 from storage_restart import check as storage_restart
 storage_restart(r)
 assert counts["http"]>=24 and counts["dns"]>=4
 passed=True
except BaseException:
 with (r/"android-tcp-runner.log").open("w") as log:traceback.print_exc(file=log)
 raise
finally:
 for peer in processes:
  if peer.poll() is None:peer.kill();peer.wait(timeout=10)
  peer.stdout.close()
 with (r/'android-consent.log').open('wb') as log:
  try:
   result=subprocess.run(['adb','logcat','-d','-b','main','-b','events','-s','am_anr:I','am_crash:I','FCConsent:I','*:S'],stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=20)
   log.write(result.stdout[-65536:])
   # Which process made Android cover the VPN confirmation, also when the test got past its window.
   events=[line[:400] for line in result.stdout.decode(errors='replace').splitlines() if any(mark in line for mark in ('am_anr','am_crash','not_responding','observation'))]
   print('\n'.join(['VPN confirmations and processes that stopped:',*events[-40:]]),flush=True)
  except (OSError,subprocess.TimeoutExpired) as failure:log.write(json.dumps({'capture_error':type(failure).__name__}).encode())
 with (r/'android-awg-crash.log').open('w') as log:
  subprocess.run(['adb','logcat','-d','-b','crash'],stdout=log,stderr=subprocess.STDOUT,timeout=20)
 # A process that ends in the middle leaves its reason only here.
 if not passed:print('Processes that ended:',*(line[:300] for line in (r/'android-awg-crash.log').read_text(errors='replace').splitlines()[-80:]),sep='\n',flush=True)
 with (r/'android-awg-app.log').open('w') as log:
  subprocess.run(['adb','logcat','-d','-b','main','-b','system','-b','crash','-t','2000'],stdout=log,stderr=subprocess.STDOUT,timeout=20)
