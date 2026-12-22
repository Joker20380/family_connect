"""Strict pilot profile parsing: one peer, full tunnel, no executable hooks."""
import base64
import ipaddress
import re
import json
import uuid

MAX_PROFILE=16384
FIELDS={'Interface':{'PrivateKey','Address','DNS','MTU','ListenPort'},
        'Peer':{'PublicKey','PresharedKey','Endpoint','AllowedIPs','PersistentKeepalive'}}


AWG31_FIELDS=set("HeaderProtectionKey ContentPaddingAddition RandomTrailers DisableCookies".split())
AWG_FIELDS=set("Jc Jmin Jmax S1 S2 S3 S4 H1 H2 H3 H4 I1 I2 I3 I4 I5".split())
# HTTP tunnel profiles. tls-v1 is the original HTTP/2 packet-up contract and stays
# byte-for-byte compatible; h2-v1 is HTTP/2 over TLS and h3-v1 is HTTP/3 over QUIC,
# both able to use one bidirectional stream (stream-one) instead of split requests.
XHTTP_MODES={'vless-xhttp-tls-v1':('packet-up',),
             'vless-xhttp-h2-v1':('stream-one','packet-up'),
             'vless-xhttp-h3-v1':('stream-one','packet-up')}


def parse_tcp(text):
    """Credential envelope, never arbitrary Xray configuration or executable hooks."""
    if len(text.encode('utf-8')) > MAX_PROFILE: raise ValueError('Oversized TCP profile')
    def unique(pairs):
        result={}
        for key,value in pairs:
            if key in result: raise ValueError('Duplicate TCP field')
            result[key]=value
        return result
    p=json.loads(text,object_pairs_hook=unique)
    common={'type','server','port','id','server_name'}
    kind=p.get('type') if isinstance(p,dict) else None
    xhttp=isinstance(kind,str) and kind in XHTTP_MODES
    fields=common|({'path','mode'} if xhttp else {'public_key','short_id'})
    if not isinstance(p,dict) or set(p)!=fields or not (xhttp or kind=='vless-reality-v1'):
        raise ValueError('Unsupported TCP profile')
    if not all(isinstance(p[k],str) for k in fields-{'port'}):raise ValueError('Invalid TCP field')
    if type(p['port']) is not int or not 1<=p['port']<=65535:raise ValueError('Invalid TCP port')
    ip=ipaddress.IPv4Address(p['server'])
    if str(ip)!=p['server'] or ip.is_loopback or ip.packed[0] == 0 or ip.packed[0] >= 224:
        raise ValueError('IPv4 gateway required')
    if str(uuid.UUID(p['id']))!=p['id'] or uuid.UUID(p['id']).int==0:raise ValueError('Invalid TCP identity')
    if not re.fullmatch(r'(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}',p['server_name']) or len(p['server_name'])>253:
        raise ValueError('Invalid TLS server name')
    if xhttp:
        if p['mode'] not in XHTTP_MODES[kind] or not re.fullmatch(r'/[A-Za-z0-9_-]{16,128}/',p['path']):
            raise ValueError('Invalid XHTTP route')
    else:
        key=p['public_key']
        if not re.fullmatch(r'[A-Za-z0-9_-]{43}',key) or base64.urlsafe_b64encode(base64.urlsafe_b64decode(key+'=')).decode().rstrip('=')!=key or not any(base64.urlsafe_b64decode(key+'=')):
            raise ValueError('Invalid REALITY public key')
        if not re.fullmatch(r'(?:[0-9a-f]{2}){1,8}',p['short_id']):raise ValueError('Invalid REALITY short id')
    return p


def tcp_config(profile, interface):
    p=parse_tcp(json.dumps(profile))
    if not re.fullmatch(r'fctcp[0-9a-f]{8}',interface):raise ValueError('Invalid TCP interface')
    user={'id':p['id'],'encryption':'none'}
    if p['type'] in XHTTP_MODES:
        # QUIC has no uTLS fingerprint; ALPN alone selects HTTP/3 over UDP in the pinned core.
        tls={'serverName':p['server_name'],'alpn':['h3']} if p['type']=='vless-xhttp-h3-v1' else \
            {'serverName':p['server_name'],'fingerprint':'chrome','alpn':['h2']}
        stream={'network':'xhttp','security':'tls','tlsSettings':tls,
            'xhttpSettings':{'host':p['server_name'],'path':p['path'],'mode':p['mode']}}
    else:
        user['flow']='xtls-rprx-vision'
        stream={'network':'raw','security':'reality',
            'realitySettings':{'fingerprint':'chrome','serverName':p['server_name'],
                'password':p['public_key'],'shortId':p['short_id']}}
    stream['sockopt']={'mark':64630}
    return {'log':{'loglevel':'none'},
        'inbounds':[{'tag':'tun','protocol':'tun','settings':{'name':interface,'MTU':1280}}],
        'outbounds':[{'tag':'vpn','protocol':'vless','settings':{'vnext':[{
            'address':p['server'],'port':p['port'],'users':[user]}]},'streamSettings':stream}]}


