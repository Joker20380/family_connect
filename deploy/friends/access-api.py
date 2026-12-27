"""Loopback invite/identity API. Public access only through the existing TLS ingress."""
import base64,ipaddress,json,logging,re,subprocess,threading,time,sys
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
ROOT=Path('/opt/apps/family_connect/friends-access')
if __name__=='__main__':sys.path.insert(0,str(ROOT/'app'))
from control.friends.access import Access,Busy,Rejected,Stale
from control.friends.chat import ChatAccess
from control.friends.chat_sync import synchronize
from control.friends.issued_configuration import IssuedConfigurations,Refused,Unreachable
from control.friends.referrals import Referrals,Exhausted,RateLimited
from control.friends.subscription import Unsupported as SubscriptionUnsupported
access=Access(ROOT/'access.db');slots=threading.BoundedSemaphore(4)
chat_access=ChatAccess(access)
issued=IssuedConfigurations(lambda:ROOT/'issued-configurations.sqlite',lambda:access.clock())
# After an accepted proof every failure is ours: 503, never a refusal or an invalid request.
CONFIGURATION_STAGES=('catalog','access','registration')

def unique(pairs):
 result={}
 for key,value in pairs:
  if key in result:raise ValueError()
  result[key]=value
 return result

def configuration_catalog(country,device=None):
 if device is not None:
  from control.friends.gateway_routing import configuration
  assigned=configuration(access,ROOT,country,device)
  if assigned is not None:return assigned
 raw=(ROOT/'catalog.json').read_bytes()
 if len(raw)>16384:raise ValueError('Oversized catalog')
 catalog=json.loads(raw,object_pairs_hook=unique)
 payload=json.loads(base64.b64decode(catalog['payload'],validate=True),object_pairs_hook=unique)
 gateways=[gateway for gateway in payload['gateways'] if gateway['country']==country]
 if len(gateways)!=1:raise ValueError('Ambiguous gateway')
 host=gateways[0]['tcp']['server']
 address=ipaddress.IPv4Address(host)
 if str(address)!=host or address.is_loopback or address.packed[0]==0 or address.packed[0]>=224:
  raise ValueError('Invalid gateway address')
 return catalog,host

def register(local,host,record):
 """Asks the selected VPN server to accept this device and returns the address that it assigned.

 local: the gateway of this very host (the country `ru` of the earlier request); every other server,
 the servers of the signed list included, is asked over the pinned SSH channel.
 """
 if local:command=['/usr/bin/python3','/opt/apps/family_connect/friends-awg/awg-gateway.py','register']
 else:command=['/usr/bin/ssh','-i','/opt/apps/family_connect/friends-awg/registration-key','-o','IdentitiesOnly=yes','-o','BatchMode=yes','-o','ConnectTimeout=5','-o','StrictHostKeyChecking=yes','-o','UserKnownHostsFile=/opt/apps/family_connect/friends-awg/known_hosts','root@'+host,'register']
 try:reply=subprocess.run(command,input=json.dumps(record).encode(),capture_output=True,timeout=15)
 except subprocess.TimeoutExpired:raise Unreachable('REGISTRATION_TIMEOUT') from None
 # 255 is the SSH client itself: there was no answer from the VPN server.
 if reply.returncode==255 and not local:raise Unreachable('SSH_UNAVAILABLE')
 if reply.returncode:raise Refused('REGISTRATION_FAILED')
 try:
  assigned=json.loads(reply.stdout)
  if assigned['public_key']==record['public_key'] and assigned['transport']=='amneziawg-3.1':return assigned['address']
 except (ValueError,KeyError,TypeError):pass
 raise Refused('INVALID_REGISTRATION_REPLY')

def renewed(node,identity):
 """The later confirmation repeats the access decision, because the device may have been revoked meanwhile."""
 if not access.allowed(identity['device']):raise Rejected()
 if node is None:return identity
 from control.friends.transport_policy import configuration_decision
 return configuration_decision(access,ROOT,node,identity)

def listed_path(path):
 """`/friends/server-configuration/<id>` for a server of the signed list; the two built-in servers keep their own path."""
 from control.friends.server_catalog import listed
 return path.startswith('/friends/server-configuration/') and listed(path[len('/friends/server-configuration/'):])

