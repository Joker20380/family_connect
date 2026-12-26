from pathlib import Path
import importlib.util
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
MAIN = ROOT / 'clients/android/app/src/main/java/com/familyconnect/app'


def source(name):
    return (MAIN / (name + '.java')).read_text()


def test_selected_mesh_readiness_refresh_keeps_primary_chat_and_scopes_secondary():
    activity = source('FriendsActivity')
    refresh = activity.split('private final Runnable restrictedRefresh=', 1)[1].split(';\n', 1)[0]
    assert 'prewarmReadiness()' in refresh
    assert 'getBoolean("activated",false)' in refresh
    assert 'handler.postDelayed(this,60000)' in refresh
    prewarm = activity.split('private void prewarmReadiness(){', 1)[1].split('\n    }', 1)[0]
    assert 'GatewayPicker.readinessTargets(country,transport)' in prewarm
    assert 'FriendsRestricted.prewarm(this,gateway)' in prewarm
    assert 'putBoolean("activated",true).putString("device",registered).apply();prewarmReadiness();' in activity
    assert 'handler.removeCallbacks(restrictedRefresh)' in activity


def test_vpn_notification_refresh_does_not_repeat_alert_or_hide_controls():
    service = source('ConnectionService')
    notification = service.split('private Notification notification(){', 1)[1].split('private void notifyState()', 1)[0]
    assert '.setOnlyAlertOnce(true)' in notification
    assert '.setOngoing(true)' in notification
    assert 'NotificationManager.IMPORTANCE_LOW' in notification
    assert 'R.string.health_unavailable' in notification
    assert 'R.string.on' in notification and 'R.string.connecting' in notification
    assert '.setContentIntent(open)' in notification
    assert '.setAction("disconnect")' in notification
    assert 'getString(R.string.disconnect),stop' in notification
    assert 'startForeground(1,notification())' in service
    assert 'notify(1,notification())' in service


def test_settings_request_does_not_need_the_lock_of_the_attempt_that_waits_for_it():
    # ConnectionService holds ControlJournal.OWNER for the whole attempt, also while it waits for the settings.
    assert 'ControlOperations.APP.session(operationOwner,action)' in source('ConnectionService')
    for name in ('FriendsConfigurationVault', 'FriendsAccessAndroid'):
        assert 'synchronized(ControlJournal.OWNER)' not in source(name).replace(' ', ''), name


def test_settings_are_renewed_only_inside_a_working_vpn_and_not_after_it():
    service = source('ConnectionService')
    renewal = service.split('private void renewConfiguration(){', 1)[1].split('\n    }\n', 1)[0]
    assert '.throughTunnel(source)' in renewal
    assert renewal.index('first.refreshingConfiguration()') < renewal.index('configurationAccess=request')
    assert renewal.index('renewal.start(') < renewal.index('!applications.routesOwnUid()') < renewal.index('request.renewConfiguration(country)')
    assert service.count('renewConfiguration();') == 2
    automatic = service.split('private void automaticHealth(', 1)[1].split('\n    }\n', 1)[0]
    assert 'if(connection.answering()){measureData();renewConfiguration();renewMeshSettings();}' in automatic
    manual = service.split('private void probe(', 1)[1].split('\n    }\n', 1)[0]
    assert 'if(good){measureData();renewConfiguration();renewMeshSettings();}' in manual
    assert 'if(event.state!=ConnectivityOrchestrator.State.CONNECTED){cancelDataProbe();cancelRenewal();}' in service
    tunnel = source('FriendsAccessAndroid').split('private HttpsURLConnection tunnelHttps(', 1)[1].split('\n    }\n', 1)[0]
    assert 'new VpnHealth(context).find(tunnelSource)' in tunnel
    assert 'ChatNetworkAndroid' not in tunnel and '.openConnection()' not in tunnel


def test_a_working_vpn_keeps_the_mesh_settings_of_both_servers_for_a_closed_network():
    service = source('ConnectionService')
    assert 'new ConfigurationRenewal(SystemClock::elapsedRealtime,MeshSettings.KEEP_MS)' in service
    kept = service.split('private void renewMeshSettings(){', 1)[1].split('\n    }\n', 1)[0]
    assert kept.index('!meshRenewal.due()||stopping||closing') < kept.index('GatewayPicker.meshSupported(') < kept.index('meshRenewal.start(')
    assert 'FriendsRestricted.keep(this)' in kept
    assert service.count('renewMeshSettings();') == 2
    keep = source('FriendsRestricted').split('static void keep(', 1)[1].split('\n    }\n', 1)[0]
    # Not more often than the screen asks for them, and an attempt that brought nothing is repeated later.
    assert 'for(String gateway:MeshServers.of(null))' in keep and 'start(source,false,gateway)' in keep
    assert 'if(missing)throw' in keep