def parse(text, *, allow_awg=False, allow_awg31=False):
    allowed={k:set(v) for k,v in FIELDS.items()}
    if allow_awg: allowed["Interface"].update(AWG_FIELDS)
    if allow_awg31:
        if not allow_awg: raise ValueError("AWG 3.1 requires explicit AWG support")
        allowed["Interface"].update(AWG31_FIELDS)
    if len(text.encode('utf-8'))>MAX_PROFILE or '\x00' in text:
        raise ValueError('Invalid profile size')
    sections={}; current=None
    for raw in text.splitlines():
        line=raw.split('#',1)[0].strip()
        if not line: continue
        if line.startswith('['):
            name=line[1:-1] if line.endswith(']') else ''
            if name not in FIELDS or name in sections: raise ValueError('One interface and one peer required')
            current=sections[name]={}; section=name; continue
        if current is None or '=' not in line: raise ValueError('Invalid profile')
        key,value=map(str.strip,line.split('=',1))
        if key not in allowed[section] or key in current or not value: raise ValueError('Unsupported field')
        current[key]=value
    if set(sections)!=set(FIELDS): raise ValueError('Incomplete profile')
    interface,peer=sections['Interface'],sections['Peer']
    for fields,key in [(interface,'PrivateKey'),(peer,'PublicKey')]:
        if len(base64.b64decode(fields.get(key,''),validate=True))!=32: raise ValueError('Invalid key')
    if 'PresharedKey' in peer and len(base64.b64decode(peer['PresharedKey'],validate=True))!=32: raise ValueError('Invalid key')
    if not interface.get('Address') or not interface.get('DNS'): raise ValueError('Address and DNS required')
    for value in interface['Address'].split(','): ipaddress.ip_interface(value.strip())
    for value in interface['DNS'].split(','): ipaddress.ip_address(value.strip())
    routes={str(ipaddress.ip_network(x.strip())) for x in peer.get('AllowedIPs','').split(',')}
    if routes!={'0.0.0.0/0','::/0'}: raise ValueError('Full IPv4 and IPv6 routes required')
    host,port=peer.get('Endpoint','').rsplit(':',1)
    ipaddress.ip_address(host.strip('[]'))
    if not 1<=int(port)<=65535: raise ValueError('Invalid endpoint')
    for field,low,high in [('MTU',1280,1500),('ListenPort',0,65535)]:
        if field in interface and not low<=int(interface[field])<=high: raise ValueError('Invalid interface option')
    if 'PersistentKeepalive' in peer and not 0<=int(peer['PersistentKeepalive'])<=65535: raise ValueError('Invalid keepalive')
    if set(interface) & (AWG_FIELDS | AWG31_FIELDS):
        validate_awg(interface)
    return sections


def validate(text, *, allow_awg=False, allow_awg31=False):
    sections=parse(text, allow_awg=allow_awg, allow_awg31=allow_awg31)
    return '\n\n'.join('['+name+']\n'+'\n'.join(k+' = '+v for k,v in fields.items()) for name,fields in sections.items())+'\n'


def validate_awg(fields):
    required=AWG_FIELDS-{f'I{i}' for i in range(1,6)}
    if not required <= set(fields): raise ValueError('Incomplete AWG 2 profile')
    for name, low, high in [('Jc',0,12),('Jmin',0,1280),('Jmax',0,1280)]+[(f'S{i}',0,256) for i in range(1,5)]:
        if not re.fullmatch(r'[0-9]{1,5}',fields[name]) or not low<=int(fields[name])<=high:
            raise ValueError('Invalid AWG padding')
    if int(fields['Jmin'])>int(fields['Jmax']): raise ValueError('Invalid AWG junk range')
    protected='HeaderProtectionKey' in fields
    if protected:
        raw=base64.b64decode(fields['HeaderProtectionKey'],validate=True)
        if len(raw)!=32 or not any(raw) or base64.b64encode(raw).decode()!=fields['HeaderProtectionKey']:
            raise ValueError('Invalid header protection key')
        if any(int(fields[f'S{i}'])<12 or fields[f'H{i}']!=str(i) for i in range(1,5)):
            raise ValueError('Invalid protected headers')
    for name in ('RandomTrailers','DisableCookies'):
        if name in fields and fields[name] not in ('true','false'):raise ValueError('Invalid AWG flag')
    if 'ContentPaddingAddition' in fields:
        v=fields['ContentPaddingAddition']
        if not re.fullmatch(r'[0-9]{1,5}(?:-[0-9]{1,5})?',v):raise ValueError('Invalid content padding')
        parts=list(map(int,v.split('-')))
        if not 0<=parts[0]<=parts[-1]<=256:raise ValueError('Invalid content padding')
    if fields.get('RandomTrailers')=='true' and len({fields[f'S{i}'] for i in range(1,5)})!=1:
        raise ValueError('Unequal random trailers')
    ranges=[]
    for name in ('H1','H2','H3','H4'):
        if not re.fullmatch(r'[0-9]{1,10}(?:-[0-9]{1,10})?',fields[name]): raise ValueError('Invalid AWG header')
        limits=list(map(int,fields[name].split('-')))
        lo,hi=limits[0],limits[-1]
        if not (1 if protected else 5)<=lo<=hi<=4294967295 or any(lo<=b and a<=hi for a,b in ranges):
            raise ValueError('Overlapping or invalid AWG headers')
        ranges.append((lo,hi))
    # Strict grammar: no hooks, arbitrary shell text or oversized signature packets.
    for name in (f'I{i}' for i in range(1,6)):
        if name not in fields: continue
        text=fields[name]; pos=0; size=0
        while pos<len(text):
            match=re.match(r'<(?:b 0x([0-9a-fA-F]+)|(r|rd|rc) ([0-9]{1,4})|(t))>',text[pos:])
            if not match: raise ValueError('Invalid AWG signature packet')
            if match[1]:
                if len(match[1])%2: raise ValueError('Invalid AWG bytes')
                size+=len(match[1])//2
            elif match[2]: size+=int(match[3])
            else: size+=4
            pos+=len(match[0])
        if not 1<=size<=1280: raise ValueError('Oversized AWG signature packet')