class Handler(BaseHTTPRequestHandler):
 def log_message(self,*args):pass
 def reply(self,status,value):
  raw=json.dumps(value,ensure_ascii=False,separators=(',',':')).encode();self.send_response(status);self.send_header('Content-Type','application/json');self.send_header('Cache-Control','no-store');self.send_header('Content-Length',str(len(raw)));self.end_headers();self.wfile.write(raw)
 def unavailable(self,phase,error,started):
  """The journal names the stage and its fixed code only; messages of other errors may contain request data."""
  code=str(error) if re.fullmatch('[A-Z][A-Z_]{2,63}',str(error)) else 'UNCLASSIFIED'
  logging.getLogger(__name__).warning('configuration stage=%s error=%s code=%s duration_ms=%d',phase,type(error).__name__,code,(time.monotonic()-started)*1000)
  self.reply(503,{'error':'unavailable'})
 def do_POST(self):
  self.connection.settimeout(5)
  if self.path not in ('/friends/challenge','/friends/activate','/friends/restricted-readiness','/friends/restricted-readiness/challenge','/friends/restricted-readiness/ack-challenge','/friends/restricted-readiness/ack','/friends/configuration/ru','/friends/configuration/nl','/friends/gateway-configuration/nl-amsterdam-1','/friends/gateway-configuration/nl-amsterdam-2','/friends/chat/challenge','/friends/chat/register','/friends/referral/issue','/friends/referral/claim','/friends/device/status','/friends/device/subscription','/friends/device/support','/friends/device/diagnostics','/friends/device/technical-metadata/v1','/friends/notices/publish','/friends/notices/device/role','/friends/notices/device/publish','/friends/notices/device/list','/friends/notices/device/edit') and not listed_path(self.path):self.reply(404,{'error':'not-found'});return
  if not slots.acquire(blocking=False):self.reply(429,{'error':'busy'});return
  phase='http_parse';started=time.monotonic()
  try:
   size=int(self.headers.get('Content-Length','0'));assert 0<size<=(32768 if self.path in ('/friends/notices/publish','/friends/notices/device/publish','/friends/notices/device/list','/friends/notices/device/edit') else 8192) and self.headers.get('Content-Type','').split(';')[0]=='application/json'
   value=json.loads(self.rfile.read(size),object_pairs_hook=unique)
   if self.path.startswith('/friends/restricted-readiness'):
    phase='handler_import'
    from control.friends.restricted import request
    phase='dispatch'
    action='fetch' if self.path=='/friends/restricted-readiness' else self.path.rsplit('/',1)[1]
    result=request(access,action,value,request_id=self.headers.get('X-FC-Probe-ID'))
   elif self.path.startswith('/friends/notices/device/'):
    from control.friends.notices import device_request,NoticeDenied,NoticeConflict
    try:result=device_request(access,ROOT/'notices.sqlite',Path('/opt/apps/family_connect/state-product-https/config/downloads/family-connect-events-v1.json'),self.path.rsplit('/',1)[1],value)
    except NoticeDenied:raise Rejected()
    except NoticeConflict:self.reply(409,{'error':'notice-changed'});return
   elif self.path=='/friends/notices/publish':
    from control.friends.notices import publish,NoticeDenied
    try:result=publish(ROOT/'notices.sqlite',Path('/opt/apps/family_connect/state-product-https/config/downloads/family-connect-events-v1.json'),self.headers.get('Authorization',''),value)
    except NoticeDenied:raise Rejected()
   elif self.path=='/friends/referral/issue':
    result=Referrals(access,(ROOT/'referral.key').read_bytes()).issue(value)
   elif self.path=='/friends/referral/claim':
    assert set(value)=={'token','request_id'}
    result=Referrals(access,(ROOT/'referral.key').read_bytes()).claim(**value)
   elif self.path=='/friends/chat/challenge':
    assert set(value)=={'public_identity','wireguard_public_key','chat_public'}
    result=chat_access.challenge(**value)
   elif self.path=='/friends/chat/register':
    support_protocol=value.pop('support_protocol',None)
    assert support_protocol is None or type(support_protocol) is int and support_protocol==1
    assert set(value)=={'proof','chat_public','chat_signature'}
    result=chat_access.register(**value)
    if (ROOT/'chat-node.json').exists():
     snapshot,node=synchronize(chat_access)
     if value['chat_public'] not in snapshot['public_keys']:raise Rejected()
     result.update(status='active',node=node)
     from control.friends.chat_publishers import configured
     publisher_config=configured(ROOT/'chat-publishers.json',result['device'],value['chat_public'],node['expires_at'],int(access.clock()))
     if publisher_config is not None:result['publisher_configuration']=publisher_config
     if support_protocol==1 and (ROOT/'chat-support.json').exists():
      from control.friends.support import enroll
      result['support_configuration']=enroll(access,ROOT/'chat-support.json',result['device'],value['chat_public'],node['expires_at'])
   elif self.path=='/friends/challenge':
    assert set(value)=={'public_identity','wireguard_public_key','purpose','invitation'}
    result=access.challenge(**value)
   elif self.path=='/friends/activate':
    record=access.complete(value,'activate');result={'device':record['device'],'status':'active'}
   elif self.path=='/friends/device/status':
    result=access.status(value)
   elif self.path=='/friends/device/subscription':
    from control.friends.subscription import request
    result=request(access,value)
   elif self.path=='/friends/device/diagnostics':
    from control.friends.diagnostics import request
    result=request(access,ROOT/'diagnostics.sqlite',value)
   elif self.path=='/friends/device/technical-metadata/v1':
    from control.friends.technical_metadata import request
    result=request(access,ROOT/'technical-metadata.sqlite',value)
   elif self.path=='/friends/device/support':
    from control.friends.support_ids import request
    result=request(access,value)
   else:
    target=self.path.rsplit('/',1)[1];explicit=self.path.startswith('/friends/gateway-configuration/');listed=self.path.startswith('/friends/server-configuration/')
    country=target[:2] if listed else 'nl' if explicit else target
    phase='proof'
    record=access.complete(value,'server:'+target if listed else 'gateway:'+target if explicit else country)
    phase='catalog'
    if listed:
     # A server of the signed list: the catalogue of schema 4, installed offline; the built-in two never come this way.
     from control.friends.server_catalog import configuration
     catalog,host=configuration(access,ROOT,target,record['device'])
    elif explicit:
     from control.friends.gateway_selection import configuration
     catalog,host=configuration(access,ROOT,target,record['device'])
    else:catalog,host=configuration_catalog(country,record['device'])
    def answer(node):
     nonlocal phase
     phase='registration'
     identity={name:record[name] for name in ('device','public_key','tcp_id')}
     address=issued.address(target,host,record,lambda current:register(country=='ru' and not listed,host,current),lambda:renewed(node,identity))
     result={'device':record['device'],'country':country,'address':address,'tcp_id':record['tcp_id'],'catalog':catalog}
     if explicit or listed:result['gateway_id']=target
     return result
    if listed:
     # A server of the signed list is not a node of the paid-transport enforcement (that stays with the built-in two): no decision is consulted.
     result=answer(None);phase='reply';self.reply(200,result);return
    phase='access'
    from control.friends.transport_policy import configuration_decision,node_for_host
    node=node_for_host(ROOT,host)
    if node is not None:record=configuration_decision(access,ROOT,node,record)
    result=answer(node)
   phase='reply'
   self.reply(200,result)
  except SubscriptionUnsupported:self.reply(501,{'error':'subscription-unsupported'})
  except Exhausted:self.reply(410,{'error':'referral-pool-exhausted'})
  except RateLimited:self.reply(429,{'error':'referral-rate-limited'})
  except Busy:self.reply(429,{'error':'busy'})
  except Rejected as error:
   if phase=='proof' and isinstance(error,Stale):self.reply(400,{'error':'stale-proof'})
   else:self.reply(403,{'error':'access-rejected'})
  except (ValueError,AssertionError,KeyError,TypeError) as error:
   if phase in CONFIGURATION_STAGES:self.unavailable(phase,error,started)
   else:self.reply(400,{'error':'invalid-request'})
  except Exception as error:
   if phase=='reply':return # The client has gone; a second answer would only be appended to the first one.
   if phase in CONFIGURATION_STAGES or phase=='proof':self.unavailable(phase,error,started);return
   if self.path=='/friends/restricted-readiness/challenge' and type(error).__name__!='ChallengeUnavailable':
    logging.getLogger(__name__).warning('restricted_challenge stage=%s reason=%s',phase,'INTERNAL_DEPENDENCY_FAILURE' if phase=='handler_import' else 'INTERNAL_ERROR')
   self.reply(503,{'error':'unavailable'})
  finally:slots.release()