def test_a_mesh_start_with_kept_settings_still_asks_and_obeys_the_settings_server():
    settings = source('FriendsRestricted').split('static MeshSettings ready(', 1)[1].split('private static void cached(', 1)[0]
    # Access refused earlier ends the start before anything else, and nothing but fresh settings goes without a request.
    assert settings.index('check(deadline,cancelled,current);') < settings.index('MeshSettings.arrived(') < settings.index('start(context,true,gateway)')
    assert settings.index('start(context,true,gateway)') < settings.index('MeshSettings.kept(')
    kept = source('FriendsRestricted').split('private static byte[] kept(', 1)[1].split('\n    }\n', 1)[0]
    assert '.usable(System.currentTimeMillis()/1000)' in kept
    engine = source('RestrictedTunnelEngine')
    assert '&& !authorizationDenied() && !silent() && !moved()' in engine
    assert engine.index('awaitSettings(deadline);') < engine.index('settings.failed(')
    # The running session gets the late answer, so that a refusal or a renewal reaches it as well.
    assert 'refresh.poll(owner,SystemClock.elapsedRealtime(),this::renewal,' in engine


def test_only_existing_service_owns_automatic_tuns():
    owner = source('AutomaticVpnOwner')
    assert 'TcpVpnService.ready.get' in owner
    assert '.addRoute("0.0.0.0",0).addRoute("::",0)' in owner
    assert '.allowBypass(' not in owner and '.addDisallowedApplication(' not in owner
    replace = owner.split('ParcelFileDescriptor replace', 1)[1]
    assert replace.index('applications.establish(builder)') < replace.index('previous.close()')
    policy = source('AppVpnAndroid')
    assert 'builder.addAllowedApplication(name)' in policy
    assert 'else builder.addDisallowedApplication(name)' in policy
    assert '.allowBypass(' not in policy
    engine = source('AutomaticNormalEngine')
    assert 'new GoBackend(' not in engine and 'GoBackend.awgTurnOn' in engine
    # The native start protects its sockets before the first packet (pilot/android-awg/protect-bind.go).
    assert 'ParcelFileDescriptor.dup' in engine and '.detachFd(),settings,' in engine
    assert 'TextUtils.join(",",config.getInterface().getAddresses()),owner.service());' in engine
    assert 'NativeTcp.start(owner.replace(builder).getFd(),profile,owner.service())' in engine
    assert 'stopSelf' not in engine
    assert 'if(awg<0)throw new ConnectivityOrchestrator.Rejected(ConnectivityOrchestrator.Failure.INTERNAL)' in engine
    assert 'tcp==-2?ConnectivityOrchestrator.Failure.CONFIGURATION:ConnectivityOrchestrator.Failure.INTERNAL' in engine


def test_questions_asked_before_the_tunnel_stay_in_memory_until_a_checked_tunnel_answers():
    owner = source('AutomaticVpnOwner')
    # Nobody may read an interface that is already closed.
    replace = owner.split('ParcelFileDescriptor replace', 1)[1].split('void block()', 1)[0]
    assert replace.index('applications.establish(builder)') < replace.index('waiting.finish()') < replace.index('previous.close()')
    close = owner.split('void close()', 1)[1]
    assert close.index('waiting.finish()') < close.index('tun.close()')
    # Before Android 12 the question about IPv4 follows the answer about IPv6, which may be too late for both networks.
    assert 'new WaitingDns(android.os.SystemClock::elapsedRealtime,Build.VERSION.SDK_INT<Build.VERSION_CODES.S)' in owner
    assert 'waiting.listen(replace(builder()).getFileDescriptor())' in owner.split('void block()', 1)[1].split('}', 1)[0]
    host = source('AutomaticConnection')
    opened = host.split('public void open(', 1)[1].split('void interrupt(', 1)[0]
    assert opened.index('NormalReadiness.await') < opened.rindex('orchestrator.check(deadline)') < opened.index('owner.answerWaiting(candidate::probeDns)')
    waiting = source('WaitingDns')
    for forbidden in ('Log.', 'Diagnostics', 'File(', 'OutputStream', 'Socket', 'Connection'):
        assert forbidden not in waiting


