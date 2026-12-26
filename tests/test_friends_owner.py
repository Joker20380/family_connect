import base64,copy,hashlib,json,time
from pathlib import Path
import httpx
import pytest
from provisioning.friends_owner import FriendsOwner
from provisioning.friends import FriendsError
from control.friends.access import Access,Rejected


def test_persisted_owner_activation_configuration_and_restart(tmp_path,monkeypatch):
    fixture=json.loads((Path(__file__).parent/'fixtures/desktop-friends-catalog-v2.json').read_text())
    api=Access(tmp_path/'access.db');api.initialize();invitation=api.invite()
    anchor=tmp_path/'update.pub';anchor.write_text(fixture['anchor'])
    path=tmp_path/'private'/'identity';requests=[];denied=False
    def route(request):
        nonlocal denied
        requests.append(request.url.path);body=json.loads(request.content)
        assert (path/'friends.initialized').is_file() and (path/'wireguard.key').is_file()
        try:
            if request.url.path=='/friends/challenge':return httpx.Response(200,json=api.challenge(**body))
            if request.url.path=='/friends/activate':return httpx.Response(200,json={'device':api.complete(body,'activate')['device'],'status':'active'})
            if request.url.path=='/friends/configuration/nl':
                record=api.complete(body,'nl')
                if denied:return httpx.Response(403)
                reply=copy.deepcopy(fixture['vectors'][0]['reply']);reply['device']=record['device']
                return httpx.Response(200,json=reply)
            raise AssertionError('Unexpected request path')
        except Rejected:return httpx.Response(403)
    factory=lambda:httpx.Client(base_url='https://pilot.invalid',transport=httpx.MockTransport(route))
    owner=FriendsOwner(path,anchor,http_factory=factory);owner.activate(invitation)
    original=(path/'wireguard.key').read_bytes()
    assert owner.register()["status"]=="active"
    first=owner.configuration('nl');assert first.sequence==2
    resumed=FriendsOwner(path,anchor,http_factory=factory)
    assert resumed.configuration('nl').catalog_hash==first.catalog_hash
    assert (path/'wireguard.key').read_bytes()==original
    # Exercise the complete signed HTTP -> persisted cache -> desktop apply path.
    import sys
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'clients/desktop'))
    import backend
    monkeypatch.setattr(backend,'operation_directory',lambda:tmp_path/'operations')
    class Driver(backend.LinuxTCP):
        known=[];live=False;imports=0
        def profiles(self):return [(ident,ident) for ident in self.known]
        def active(self,ident):return self.live
        def import_profile(self,profile):
            # This is a device-specific TCP configuration, never test output.
            assert backend.parse_tcp(Path(profile).read_text())['type']=='vless-reality-v1'
            assert (path/'friends.configuration.json').is_file()
            self.imports+=1;self.known=['fctcp12345678'];return self.known[0]
        def connect(self,ident):self.live=True
        def disconnect(self,ident):self.live=False
        def healthy(self,ident):return self.live
    driver=Driver()
    applied=resumed.connect('nl',driver)
    assert applied==dict(profile='fctcp12345678',country='nl',transport='tcp',sequence=2)
    assert driver.live and driver.imports==1
    cache=(path/'friends.configuration.json').read_bytes();denied=True
    with pytest.raises(FriendsError,match='access_rejected'):resumed.configuration('nl')
    assert (path/'friends.configuration.json').read_bytes()==cache
    with pytest.raises(FriendsError,match='access_rejected'):resumed.connect('nl',driver)
    assert driver.live and driver.imports==1
    count=len(requests);(path/'friends.configuration.json').write_bytes(b'broken')
    with pytest.raises(ValueError):resumed.configuration('nl')
    assert len(requests)==count


def test_owner_asks_a_server_of_the_list_by_its_own_request_and_applies_it(tmp_path,monkeypatch):
    import base64,time
    from device_identity.friends import load_friends_identity
    vectors=json.loads((Path(__file__).parent/'vectors/server-list-v1.json').read_text())
    anchor=tmp_path/'update.pub';anchor.write_text(vectors['anchor'])
    path=tmp_path/'private'/'identity';path.parent.mkdir(mode=0o700);device=load_friends_identity(path,create=True)
    purposes=[];requests=[];denied=False
    def route(request):
        requests.append(request.url.path);body=json.loads(request.content)
        if request.url.path=='/friends/challenge':
            purposes.append(body['purpose'])
            return httpx.Response(200,json={'challenge':base64.b64encode(b'\x07'*32).decode(),'expires_at':int(time.time())+60,'audience':'family-connect/enrollment/v1'})
        if request.url.path=='/friends/server-configuration/de-frankfurt-1':
            assert set(body)>={'public_identity','wireguard_public_key'}
            if denied:return httpx.Response(403)
            reply=copy.deepcopy(vectors['configurations'][0]['reply']);reply['device']=device.reference
            return httpx.Response(200,json=reply)
        raise AssertionError('Unexpected request path '+request.url.path)
    factory=lambda:httpx.Client(base_url='https://pilot.invalid',transport=httpx.MockTransport(route))
    owner=FriendsOwner(path,anchor,http_factory=factory)
    first=owner.configuration('de-frankfurt-1')
    assert purposes==['server:de-frankfurt-1'] and first.sequence==7 and first.country=='de' and first.ident=='de-frankfurt-1'
    assert (path/'friends.server-configuration.json').is_file() and not (path/'friends.configuration.json').exists()
    assert 'de-frankfurt-1' in repr(first) and vectors['configurations'][0]['reply']['tcp_id'] not in repr(first)
    # The same owner, started again: the floor of the catalogue is the one it saved.
    resumed=FriendsOwner(path,anchor,http_factory=factory)
    assert resumed.configuration('de-frankfurt-1').catalog_hash==first.catalog_hash
    import sys
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'clients/desktop'))
    import backend
    monkeypatch.setattr(backend,'operation_directory',lambda:tmp_path/'operations')
    class Driver(backend.LinuxTCP):
        known=[];live=False;imports=0
        def profiles(self):return [(ident,ident) for ident in self.known]
        def active(self,ident):return self.live
        def import_profile(self,profile):
            parsed=backend.parse_tcp(Path(profile).read_text())
            assert parsed['type']=='vless-reality-v1' and parsed['server']=='192.0.2.40'
            self.imports+=1;self.known=['fctcp12345678'];return self.known[0]
        def connect(self,ident):self.live=True
        def disconnect(self,ident):self.live=False
        def healthy(self,ident):return self.live
    driver=Driver()
    applied=resumed.connect('de-frankfurt-1',driver)
    assert applied==dict(profile='fctcp12345678',country='de',transport='tcp',sequence=7) and driver.live and driver.imports==1
    cache=(path/'friends.server-configuration.json').read_bytes();denied=True
    with pytest.raises(FriendsError,match='access_rejected'):resumed.configuration('de-frankfurt-1')
    assert (path/'friends.server-configuration.json').read_bytes()==cache
    # Wrong names never reach the network; the built-in servers keep their own request.
    count=len(requests)
    for wrong in ('DE-frankfurt-1','de-frankfurt-0','de-frankfurt-1/../nl'):
        with pytest.raises((ValueError,FriendsError)):resumed.configuration(wrong)
    assert len(requests)==count
    with pytest.raises(FriendsError,match='service_unavailable'):resumed.configuration('nl-amsterdam-1')
    assert purposes[-1]=='gateway:nl-amsterdam-1' and requests[-1]=='/friends/gateway-configuration/nl-amsterdam-1'