def main():
 import argparse
 global ROOT,access,chat_access
 parser=argparse.ArgumentParser(description=__doc__)
 parser.add_argument('--root',type=Path,default=ROOT)
 parser.add_argument('--port',type=int,default=18084)
 parser.add_argument('--readiness-ack',metavar='CORRELATION_ID')
 parser.add_argument('--material',type=Path)
 parser.add_argument('--gateway-routing-request',type=Path)
 args=parser.parse_args()
 ROOT=args.root.resolve();access=Access(ROOT/'access.db');chat_access=ChatAccess(access)
 if args.gateway_routing_request is not None:
  from control.friends.gateway_routing import administer,canonical,parse,private_read,require
  try:
   import os
   require(os.geteuid()==0 and args.readiness_ack is None and args.material is None)
   require(args.root.is_absolute() and str(ROOT)==str(args.root))
   request_path=args.gateway_routing_request
   require(request_path.is_absolute())
   request=parse(private_read(request_path.parent,request_path.name,8192).decode())
   result=administer(access,ROOT,request)
  except Exception:
   print(canonical(dict(result='REJECTED',cause='ROUTING_REQUEST_REJECTED')).decode());raise SystemExit(1) from None
  print(canonical(result).decode());return
 if args.readiness_ack is not None:
  from scripts.read_readiness_ack import inspect
  if args.material is None:parser.error('--material required for ACK readback')
  try:print(json.dumps(inspect(ROOT/'access.db',args.material,args.readiness_ack)))
  except Exception:print(json.dumps(dict(version=1,status='UNKNOWN',reason='READBACK_UNAVAILABLE')));raise SystemExit(1) from None
  return
 from control.friends.diagnostics import start_retention
 retention=start_retention(ROOT/'diagnostics.sqlite')
 from control.friends.technical_metadata import start_retention as start_metadata_retention
 metadata_retention=start_metadata_retention(ROOT/'technical-metadata.sqlite')
 try:ThreadingHTTPServer(('127.0.0.1',args.port),Handler).serve_forever()
 finally:retention.set();metadata_retention.set()

if __name__=='__main__':main()