def test_a_replaced_interface_keeps_its_name_until_the_next_replacement():
    owner = source('AutomaticVpnOwner')
    # Android looks the interfaces up by name after establish() has returned; a name that is free at once is given again.
    replace = owner.split('ParcelFileDescriptor replace', 1)[1].split('void block()', 1)[0]
    assert replace.index('applications.establish(builder)') < replace.index('previous=replaced;') < replace.index('replaced=tun;tun=next;') < replace.index('previous.close()')
    assert 'tun.close()' not in replace and 'replaced.close()' not in replace
    close = owner.split('void close()', 1)[1]
    assert 'if(replaced!=null) { replaced.close();replaced=null; }' in close


def test_only_a_start_that_goes_on_at_once_leaves_names_to_the_ordinary_network():
    owner = source('AutomaticVpnOwner')
    first = owner.split('void open(', 1)[1].split('TcpVpnService service()', 1)[0]
    # Android 9 keeps the ordinary DNS for the whole session when the first interface names none.
    assert first.rstrip().endswith('if(Build.VERSION.SDK_INT==Build.VERSION_CODES.P)block();\n        else { replace(closed());stage=Stage.OPENING; }\n    }')
    closed = owner.split('VpnService.Builder closed()', 1)[1].split('VpnService.Builder builder()', 1)[0]
    assert '.addRoute("0.0.0.0",0).addRoute("::",0)' in closed and 'addDnsServer' not in closed
    assert 'VpnService.Builder builder() { return closed().addDnsServer("10.79.0.1"); }' in owner
    assert owner.count('closed()') == 3
    assert 'void hold() throws Exception { if(stage==Stage.OPENING)block(); }' in owner
    host = source('AutomaticConnection')
    configure = host.split('public List<String> configure(', 1)[1].split('public void open(', 1)[0]
    # Waiting for the settings server, MESH and every failure close the names as well.
    assert 'owner::hold' in configure
    assert configure.index('starting=false') < configure.index('owner.open(') < configure.index('return List.of()') < configure.index('starting=!configured.isEmpty()')
    close = host.split('public void closeCandidate()', 1)[1].split('public void release()', 1)[0]
    assert close.rstrip().endswith('else owner.hold();\n    }')
    access = source('FriendsAccessAndroid').split('String country,Runnable denied,Pause waiting)', 1)[1].split('boolean renewConfiguration', 1)[0]
    assert access.index('if(cached==null||!fresh)waiting.begin();') < access.index('refresh.select(cached,fresh,budget)')


def test_mesh_goes_on_through_the_other_server_and_says_so():
    host = source('AutomaticConnection')
    servers = host.split('private MeshServers meshServers()', 1)[1].split('static void serverChosen(', 1)[0]
    # A diagnostic build has the settings of one server only.
    assert 'boolean both=context.getPackageName().equals("com.familyconnect.app.friends");' in servers
    assert 'both?MeshServers.of(chosen):List.of(chosen)' in servers
    # The first session is closed with the interface held, and the second one reads the phone's network anew.
    assert 'closeCandidate();' in servers.split('public void close(boolean fault)', 1)[1].split('public void uses(', 1)[0]
    second = servers.split('public void open(String server', 1)[1].split('public void close(boolean fault)', 1)[0]
    assert second.index('owner.refreshUnderlay()') < second.index('new RestrictedTunnelEngine(') < second.index('.answeredWithin(patience)')
    # The server in use is never changed silently: screen, journal and reports name it.
    uses = host.split('private void uses(String server)', 1)[1].split('/** Connection worker', 1)[0]
    assert 'ConnectionService.substituteGateway=' in uses and 'Diagnostics.attemptGateway(' in uses
    service = source('ConnectionService')
    assert 'TechnicalMetadataSnapshot.gateway(substituteGateway==null?country:substituteGateway)' in service
    assert service.count('substituteGateway=null') == 2
    screen = source('FriendsActivity')
    assert 'getString(R.string.gateway_mesh_substitute,targetLabel(activeCountry),targetLabel(substitute))' in screen
    assert 'AutomaticConnection.serverChosen(FriendsActivity.this)' in screen
    # The load figures place only a new connection, and never one whose server was chosen by hand. The other modes ignore them.
    busier = servers.split('public boolean busier(', 1)[1].split('\n            }\n', 1)[0]
    assert busier.index('getBoolean("server_by_hand",false))return false;') < busier.index('ServerLoad.busier(')
    assert 'putBoolean("server_by_hand",true)' in host.split('static void serverChosen(', 1)[1].split('\n    }\n', 1)[0]
    assert host.count('ServerLoad') == 1 and 'ServerLoad' not in source('AutomaticNormalEngine')
    order = source('MeshServers').split('void open(long deadline)', 1)[1].split('String second=', 1)[0]
    assert order.index('if(working!=null)') < order.index('else if(host.busier(chosen,other(chosen)))') < order.index('host.avoided()')


