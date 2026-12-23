"""Synthetic profiles only; native network acceptance is scripts/check_xhttp.py."""
import json
import pytest
from clients.desktop.profile_config import parse_tcp, tcp_config
from scripts.xhttp_gateway_config import origin_config, nginx_config

PROFILE = dict(type='vless-xhttp-tls-v1', server='192.0.2.1', port=443,
    id='00000000-0000-4000-8000-000000000001', server_name='edge.example.com',
    path='/fc_test_only_path_1234/', mode='packet-up')


def test_client_tls_and_route_are_bound():
    p = parse_tcp(json.dumps(PROFILE))
    c = tcp_config(p, 'fctcp12345678')
    assert len(c['outbounds']) == 1
    outbound = c['outbounds'][0]
    assert outbound['settings']['vnext'][0]['users'] == [{'id': p['id'], 'encryption': 'none'}]
    stream = outbound['streamSettings']
    assert stream['security'] == 'tls' and stream['network'] == 'xhttp'
    assert stream['tlsSettings'] == dict(serverName=p['server_name'], fingerprint='chrome', alpn=['h2'])
    assert stream['xhttpSettings'] == dict(host=p['server_name'], path=p['path'], mode='packet-up')
    assert stream['sockopt']['mark'] == 64630


@pytest.mark.parametrize('field,value', [
    ('path','/'), ('path','/short/'), ('path','/../0123456789abcdef/'),
    ('path','/0123456789abcdef/?x=1'), ('path','/0123456789abcdef%2f/'),
    ('path','/0123456789abcdef/\n'), ('path','/'+'a'*129+'/'),
    ('mode','auto'), ('mode','stream-one'), ('server_name','x.example;return 200'),
    ('server','127.0.0.1'), ('server','0.0.0.0'), ('server','224.0.0.1'),
    ('server','edge.example.com'), ('port',True), ('port',443.0),
    ('id','00000000-0000-0000-0000-000000000000'), ('allowInsecure',True),
    ('extra',{}), ('downloadSettings',{}), ('public_key','a'*43), ('short_id','abcd'),
])
def test_invalid_or_unbounded_options_rejected(field,value):
    with pytest.raises(ValueError): parse_tcp(json.dumps({**PROFILE,field:value}))


def test_duplicate_rejected():
    with pytest.raises(ValueError): parse_tcp(json.dumps(PROFILE)[:-1]+',"mode":"packet-up"}')


def test_origin_not_a_public_plaintext_listener():
    c = origin_config(PROFILE)
    inbound = c['inbounds'][0]
    assert inbound['listen'] == '127.0.0.1'
    assert inbound['settings']['clients'] == [{'id': PROFILE['id']}]
    assert c['routing']['rules'][0]['outboundTag'] == 'blocked'
    nginx = nginx_config(PROFILE)
    assert 'proxy_buffering off;' in nginx and 'access_log off;' in nginx
    assert 'location ^~ '+PROFILE['path'] in nginx
    for port in [True, 0, 80, 65536]:
        with pytest.raises(ValueError): origin_config(PROFILE, port)


def test_renderer_creates_private_files_and_refuses_overwrite(tmp_path):
    import os
    import stat
    import subprocess
    import sys
    source=tmp_path/'profile.json'; source.write_text(json.dumps(PROFILE)); source.chmod(0o600)
    output=tmp_path/'origin'
    command=[sys.executable,'-m','scripts.xhttp_gateway_config','--profile',str(source),'--output',str(output)]
    result=subprocess.run(command,capture_output=True,text=True)
    assert result.returncode==0 and PROFILE['id'] not in result.stdout+result.stderr
    assert stat.S_IMODE(output.stat().st_mode)==0o700
    for name in ('origin.json','nginx.conf'):
        assert stat.S_IMODE((output/name).stat().st_mode)==0o600
    before=(output/'origin.json').read_bytes()
    result=subprocess.run(command,capture_output=True,text=True)
    assert result.returncode!=0 and (output/'origin.json').read_bytes()==before


@pytest.mark.parametrize('kind,alpn', [('vless-xhttp-h2-v1','h2'), ('vless-xhttp-h3-v1','h3')])
@pytest.mark.parametrize('mode', ['stream-one', 'packet-up'])
def test_http2_and_http3_client_configuration(kind, alpn, mode):
    profile = {**PROFILE, 'type': kind, 'mode': mode}
    stream = tcp_config(parse_tcp(json.dumps(profile)), 'fctcp12345678')['outbounds'][0]['streamSettings']
    assert stream['network'] == 'xhttp' and stream['security'] == 'tls'
    assert stream['tlsSettings']['alpn'] == [alpn] and stream['tlsSettings']['serverName'] == PROFILE['server_name']
    assert 'allowInsecure' not in stream['tlsSettings']
    # uTLS fingerprints exist only for TCP TLS; QUIC uses standard TLS 1.3.
    assert ('fingerprint' in stream['tlsSettings']) == (alpn == 'h2')
    assert stream['xhttpSettings'] == dict(host=PROFILE['server_name'], path=PROFILE['path'], mode=mode)
    assert stream['sockopt']['mark'] == 64630


@pytest.mark.parametrize('kind', ['vless-xhttp-h2-v1', 'vless-xhttp-h3-v1'])
@pytest.mark.parametrize('field,value', [('mode','auto'), ('mode','stream-up'), ('path','/short/'),
    ('server','127.0.0.1'), ('allowInsecure',True), ('alpn',['h3']), ('quicParams',{}), ('public_key','a'*43)])
def test_http2_and_http3_reject_unbounded_options(kind, field, value):
    with pytest.raises(ValueError): parse_tcp(json.dumps({**PROFILE, 'type': kind, field: value}))


@pytest.mark.parametrize('kind', ['vless-xhttp-h1-v1', 'vless-xhttp-h3-v2', ['vless-xhttp-h3-v1'], None])
def test_unknown_http_tunnel_type_rejected(kind):
    with pytest.raises(ValueError): parse_tcp(json.dumps({**PROFILE, 'type': kind}))


def test_direct_edge_serves_http2_on_tcp_and_http3_on_udp():
    from scripts.xhttp_gateway_config import direct_config
    h2 = {**PROFILE, 'type': 'vless-xhttp-h2-v1', 'mode': 'stream-one'}
    h3 = {**PROFILE, 'type': 'vless-xhttp-h3-v1', 'mode': 'stream-one'}
    edge = direct_config([h2, h3])
    assert [i['streamSettings']['tlsSettings']['alpn'] for i in edge['inbounds']] == [['h2'], ['h3']]
    for inbound in edge['inbounds']:
        tls = inbound['streamSettings']['tlsSettings']
        assert inbound['port'] == 443 and inbound['settings']['clients'] == [{'id': PROFILE['id']}]
        assert tls['minVersion'] == '1.3' and tls['certificates'][0]['keyFile'].startswith('/etc/family-connect/')
        assert inbound['streamSettings']['xhttpSettings']['mode'] == 'stream-one'
    assert edge['routing']['rules'][0]['outboundTag'] == 'blocked'
    assert '10.0.0.0/8' in edge['routing']['rules'][0]['ip']
    # The nginx-fronted original type, duplicates and foreign listen values are refused.
    for bad in ([PROFILE], [h2, h2], [], [h2, h3, h3]):
        with pytest.raises(ValueError): direct_config(bad)
    with pytest.raises(ValueError): direct_config([h3], listen='edge.example.com')
    with pytest.raises(ValueError): origin_config(h2)


def test_windows_activation_expresses_http2_and_http3_as_version3():
    import base64
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from scripts import activate_windows_tcp as activation
    device = 'FC1-'+bytes(range(1,33)).hex().upper()
    key = Ed25519PrivateKey.generate()
    for kind, http in (('vless-xhttp-h2-v1', 'h2'), ('vless-xhttp-h3-v1', 'h3')):
        for mode in ('stream-one', 'packet-up'):
            envelope = activation.issue(device, json.dumps({**PROFILE, 'type': kind, 'mode': mode}), 1, key, 1000)
            raw = base64.b64decode(envelope['payload'])
            key.public_key().verify(base64.b64decode(envelope['signature']), activation.DOMAIN+raw)
            grant = json.loads(raw)
            assert grant['version'] == 3 and grant['http'] == http and grant['xhttpMode'] == mode
            assert grant['xhttpPath'] == PROFILE['path'] and grant['publicKey'] == grant['shortId'] == ''
            # Only the seven profile fields are expressed; TLS and QUIC options are never signed in.
            assert set(grant) == {'version', 'devicePublicKey', 'sequence', 'expiresAt', 'server', 'port', 'id',
                                  'publicKey', 'serverName', 'shortId', 'xhttpPath', 'xhttpMode', 'http'}
        for bad in ({'mode': 'auto'}, {'mode': 'stream-up'}, {'alpn': ['h3']}, {'allowInsecure': True}):
            with pytest.raises(ValueError):
                activation.issue(device, json.dumps({**PROFILE, 'type': kind, **bad}), 1, key, 1000)
    # The original HTTP/2 packet-up profile keeps activation version 2 without the new fields.
    legacy = json.loads(base64.b64decode(activation.issue(device, json.dumps(PROFILE), 1, key, 1000)['payload']))
    assert legacy['version'] == 2 and 'http' not in legacy and 'xhttpMode' not in legacy
    for kind in ('vless-xhttp-h1-v1', 'vless-xhttp-h3-v2'):
        with pytest.raises(ValueError):
            activation.issue(device, json.dumps({**PROFILE, 'type': kind}), 1, key, 1000)