def test_mesh_uses_one_pre_tun_underlay_for_dns_and_all_native_sockets():
    owner = source('AutomaticVpnOwner')
    opened = owner.split('void open(', 1)[1].split('TcpVpnService service()', 1)[0]
    assert opened.index('TRANSPORT_VPN') < opened.index('UnderlayAndroid.select(manager)') < opened.index('context.startService(')
    assert 'new UnderlayAndroid(context.getSystemService(ConnectivityManager.class),underlay,service)' in owner
    assert 'getAllNetworks' not in owner
    assert 'underlay=null;' in owner.split('void close()', 1)[1]
    engine = source('RestrictedTunnelEngine')
    assert 'automaticOwner.meshUnderlay():new UnderlayAndroid(manager,selected,service)' in engine
    assert 'resolver=underlay.resolver()' in engine
    assert 'NativeRestricted.beginReady(response,material,ControlTrust.anchor(context),resolver,deadline-SystemClock.elapsedRealtime(),underlay,' in engine
    assert 'NativeRestricted.begin(directory.getAbsolutePath(),automaticOwner==null?control:"auto",resolver,deadline-SystemClock.elapsedRealtime(),underlay)' in engine
    native = source('NativeRestricted')
    assert native.count('long budgetMillis, Object protector') == 2
    bridge = (ROOT / 'pilot/android-restricted/native/bridge.c').read_text()
    assert 'GetMethodID(env,cls,"protect","(I)Z")' in bridge
    underlay = source('UnderlayAndroid')
    assert 'public final class UnderlayAndroid' in underlay
    assert 'public boolean protect(int descriptor)' in underlay
    assert underlay.index('service.protect(descriptor)') < underlay.index('network.bindSocket(')


def test_mesh_keeps_where_its_servers_wait_and_tells_nobody():
    start = source('RestrictedTunnelEngine').split('private void start(', 1)[1].split('private void awaitSettings(', 1)[0]
    assert 'SpeedProfile.read(context),meetings.known())' in start
    # What the server has said is kept once the tunnel stands and does not hold it up.
    assert start.index('state.accept(true);') < start.index('meetings.told(NativeRestricted.meetings(handle));')
    assert 'new RestrictedVault(context,"mesh-meetings",gateway)' in source('MeshMeetings')
    java = ROOT / 'clients/android/app/src/main/java/com/familyconnect/app'
    assert [path.name for path in java.glob('*.java') if 'NativeRestricted.meetings(' in path.read_text()] == ['RestrictedTunnelEngine.java']
    native = (ROOT / 'pilot/android-restricted/native/main.go').read_text()
    assert native.count('session.Meetings()') == 1
    assert 'session.Meetings()' in native.split('func fcRestrictedMeetings(', 1)[1].split('\n}', 1)[0]
    assert 'jint speed,jbyteArray meetings)' in (ROOT / 'pilot/android-restricted/native/bridge.c').read_text()


def test_readiness_routes_share_underlay_order_without_replaying_failed_requests():
    chat = source('ChatNetworkAndroid')
    rns = source('ControlRnsAndroid')
    assert 'getAllNetworks()' not in chat and 'getAllNetworks()' not in rns
    assert chat.count('UnderlayAndroid.ordered(manager)') == 4
    assert 'UnderlayAndroid.ordered(manager)' in rns
    https = chat.split('openHttps(String url,ReadinessFetchTrace trace)', 1)[1].split('public synchronized boolean bindSocket', 1)[0]
    assert 'return (javax.net.ssl.HttpsURLConnection)network.openConnection' in https
    assert 'catch(' not in https and 'catch (' not in https


def test_failed_guard_precedes_engine_cleanup_and_does_not_skip_it():
    host = source('AutomaticConnection')
    close = host.split('public void closeCandidate()', 1)[1].split('public void release()', 1)[0]
    assert close.index('owner.block()') < close.index('candidate.down()') < close.index('throw blocked')
    assert 'candidate=null' in close
    core = source('ConnectivityOrchestrator')
    finish = core.split('private void finish', 1)[1].split('void disconnect()', 1)[0]
    assert 'host.release()' not in finish
    assert 'State.FAILED' in finish and 'host.closeCandidate()' in finish


def test_failed_route_selection_is_available_but_reconnect_waits_for_cleanup():
    activity = source('FriendsActivity')
    render = activity.split('private void render(){', 1)[1].split('private void ', 1)[0]
    assert 'countries.setEnabled(Ui60Presentation.canSelectRoute(value,busy))' in render
    assert 'transports.setEnabled(Ui60Presentation.canSelectRoute(value,busy))' in render
    assert 'Ui60Presentation.canReconnect(value,busy,reconnect)' in render
    assert 'reconnect=false;toggle()' in render
    for picker, choose in (('countries', 'chooseServer'), ('transports', 'chooseTransport')):
        listener = activity.split(picker + '.setOnItemSelectedListener(', 1)[1].split('});', 1)[0]
        assert 'if(parent.isShown())' + choose + '((String)parent.getItemAtPosition(position))' in listener
        choice = activity.split('private void ' + choose + '(String next){', 1)[1].split('\n    }', 1)[0]
        assert '!ConnectionService.status.equals("off")' in choice
        assert 'reconnect=true;disconnect()' in choice
    # The lists open as windows of the app, which stay open while the VPN works on: the same rule holds for a tap in them.
    assert 'private void pickServer(String next){if(Ui60Presentation.canSelectRoute(ConnectionService.status,busy))chooseServer(next);}' in activity
    assert 'private void pickMethod(String next){if(Ui60Presentation.canSelectRoute(ConnectionService.status,busy))chooseTransport(next);}' in activity
    methods = activity.split('private void openMethods(boolean connect){', 1)[1].split('\n    }', 1)[0]
    assert methods.index('if(!Ui60Presentation.canSelectRoute(ConnectionService.status,busy))return;') < methods.index('chooseTransport(method)')
    assert 'if(connect&&"off".equals(ConnectionService.status))prepareConnect()' in methods
    assert activity.count('chooseServer(') == 3 and activity.count('chooseTransport(') == 4
    toggle = activity.split('private void toggle(){', 1)[1].split('private void ', 1)[0]
    assert '!ConnectionService.status.equals("off")' in toggle
    assert 'reconnect=false;disconnect();return;' in toggle
    cleanup = source('ConnectionService').split('@Override public void onDestroy()', 1)[1]
    assert 'if(cleanup()){ControlOperations.APP.release(operationOwner);claimed=false;status="off";}' in cleanup


def test_failed_connection_controls_match_disconnect_action_without_pending_animation():
    activity = source('FriendsActivity')
    states = source('HomeState')
    # A failed connection that is still there is closed by a press, and only one that has left nothing behind is tried again.
    assert 'text(connect,getString(home==HomeState.FAILED?R.string.route_again:home==HomeState.OFFLINE?R.string.network_settings:home.open()?Ui60Presentation.action(value):R.string.friends_activate))' in activity
    assert 'case "failed":return STUCK;' in states
    for state in ('STUCK', 'UNFINISHED'):
        words = states.split('    ' + state + '(', 1)[1].split('),', 1)[0].split(',')
        assert words.count('R.string.wheel_disconnect') == 2
        assert not {'R.string.wheel_connect', 'R.string.wheel_again', 'R.string.wheel_cancel'} & set(words)
    dial = source('TerminalUi').split('static final class Dial', 1)[1]
    assert 'getString(Ui60Presentation.action(state))' in dial
    # The wheel is set going by a tap or by a choice, never by a new state such as a failure, and always comes to rest after three rounds.
    assert 'if(look.ends())clock.finish();else clock.start();run();return super.performClick();' in dial
    assert 'void wind(){clock.start();run();}' in dial and dial.count('clock.start()') == 2
    assert 'clock.' not in dial.split('void show(String state,HomeState next){', 1)[1].split('\n        }', 1)[0]
    for choose in ('chooseServer', 'chooseTransport'):
        assert activity.split('private void ' + choose + '(String next){', 1)[1].split('\n    }', 1)[0].count('dial.wind();') == 1
    assert activity.count('dial.wind();') == 2
    assert 'boolean busy(){return this==CONNECTING||this==RESTORING;}' in states
    assert 'if(!clock.moving()&&changed>=FADE)timer.cancel();' in dial
    motion = source('WheelMotion')
    assert 'boolean moving(){return time<stop*ROUND;}' in motion and 'static final int ROUNDS=3;' in motion
    assert 'void start(){stop=(int)Math.floor(time/ROUND+1e-4f)+ROUNDS;}' in motion and 'void finish(){if(moving())stop=' in motion
    for name in ('TerminalUi', 'WheelMotion', 'WheelArt', 'Wheel', 'HomeFull', 'HomeSimple', 'HomeHead', 'StateBlock', 'LoadTicks', 'LoadLine', 'ModeSwitch', 'RouteMapView', 'WorldMap',
                 'LiveNetworkPanel', 'RoutePage', 'Sheet',
                 'Knob', 'SettingsPage', 'SettingsUi', 'HelpPage', 'ExpertPage', 'SubscriptionUi', 'AppVpnActivity', 'ReferralActivity'):
        assert 'setRepeatCount' not in source(name) and 'INFINITE' not in source(name), name


def test_terminal_failure_keeps_controls_visible_and_history_accessible():
    terminal = source('ConnectionTerminal').split('static int homePane(', 1)[1].split('static int pane(', 1)[0]
    for state in ('off', 'on', 'failed', 'cleanup-required'):
        assert '"' + state + '".equals(vpnState)' in terminal
    assert 'vpn.finished' not in terminal
    assert 'status.setOnClickListener(view->vpnTerminal.showHistory())' in source('FriendsActivity')
    assert 'void showHistory()' in source('ConnectionTerminalView')


def test_automatic_tcp_assigns_dual_stack_sources_without_bypass():
    tcp = source('AutomaticNormalEngine').split('if(transport==Transport.TCP)', 1)[1].split('Config config=', 1)[0]
    assert '.addAddress(source,32)' in tcp
    assert '.addRoute("0.0.0.0",0).addRoute("::",0)' in tcp
    assert '.addAddress("fd79:fc::2",128)' in tcp
    assert '.setMtu(1280)' in tcp
    assert '.addDnsServer("1.1.1.1")' in tcp
    assert '.allowBypass(' not in tcp and '.addDisallowedApplication(' not in tcp


def test_runtime_wait_does_not_attribute_previous_off_failure_to_pending_start():
    helper = (ROOT / 'clients/android/app/src/androidTest/java/com/familyconnect/app/AwgRuntimeTest.java').read_text()
    wait = helper.split('void waitState(String state)', 1)[1].split('boolean vpn()', 1)[0]
    assert 'ConnectionService.failed&&!ConnectionService.status.equals("off")' in wait
    assert 'System.currentTimeMillis()+30000' in wait
    assert 'fail("State timeout: "+ConnectionService.status)' in wait


def test_windows_upgrade_requires_new_process_and_authenticated_readiness():
    script = (ROOT / 'clients/windows/test-install.ps1').read_text()
    assert "$snapshot.pid -ne $PreviousPid" in script
    assert "$process.StartTime.ToUniversalTime() -ge $Started" in script
    assert "-ArgumentList '/broker-test'" in script
    assert "$after.pid -eq $snapshot.pid" in script
    assert "$timer.Elapsed.TotalSeconds -lt 60" in script
    assert "throw 'Broker did not restart with a new ready process within 60 seconds'" in script
    assert "if([IO.File]::ReadAllText($sentinel) -ne 'preserve-existing-data')" in script


def test_diagnostic_io_cannot_skip_native_stop_and_provisioning_reads_are_bounded():
    cleanup = source('RestrictedTunnelEngine').split('public void down()', 1)[1]
    assert 'try { evidence(); }catch(Exception ignored){}' in cleanup
    assert cleanup.index('evidence()') < cleanup.index('NativeRestricted.stop(handle)')
    assert 'connection.setReadTimeout(remaining(15000));int count=input.read(buffer)' in source('FriendsAccessAndroid')


def test_no_live_descriptor_in_preference_or_events():
    host = source('AutomaticConnection')
    remember = host.split('public void remember', 1)[1].split('public void event', 1)[0]
    assert 'Transport.parse(id)' in remember
    assert 'putString("normal_hint",id)' in remember
    for forbidden in ('JoinURL', 'join_url', 'getMessage()', 'destination', 'room_url'):
        assert forbidden not in host
    assert 'MAX_EVENTS=128' in source('ConnectivityOrchestrator')


def test_automatic_cached_path_has_no_fake_control_failure_request():
    native = (ROOT / 'pilot/android-restricted/native/main.go').read_text()
    assert 'if control == "auto"' in native and 'wholedevice.OpenCached(' in native
    cached = (ROOT / 'carrier/wholedevice/session.go').read_text().split('func OpenCached(', 1)[1]
    ways = (ROOT / 'carrier/wholedevice/ways.go').read_text()
    assert 'BootstrapDirectory(' not in cached + ways
    assert cached.index('cache.Load(time.Now())') < cached.index('return openDirectory(') < cached.index('alone(ctx, usual')
    assert 'bootstrap.Reach(' in ways
    assert 'descriptor.Room()' in cached and 'roombroker.BindClient' in cached


def test_debug_fault_controls_are_not_release_entry_points():
    manifest = (ROOT / 'clients/android/app/src/main/AndroidManifest.xml').read_text()
    assert 'OrchestratorDiagnosticActivity' not in manifest
    host = source('AutomaticConnection')
    assert 'if(debug&&' in host and 'FLAG_DEBUGGABLE' in host
    assert 'START_NOT_STICKY' in source('ConnectionService')
    assert 'if(automatic)startAutomatic' in source('ConnectionService')


def test_restricted_loss_uses_typed_cause_before_cleanup_and_revalidates_access():
    host = source('AutomaticConnection')
    poll = host.split('void poll()', 1)[1].split('boolean connected()', 1)[0]
    assert 'restricted.connectionFailure()' in poll
    assert 'if(failure!=null){orchestrator.lost(failure);return;}' in poll
    assert 'orchestrator.lost(ConnectivityOrchestrator.Failure.INTERNAL)' not in poll
    engine = source('RestrictedTunnelEngine')
    failure = engine.split('ConnectivityOrchestrator.Failure connectionFailure()', 1)[1].split('static void failure(', 1)[0]
    # The record of the session is kept before its end is told, and only a refused access or a stop is final.
    assert failure.index('phase=NativeRestricted.state(handle);') < failure.index('evidence();') < failure.index(
        'return RestrictedRecovery.failure(phase,cancelled.getAsBoolean(),authorizationDenied());')
    startup = engine.split('public void up(', 1)[1].split('boolean healthy()', 1)[0]
    assert startup.index('checkAccess();') < startup.index('NativeRestricted.load()')
    assert startup.index('FriendsRestricted.ready(') < startup.index('NativeRestricted.beginReady(')
    bootstrap = source('RestrictedBootstrap')
    assert 'return cache.usable(now);' in bootstrap
    assert 'result.code()!=ReadinessImportResult.Code.READY' in bootstrap
    assert 'try{checkAccess();stage(ConnectionAttempts.Stage.ENGINE);startupStage="NATIVE_BEGIN_READY";handle=NativeRestricted.beginReady(' in startup
    assert 'while ((phase=NativeRestricted.state(handle))==0' in startup
    assert '!authorizationDenied()' in startup
    assert 'if(denied||phase==5)return Failure.AUTH' in source('RestrictedRecovery')


def load_runner():
    directory = ROOT / 'pilot/android-restricted'
    sys.path.insert(0, str(directory))
    try:
        spec = importlib.util.spec_from_file_location('orchestrator_normal', directory / 'orchestrator_normal.py')
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module
    finally:
        sys.path.pop(0)


def test_runner_rejects_missing_alternate_and_extra_diagnostic_fields():
    runner = load_runner()
    attempted = {'event': 'candidate_attempted', 'candidate': 'tcp', 'state': 'CONNECTING', 'elapsed_ms': 1}
    ready = {'event': 'time_to_connected', 'candidate': 'tcp', 'state': 'CONNECTED', 'elapsed_ms': 100}
    assert runner.validate_events([attempted, ready], ['tcp']) == [100]
    with pytest.raises(RuntimeError):
        runner.validate_events([attempted, ready], ['awg', 'tcp'])
    with pytest.raises(RuntimeError):
        runner.validate_events([attempted, ready | {'destination': 'forbidden'}], ['tcp'])


def test_controlled_browser_localization_does_not_accept_url_or_error():
    runner = load_runner()
    text = 'example.org Este dominio se utiliza para ejemplos de documentación'
    assert runner.browser_content(text, 'example.org')
    assert not runner.browser_content('example.org', 'example.org')
    assert not runner.browser_content(text + ' ERR_CONNECTION_RESET', 'example.org')
    assert not runner.browser_content(text, 'example.com')


def test_auto_asks_the_modes_after_the_one_it_opens_and_never_opens_two():
    host = source('AutomaticConnection')
    core = source('ConnectivityOrchestrator')
    # A stagger of 300 to 500 ms between the questions, and a second and a half of silence beside a service that answers.
    assert 'static final long STAGGER_MS=500;' in core and 'static final long SILENT_BESIDE_MS=1500;' in core
    # The questions open nothing: only the turn of a mode does, after the interface of the mode before it is closed.
    silent = core.split('long silent() throws Heard {', 1)[1].split('private void forget()', 1)[0]
    for opening in ('host.open(', 'host.closeCandidate(', 'host.remember(', 'host.onlyRestricted('):
        assert opening not in silent
    run = core.split('private void run(boolean restoring,String heard) {', 1)[1].split('private List<String> heardFirst', 1)[0]
    assert run.count('host.open(') == 1
    assert run.index('host.closeCandidate();check(deadline);') < run.index('host.open(candidate,candidateDeadline)')
    # Nobody is asked beside a leading MESH or on the way back from it, and the questions end with the turn.
    assert 'rivals=heard!=null||restrictedAhead?Collections.emptyList():new ArrayList<>(pass.subList(index+1,pass.size()));' in run
    assert 'try { host.open(candidate,candidateDeadline); }\n                finally { rivals=Collections.emptyList(); }' in run
    # A mode that gives way has not failed, and MESH that leads after so short a silence does not teach the memory.
    passed = run.split('if(failure==passing&&interrupted==null) {', 1)[1].split('last=interrupted!=null?interrupted:classify(failure);', 1)[0]
    assert 'emit("candidate_passed",candidate,null);' in passed
    for told in ('candidate_failed', 'silentIn', 'stalled', 'host.onlyRestricted('):
        assert told not in passed
    worked = core.split('private void worked(String candidate) {', 1)[1].split('static Failure classify', 1)[0]
    assert 'if(network==null||restrictedAhead||candidates.size()<2)return;' in worked
    assert 'if(interrupted==null&&!(unavailable instanceof ConnectivityOrchestrator.Heard)){' in host
    assert ('if("candidate_passed".equals(event.name))Diagnostics.attempt(context,diagnosticAttempt,ConnectionAttempts.Stage.HANDSHAKE,'
            'event.candidate,ConnectionAttempts.Result.SKIPPED,ConnectionAttempts.Code.SERVER_NO_REPLY,') in host
    # TCP whose server has taken the empty connection is not silent, so nobody is asked beside it.
    assert 'if(transport==Transport.TCP&&(knocked==null||knocked.took()>=0))return Long.MAX_VALUE;\n                    return orchestrator.silent();' in host
    # AWG cannot be asked without a tunnel of its own; TCP not where it has frozen or where a test denies it.
    askable = host.split('public boolean askable(String id) {', 1)[1].split('public long ask(String id) {', 1)[0]
    assert 'if(!Transport.TCP.id.equals(id))return false;' in askable
    assert 'meshNetworks().freezes(network(),System.currentTimeMillis())' in askable and 'getBoolean("deny_tcp",false)' in askable
    # MESH is asked where a MESH session begins: an empty connection outside the VPN that sends nothing. The service of
    # the meetings is asked only by a phone that knows one, and either answer counts.
    address = (ROOT / 'carrier/telemost/auth.go').read_text().split('DefaultAPIURL = "https://', 1)[1].split('/', 1)[0]
    meetings = (ROOT / 'carrier/mtslink/room.go').read_text().split('gatewayHost = "', 1)[1].split('"', 1)[0]
    assert 'static final String MESH_SERVICE="' + address + '",MEETING_SERVICE="' + meetings + '";' in host
    asked = host.split('private List<Knock> serviceKnocks() {', 1)[1].split('private Knock serviceKnock(String name) {', 1)[0]
    assert (asked.index('boolean meetings=MeshMeetings.of(context,meshServer()).known().length>0;')
            < asked.index('for(String name:meetings?List.of(MEETING_SERVICE,MESH_SERVICE):List.of(MESH_SERVICE))'))
    assert 'if(ConnectivityOrchestrator.RESTRICTED.equals(id))return Knock.took(serviceKnocks);' in host
    knock = host.split('private Knock serviceKnock(String name) {', 1)[1].split('private Knock knock() {', 1)[0]
    assert (knock.index('outside.getAllByName(name)') < knock.index('socket.bind(') < knock.index('service.protect(socket)')
            < knock.index('outside.bindSocket(socket)') < knock.index('socket.connect(new java.net.InetSocketAddress(address,443),timeoutMs)'))
    for sent in ('getOutputStream', 'getInputStream', 'SSL', 'openConnection', 'write(', 'JoinURL', 'conference'):
        assert sent not in knock
    assert 'public void askNoMore() { List<Knock> last=serviceKnocks;serviceKnocks=List.of();for(Knock each:last)each.close(); }' in host
    assert 'if(last!=null)last.close();askNoMore();beside.end();owner.close();' in host.split('public void release()', 1)[1].split('\n', 1)[0]
    # The wait for the first answer hears of another mode only while the mode itself has said nothing.
    wait = source('NormalReadiness').split('static void await(', 1)[1].split('private static long until', 1)[0]
    assert wait.index('if(!alone){') < wait.index('look=probe.silent();') < wait.index('boolean dns=probe.dns(')
    assert 'alive|=accepted;alone|=dns||accepted;' in wait
    assert 'long asked=probe.now(),patient=alive?deadline:until(started,probe.patience(),deadline);' in wait
