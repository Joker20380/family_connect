package com.familyconnect.app;

import android.Manifest;
import android.app.Activity;
import android.content.Context;
import android.content.Intent;
import android.graphics.Color;
import android.net.VpnService;
import android.os.*;
import android.view.View;
import android.view.ViewGroup;
import android.widget.*;
import java.io.*;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.*;
import javax.net.ssl.HttpsURLConnection;

/** Separate open-test launcher: one-use invitation, no accounts or billing; separate from managed journal. */
public final class FriendsActivity extends LocalizedActivity {
    private static final String[] TRANSPORTS={"auto","awg","tcp","telemost"};
    private static final int[] METHOD_NOTES={R.string.method_auto_note,R.string.method_awg_note,R.string.method_tcp_note,R.string.method_mesh_note};
    private final Handler handler=new Handler(Looper.getMainLooper());
    private final ExecutorService worker=Executors.newSingleThreadExecutor();
    private TextView status,detail,loadLabel,loadValue;private LoadTicks loadBar;private Button activate,speedButton,connect;private Spinner countries,transports;
    private boolean busy,reconnect,initializing=true;
    /** The person has access: the saved answer of the service. */
    private boolean access;
    private ConnectionTerminalView vpnTerminal;
    private TerminalUi.Dial dial;
    private final ExecutorService loadWorker=Executors.newSingleThreadExecutor();
    private final java.util.HashMap<String,ServerLoad> serverLoads=new java.util.HashMap<>();
    private ServerAdapter serverAdapter;private MethodAdapter methodAdapter;
    private boolean loadPending,loadResumed;private long loadNext;
    private final Runnable loadRefresh=new Runnable(){public void run(){refreshLoad();if(loadResumed)handler.postDelayed(this,3000);}};
    private final Runnable restrictedRefresh=new Runnable(){public void run(){if(!loadResumed)return;if(getPreferences(MODE_PRIVATE).getBoolean("activated",false))prewarmReadiness();handler.postDelayed(this,60000);}};
    private AppUpdateUi appUpdate;
    private boolean motion;
    private String country,activeCountry,lastManualGateway,notedSubstitute;
    private String[] gatewayTargets;
    private int targetIndex(){int index=java.util.Arrays.asList(gatewayTargets).indexOf(country);return index<0?0:index;}
    private int methodIndex(){int index=java.util.Arrays.asList(TRANSPORTS).indexOf(transport);return index<0?3:index;}
    private void saveRoute(){getPreferences(MODE_PRIVATE).edit().putString("country",country.equals("ru")?"ru":"nl").putString("gateway_id",lastManualGateway).putString("transport",transport).apply();}
    private void prewarmReadiness(){
        for(String gateway:GatewayPicker.readinessTargets(country,transport))FriendsRestricted.prewarm(this,gateway);
    }
    private void configureGatewayPicker(){
        country=GatewayPicker.target(country,lastManualGateway,transport);
        gatewayTargets=GatewayPicker.targets(transport);serverAdapter.notifyDataSetChanged();countries.setSelection(targetIndex());
    }
    private String targetLabel(String target){return getString(GatewayPicker.label(target));}
    private String methodLabel(String method){return method.equals("auto")?getString(R.string.method_auto):TransportPresentation.label(method);}
    /** One of the two views of the main screen; the other one is null. */
    private HomeFull full;private HomeSimple easy;private boolean simple;
    private LiveNetworkPanel telemetry;private final NetworkReadings readings=new NetworkReadings();
    private RouteMapView dashboardMap;private RoutePage route;
    private RouteLocation place;private int placeState;
    private android.location.Location mapOrigin;
    private View dashboardRoot;
    private int currentTab;
    private String transport,seen="",shownStatus;
    private Sheet sheet;private LinearLayout sheetServers;
    private long telemetryAttempt=-1,telemetrySession=-1;
    private final Runnable refresh=new Runnable(){public void run(){render();handler.postDelayed(this,500);}};
    @Override public void onCreate(Bundle state){
        super.onCreate(state);getWindow().addFlags(android.view.WindowManager.LayoutParams.FLAG_SECURE);transport=getPreferences(MODE_PRIVATE).getString("transport","auto");country=getPreferences(MODE_PRIVATE).getString("country","nl");
        TechnicalMetadataUpload.start(this);
        String selectedGateway=getPreferences(MODE_PRIVATE).getString("gateway_id","");lastManualGateway=ControlFriendsCatalog.explicit(selectedGateway)?selectedGateway:"nl-amsterdam-1";
        country=GatewayPicker.target(country,lastManualGateway,transport);gatewayTargets=GatewayPicker.targets(transport);
        motion=getPreferences(MODE_PRIVATE).getBoolean("motion",true);activeCountry=getPreferences(MODE_PRIVATE).getString("session_country",country);
        simple=getPreferences(MODE_PRIVATE).getBoolean("simple_view",false);access=getPreferences(MODE_PRIVATE).getBoolean("activated",false);
        countries=new Picker(this,this::openServers);countries.setContentDescription(getString(R.string.pick_server));
        serverAdapter=new ServerAdapter();countries.setAdapter(serverAdapter);countries.setSelection(targetIndex());
        transports=new Picker(this,()->openMethods(false));transports.setContentDescription(getString(R.string.pick_method));
        methodAdapter=new MethodAdapter();transports.setAdapter(methodAdapter);transports.setSelection(methodIndex());
        countries.setOnItemSelectedListener(new AdapterView.OnItemSelectedListener(){
            public void onNothingSelected(AdapterView<?> parent){}
            public void onItemSelected(AdapterView<?> parent,View view,int position,long id){if(parent.isShown())chooseServer((String)parent.getItemAtPosition(position));}
        });
        transports.setOnItemSelectedListener(new AdapterView.OnItemSelectedListener(){
            public void onNothingSelected(AdapterView<?> parent){}
            public void onItemSelected(AdapterView<?> parent,View view,int position,long id){if(parent.isShown())chooseTransport((String)parent.getItemAtPosition(position));}
        });
        activate=new Button(this);TerminalUi.actionStyle(activate);activate.setOnClickListener(v->{if(access)startActivity(new Intent(this,ReferralActivity.class));else activate();});
        connect=new Button(this);connect.setOnClickListener(v->{if(HomeState.of(ConnectionService.status,ConnectionService.healthStatus,ConnectionService.failed,online(),access,busy)==HomeState.OFFLINE)openNetworkSettings();else press();});
        vpnTerminal=new ConnectionTerminalView(this,ConnectionTerminal.VPN,false,this::disconnect,true);vpnTerminal.retry(this::chooseMode);
        place=new RouteLocation(this,found->{mapOrigin=found;if(dashboardMap!=null)dashboardMap.locate(found);if(route!=null)route.map.locate(found);},text->{placeState=text;if(route!=null)route.place(text);});
        placeState=place.permitted()?R.string.route_location_wait:R.string.route_location_permission;
        appUpdate=new AppUpdateUi(this);buildDashboard();initializing=false;handleTabIntent();
        handleInvitation();
    }
    /** Holds a choice. A tap opens a window of the app instead of the list of Android. */
    private static final class Picker extends Spinner {
        private final Runnable open;
        Picker(Context context,Runnable open){super(context,MODE_DIALOG);this.open=open;setBackground(TerminalUi.ripple(null));setPadding(0,0,0,0);}
        @Override public boolean performClick(){playSoundEffect(android.view.SoundEffectConstants.CLICK);sendAccessibilityEvent(android.view.accessibility.AccessibilityEvent.TYPE_VIEW_CLICKED);open.run();return true;}
    }
    private void chooseServer(String next){
        if(next.equals(country))return;
        country=next;if(ControlFriendsCatalog.explicit(country))lastManualGateway=country;saveRoute();AutomaticConnection.serverChosen(FriendsActivity.this);detail.setText("");
        if(countries.getSelectedItemPosition()!=targetIndex())countries.setSelection(targetIndex());
        if(!initializing&&!ConnectionService.status.equals("off")){reconnect=true;disconnect();}else dial.wind();
        showServers();render();
    }
    private void chooseTransport(String next){
        if(next.equals(transport))return;
        transport=next;configureGatewayPicker();saveRoute();detail.setText("");
        if(transports.getSelectedItemPosition()!=methodIndex())transports.setSelection(methodIndex());
        if(!initializing&&!ConnectionService.status.equals("off")){reconnect=true;disconnect();}else dial.wind();
        showServers();render();
    }
    /** A window stays open while the VPN works on: a choice that has become impossible is not taken. */
    private void pickServer(String next){if(Ui60Presentation.canSelectRoute(ConnectionService.status,busy))chooseServer(next);}
    private Sheet openSheet(Sheet next){
        if(next==null||isFinishing()||isDestroyed())return null;
        if(sheet!=null)sheet.dismiss();
        sheet=next;sheetServers=null;return next;
    }
    private void openServers(){
        refreshServerLoads();Sheet window=openSheet(new Sheet(this,getString(R.string.pick_server),getString(R.string.pick_server_lead)));if(window==null)return;
        sheetServers=window.rows();showServers();window.show();
    }
    /** connect: the window was opened after a failure, so the choice also connects. */
    private void openMethods(boolean connect){
        Sheet window=openSheet(new Sheet(this,getString(R.string.method_title),getString(R.string.method_lead)));if(window==null)return;
        LinearLayout rows=window.rows();
        for(int index=0;index<TRANSPORTS.length;index++){
            String method=TRANSPORTS[index];boolean chosen=method.equals(transport);LinearLayout row=Rows.row(this,60);Rows.lamp(row,chosen,20,13);
            LinearLayout words=Rows.words(row);Rows.name(words,methodLabel(method),chosen?TerminalUi.AMBER:TerminalUi.TEXT);Rows.note(words,getString(METHOD_NOTES[index]),TerminalUi.MUTED);
            if(index==0){TextView advice=TerminalUi.text(this,12,TerminalUi.MINT);advice.setText(R.string.method_advice);LinearLayout.LayoutParams place=new LinearLayout.LayoutParams(-2,-2);place.leftMargin=TerminalUi.dp(this,10);row.addView(advice,place);}
            Rows.choice(row,chosen,()->{window.dismiss();if(!Ui60Presentation.canSelectRoute(ConnectionService.status,busy))return;chooseTransport(method);if(connect&&"off".equals(ConnectionService.status))prepareConnect();render();});rows.addView(row);
        }
        window.show();
    }
    private void openFailure(){Sheet window=openSheet(AttemptView.failure(this,this::chooseMode,vpnTerminal::showHistory));if(window!=null)window.show();else if(sheet==null||!sheet.isShowing())vpnTerminal.showHistory();}
    private void openNetworkSettings(){
        for(String action:Build.VERSION.SDK_INT>=29?new String[]{android.provider.Settings.Panel.ACTION_INTERNET_CONNECTIVITY,android.provider.Settings.ACTION_WIRELESS_SETTINGS}:new String[]{android.provider.Settings.ACTION_WIRELESS_SETTINGS})
            try{startActivity(new Intent(action));return;}catch(android.content.ActivityNotFoundException missing){/* The next one is on every phone. */}
    }
    private void press(){if(busy)return;if(access)toggle();else register(true);}
    private void changeView(){
        simple=!simple;getPreferences(MODE_PRIVATE).edit().putBoolean("simple_view",simple).apply();buildDashboard();
        View change=simple?easy.head.flip():full.head.flip();change.post(()->change.performAccessibilityAction(android.view.accessibility.AccessibilityNodeInfo.ACTION_ACCESSIBILITY_FOCUS,null));
        follow();
    }
    private void buildDashboard(){
        CharSequence message=detail==null?"":detail.getText();
        dial=new TerminalUi.Dial(this,simple);dial.setMotion(motion);dial.setOnClickListener(view->press());
        if(simple){
            easy=new HomeSimple(this,dial,this::changeView);full=null;telemetry=null;dashboardMap=null;loadLabel=loadValue=null;loadBar=null;status=easy.title;detail=easy.detail;
        }else{
            telemetry=new LiveNetworkPanel(this,readings);telemetry.selectors(countries,transports);
            dashboardMap=new RouteMapView(this);dashboardMap.setOnClickListener(view->navigate(2));if(mapOrigin!=null)dashboardMap.locate(mapOrigin);
            easy=null;full=new HomeFull(this,dial,telemetry,dashboardMap,this::changeView);status=full.state.title;detail=full.state.detail;loadLabel=full.state.loadLabel;loadValue=full.state.loadValue;loadBar=full.state.loadBar;
        }
        // The view with one button leads nowhere by accident: the course of the connection opens from the full view only.
        if(!simple){status.setOnClickListener(view->vpnTerminal.showHistory());status.setTooltipText(getString(R.string.connection_terminal_vpn));}
        detail.setText(message);
        TerminalUi.ScreenLayout root=TerminalUi.show(this,simple?easy:full);if(simple)root.setBackgroundColor(HomeSimple.NIGHT);else TerminalUi.tabs(full,this,0);dashboardRoot=root;
        showServers();showHome();
    }
    private void showHome(){
        if(findViewById(android.R.id.content)!=dashboardRoot.getParent())setContentView(dashboardRoot);
        int night=simple?HomeSimple.NIGHT:TerminalUi.BACKGROUND;getWindow().setStatusBarColor(night);getWindow().setNavigationBarColor(night);render();
    }
    void navigate(int tab){
        route=null;currentTab=tab;
        if(tab==1){startActivity(new Intent(this,ChatActivity.class).addFlags(Intent.FLAG_ACTIVITY_REORDER_TO_FRONT|Intent.FLAG_ACTIVITY_SINGLE_TOP));return;}
        if(tab==2)showRoute();else if(tab==3)showSettings();else showHome();
        follow();
    }
    /** The approximate place is asked for only while there is a map on the screen to show it. */
    private void follow(){if(loadResumed&&place.permitted()&&(route!=null||!simple&&dashboardRoot.getParent()!=null))place.start();else place.stop();}
    @Override public void onBackPressed(){if(currentTab!=0){navigate(0);return;}if(easy!=null&&easy.open()){easy.open(false);return;}super.onBackPressed();}
    private void handleTabIntent(){
        if(getIntent().getBooleanExtra("subscription_access",false)){
            getIntent().removeExtra("subscription_access");getIntent().removeExtra("tab");
            handler.post(()->{if(!isDestroyed()){navigate(3);SubscriptionUi.show(this);}});return;
        }
        if(getIntent().hasExtra("tab")){int tab=getIntent().getIntExtra("tab",0);getIntent().removeExtra("tab");handler.post(()->{if(!isDestroyed())navigate(tab);});}
    }
    @Override protected void onNewIntent(Intent intent){super.onNewIntent(intent);setIntent(intent);handleTabIntent();handleInvitation();}
    private void attach(LinearLayout parent,android.view.View view){
        if(view.getParent() instanceof android.view.ViewGroup)((android.view.ViewGroup)view.getParent()).removeView(view);
        parent.addView(view,new LinearLayout.LayoutParams(-1,-2));
    }
    private void showRoute(){
        route=new RoutePage(this,readings,connect,()->{if(place.permitted())place.start();else requestPermissions(new String[]{Manifest.permission.ACCESS_COARSE_LOCATION},31);},this::checkIp);
        if(mapOrigin!=null)route.map.locate(mapOrigin);
        route.place(placeState);TerminalUi.show(this,route);TerminalUi.tabs(route,this,2);showServers();
        render();
    }
    private void showSettings(){

        LinearLayout page=TerminalUi.dashboard(this),panel=new LinearLayout(this);TerminalUi.titleHeader(page,R.string.dashboard_settings_short);
        panel.setOrientation(LinearLayout.VERTICAL);int inset=TerminalUi.dp(this,18);panel.setPadding(inset,inset,inset,inset);
        SubscriptionUi.attach(this,panel);
        TerminalUi.button(panel,R.string.app_vpn_title,()->startActivity(new android.content.Intent(this,AppVpnActivity.class)));
        TerminalUi.label(panel,getString(R.string.dashboard_motion),14,TerminalUi.TEXT);
        TerminalToggle toggle=new TerminalToggle(this);toggle.setMotion(motion);toggle.setChecked(motion);
        toggle.setText(R.string.dashboard_motion);toggle.setContentDescription(getString(R.string.dashboard_motion));
        panel.addView(toggle,new LinearLayout.LayoutParams(-1,TerminalUi.dp(this,52)));
        toggle.setOnCheckedChangeListener((button,checked)->{
            motion=checked;toggle.setMotion(motion);getPreferences(MODE_PRIVATE).edit().putBoolean("motion",motion).apply();dial.setMotion(motion);
        });
        RadioSettings.attach(panel);
        speedButton=TerminalUi.button(panel,R.string.mesh_speed_profile,()->{
            if(!SpeedProfile.canSelect(ConnectionService.status,busy))return;
            new android.app.AlertDialog.Builder(this).setTitle(R.string.mesh_speed_profile)
                .setSingleChoiceItems(new String[]{"P0 · RS8/16 · legacy", "P1 · RS32/32 · CREDIT128", "P2 · P1 + Q1"},SpeedProfile.read(this),(dialog,index)->{
                    if(SpeedProfile.canSelect(ConnectionService.status,busy))SpeedProfile.save(this,index);
                    dialog.dismiss();render();
                }).setNegativeButton(android.R.string.cancel,null).show();
        });
        TerminalUi.label(panel,getString(R.string.mesh_speed_hint),13,TerminalUi.MUTED);
        String selectedLanguage=AppLanguage.selected(this);
        String languageName=selectedLanguage.equals("ru")?"Русский":selectedLanguage.equals("en")?"English":getString(R.string.language_system);
        TerminalUi.label(panel,getString(R.string.language),12,TerminalUi.AMBER);
        Spinner languagePicker=new Spinner(this);languagePicker.setTag("app_language");TerminalUi.picker(languagePicker,new String[]{getString(R.string.language_system),"Русский","English"});
        String[] languageCodes={"system","ru","en"};languagePicker.setSelection(java.util.Arrays.asList(languageCodes).indexOf(selectedLanguage));panel.addView(languagePicker);
        languagePicker.setOnItemSelectedListener(new AdapterView.OnItemSelectedListener(){
            public void onNothingSelected(AdapterView<?> parent){}
            public void onItemSelected(AdapterView<?> parent,android.view.View view,int position,long id){
                if(isFinishing()||isDestroyed()||!parent.isShown()||!selectedLanguage.equals(AppLanguage.selected(FriendsActivity.this))||languageCodes[position].equals(AppLanguage.selected(FriendsActivity.this)))return;
                AppLanguage.select(FriendsActivity.this,languageCodes[position]);getIntent().putExtra("tab",3);recreate();
            }
        });
        DeviceSupport.attach(this,panel,worker);
        TerminalUi.label(panel,getString(R.string.product_version,TerminalUi.version(this)),12,TerminalUi.MUTED);
        appUpdate.attach(panel);
        SupportAutomation.controls(this,panel);
        TechnicalMetadataUpload.controls(this,panel);
        TerminalUi.button(panel,R.string.attempt_last,()->AttemptView.show(this,this::chooseMode));
        TerminalUi.button(panel,R.string.diagnostics_send,()->Diagnostics.share(this));
        TerminalUi.label(panel,getString(R.string.friends_hint),12,TerminalUi.MUTED);
        attach(panel,activate);
        Button readiness=new Button(this);readiness.setText(R.string.readiness_title);panel.addView(readiness);
        readiness.setOnClickListener(view->{
            readiness.setEnabled(false);
            boolean activated=getPreferences(MODE_PRIVATE).getBoolean("activated",false);
            worker.execute(()->{
                String summary=FriendsReadiness.inspect(getApplicationContext(),activated);
                handler.post(()->{
                    readiness.setEnabled(true);if(isFinishing()||isDestroyed())return;
                    new android.app.AlertDialog.Builder(this).setTitle(R.string.readiness_title).setMessage(summary)
                        .setPositiveButton(android.R.string.ok,null)
                        .setNeutralButton(R.string.readiness_access,(dialog,which)->{
                            readiness.setEnabled(false);
                            worker.execute(()->{
                                String entitlement;
                                try { entitlement=new FriendsAccessAndroid(getApplicationContext(),android.os.SystemClock.elapsedRealtime()+20000).deviceStatus().isEmpty()?"INACTIVE":"ACTIVE"; }
                                catch(Exception ignored){entitlement="UNKNOWN";}
                                String result="normal_entitlement: "+entitlement;
                                handler.post(()->{readiness.setEnabled(true);if(!isFinishing()&&!isDestroyed())new android.app.AlertDialog.Builder(this).setTitle(R.string.readiness_title).setMessage(result).setPositiveButton(android.R.string.ok,null)
                                    .setNeutralButton(R.string.subscription_title,(accessDialog,button)->SubscriptionUi.show(this)).show();});
                            });
                        }).show();
                });
            });
        });
        ScrollView scroll=new ScrollView(this);scroll.addView(panel);
        page.addView(scroll,new LinearLayout.LayoutParams(-1,0,1));TerminalUi.tabs(page,this,3);
    }
    private void text(TextView view,String value){if(!value.contentEquals(view.getText()))view.setText(value);}
    /** Whether the phone itself has a network: the VPN stands between it and the app only while it is on. */
    private boolean online(){String value=ConnectionService.status;return !value.equals("off")&&!value.equals("failed")||getSystemService(android.net.ConnectivityManager.class).getActiveNetwork()!=null;}
    private void render(){
        if(connect==null)return;String value=ConnectionService.status;boolean on=value.equals("on"),off=value.equals("off");
        if(speedButton!=null){speedButton.setEnabled(SpeedProfile.canSelect(value,busy));speedButton.setText(getString(R.string.mesh_speed_profile)+": P"+SpeedProfile.read(this));}
        HomeState home=HomeState.of(value,ConnectionService.healthStatus,ConnectionService.failed,online(),access,busy);
        String server=loadTarget(),substitute=off?null:ConnectionService.substituteGateway,used=off?transport:ConnectionService.activeTransport;
        // A message belongs to the state it was written in. Only the name of a substitute stays as long as that server is used.
        if(shownStatus!=null&&!value.equals(shownStatus)||!java.util.Objects.equals(substitute,notedSubstitute)){
            notedSubstitute=substitute;seen="";detail.setText(substitute==null?"":getString(R.string.gateway_mesh_substitute,targetLabel(activeCountry),targetLabel(substitute)));
        }
        shownStatus=value;
        long attempt=ConnectionTerminal.VPN.snapshot().attempt;if(attempt!=telemetryAttempt||telemetrySession!=ConnectionService.sessionId){readings.forget();telemetryAttempt=attempt;telemetrySession=ConnectionService.sessionId;}
        boolean fresh=readings.sample(this,on),choice=Ui60Presentation.canSelectRoute(value,busy);
        countries.setEnabled(Ui60Presentation.canSelectRoute(value,busy));transports.setEnabled(Ui60Presentation.canSelectRoute(value,busy));countries.setAlpha(choice?1:.55f);transports.setAlpha(choice?1:.55f);
        dial.show(value,home);dial.setEnabled(!busy);
        String reason=home.broken()||home==HomeState.SILENT&&ConnectionService.failed?getString(AttemptView.brief(ConnectionService.failureMessage)):"";
        if(easy!=null)easy.show(home,server,!choice);
        if(full!=null){
            full.show(home);methodAdapter.advise(home.advice());if(fresh)telemetry.show();dashboardMap.update(server,targetLabel(server),home.route,motion);
            if(!reason.isEmpty())full.state.note(reason,R.string.what_happened,this::openFailure);
            else if(home==HomeState.OFFLINE)full.state.note(getString(home.note),R.string.network_settings,this::openNetworkSettings);
            else full.state.note(home==HomeState.CONNECTED?getString(home.note,methodLabel(used)):getString(home.note),0,null);
        }
        text(connect,getString(home==HomeState.FAILED?R.string.route_again:home==HomeState.OFFLINE?R.string.network_settings:home.open()?Ui60Presentation.action(value):R.string.friends_activate));connect.setEnabled(!busy);
        if(connect.isSelected()!=on||connect.getBackground()==null||connect.getTag()==null){connect.setTag("route_connect");connect.setSelected(on);TerminalUi.outline(connect,on?TerminalUi.MINT:TerminalUi.AMBER,Color.TRANSPARENT);}
        text(activate,getString(access?R.string.referral_title:R.string.friends_activate));activate.setEnabled(!busy);
        if(route!=null){
            route.map.update(server,targetLabel(server),home.route,motion);route.show(home,busy,transport,methodLabel(used),seen);
            CharSequence message=detail.getText();if(message.length()==0&&!reason.isEmpty())StateBlock.write(route.message,reason,R.string.what_happened,this::openFailure);else StateBlock.write(route.message,message.toString(),0,null);route.message.setVisibility(route.message.length()>0?View.VISIBLE:View.GONE);
            for(int index=0;index<route.servers.getChildCount();index++){View row=route.servers.getChildAt(index);row.setEnabled(choice);row.setAlpha(choice?1:.55f);}
        }
        renderLoad();
        if(Ui60Presentation.canReconnect(value,busy,reconnect)){reconnect=false;toggle();}
    }
    private String pendingInvitation="";
    private void handleInvitation(){
        String uri=getIntent().getDataString();getIntent().setData(null);
        if(uri==null)return;
        if(!uri.matches("familyconnect://invite/[0-9a-f]{64}")){detail.setText(R.string.friends_invite_rejected);return;}
        pendingInvitation=uri.substring("familyconnect://invite/".length());navigate(0);activate();
    }
    private void activate(){navigate(0);register(false);}
    private void register(boolean connectAfter){
        if(busy)return;
        if(pendingInvitation.isEmpty()&&!access){
            recover();return;
        }
        final String invitation=pendingInvitation;
        busy=true;detail.setText(access?getString(R.string.home_asking):"");render();
        worker.execute(()->{
            int message=R.string.friends_unavailable;String device="";
            try{device=new FriendsAccessAndroid(this).register(invitation);message=R.string.friends_activated;}
            catch(FriendsAccessAndroid.Denied denied){message=R.string.friends_invite_rejected;}catch(Exception failure){}
            final String registered=device;final int result=message;
            runOnUiThread(()->{if(isDestroyed())return;busy=false;
                if(!registered.isEmpty()){pendingInvitation="";access=true;getPreferences(MODE_PRIVATE).edit().putBoolean("activated",true).putString("device",registered).apply();prewarmReadiness();}
                detail.setText(result);render();if(connectAfter&&!registered.isEmpty())toggle();
            });
        });
    }
    private void recover(){
        // Authenticated recovery: the local identity may already be enrolled server-side.
        busy=true;detail.setText(access?getString(R.string.home_asking):"");render();
        worker.execute(()->{
            int message=R.string.friends_unavailable;String device="";
            try{device=new FriendsAccessAndroid(this).deviceStatus();if(!device.isEmpty())message=R.string.friends_activated;}
            catch(FriendsAccessAndroid.Denied denied){message=R.string.friends_invite_hint;}catch(Exception failure){}
            final String registered=device;final int result=message;
            runOnUiThread(()->{if(isDestroyed())return;busy=false;
                if(!registered.isEmpty()){access=true;getPreferences(MODE_PRIVATE).edit().putBoolean("activated",true).putString("device",registered).apply();}
                detail.setText(result);render();
            });
        });
    }
    private String supportCommand(String method,String argument){
        if(busy)return "BUSY";
        if("disconnect".equals(method)){reconnect=false;if("off".equals(ConnectionService.status))return "ALREADY_OFF";disconnect();return "DISCONNECT_REQUESTED";}
        if(!"off".equals(ConnectionService.status))return "DISCONNECT_FIRST";
        if("profile".equals(method)){SpeedProfile.save(this,Integer.parseInt(argument.substring(1)));render();return "NEXT_SESSION_"+argument;}
        if(!"telemost".equals(transport))return "SELECT_MESH_IN_APP_FIRST";
        if(VpnService.prepare(this)!=null)return "VPN_PERMISSION_REQUIRED";
        if(Build.VERSION.SDK_INT>=33&&checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS)!=android.content.pm.PackageManager.PERMISSION_GRANTED)return "NOTIFICATION_PERMISSION_REQUIRED";
        prepareConnect();return "CONNECT_REQUESTED";
    }
    private void disconnect(){startService(new Intent(this,ConnectionService.class).setAction("disconnect"));}
    private void toggle(){
        if(busy)return;if(!ConnectionService.status.equals("off")){reconnect=false;disconnect();return;}
        Intent permission=VpnService.prepare(this);if(permission!=null)startActivityForResult(permission,11);else prepareConnect();
    }
    private void prepareConnect(){
        if(!GatewayPicker.available(country,transport)){detail.setText(R.string.gateway_mesh_unavailable);return;}
        if(Build.VERSION.SDK_INT>=33&&checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS)!=android.content.pm.PackageManager.PERMISSION_GRANTED){requestPermissions(new String[]{Manifest.permission.POST_NOTIFICATIONS},12);return;}
        connectNow();
    }
    private void connectNow(){
        if(!GatewayPicker.available(country,transport)){detail.setText(R.string.gateway_mesh_unavailable);render();return;}
        activeCountry=country;getPreferences(MODE_PRIVATE).edit().putString("session_country",country).apply();
        ConnectionService.status="connecting";ConnectionService.failed=false;
        ConnectionService.requestedTransport=transport;
        startForegroundService(new Intent(this,ConnectionService.class).setAction("connect").putExtra("transport",transport).putExtra("country",country));render();
    }
    private void chooseMode(){openMethods(true);}
    @Override protected void onActivityResult(int request,int result,Intent data){super.onActivityResult(request,result,data);if(request==11){if(result==RESULT_OK)prepareConnect();else detail.setText(R.string.permission_denied);}}
    @Override public void onRequestPermissionsResult(int request,String[] permissions,int[] results){super.onRequestPermissionsResult(request,permissions,results);if(request==31)place.start();if(request==12)connectNow();}
    private void checkIp(){
        if(busy)return;busy=true;seen=getString(R.string.route_ip_wait);render();final long session=ConnectionService.sessionId;final String source=ConnectionService.vpnSource;
        worker.execute(()->{
            String result="";HttpsURLConnection connection=null;
            try{
                VpnHealth binding=new VpnHealth(this);android.net.Network network=binding.find(source);if(network==null)throw new IOException();
                connection=(HttpsURLConnection)network.openConnection(new URL("https://www.cloudflare.com/cdn-cgi/trace"));connection.setConnectTimeout(8000);connection.setReadTimeout(8000);connection.setInstanceFollowRedirects(false);
                if(connection.getResponseCode()!=200)throw new IOException();String ip="",region="";int size=0;
                try(BufferedReader input=new BufferedReader(new InputStreamReader(connection.getInputStream(),StandardCharsets.UTF_8))){String line;while((line=input.readLine())!=null){size+=line.length();if(size>4096)throw new IOException();if(line.startsWith("ip="))ip=line.substring(3);if(line.startsWith("loc="))region=line.substring(4);}}
                if(ip.isEmpty()||session!=ConnectionService.sessionId||!network.equals(binding.find(source)))throw new IOException();result=region.isEmpty()?ip:ip+" · "+region;
            }catch(Exception failure){}finally{if(connection!=null)connection.disconnect();}
            final String message=result;runOnUiThread(()->{if(isDestroyed())return;busy=false;seen=session==ConnectionService.sessionId&&!message.isEmpty()?getString(R.string.route_ip_seen,message):getString(R.string.route_ip_failed);render();});
        });
    }
    /** The server that is really used, which is another one than the chosen if that did not answer in MESH. */
    private String loadTarget(){
        if(ConnectionService.status.equals("off"))return country;
        String substitute=ConnectionService.substituteGateway;return substitute==null?activeCountry:substitute;
    }
    private void renderLoad(){
        if(loadLabel==null)return;
        boolean ru=getResources().getConfiguration().getLocales().get(0).getLanguage().equals("ru");
        ServerLoadPresentation load=ServerLoadPresentation.from(serverLoads.get(loadTarget()),loadTarget(),System.currentTimeMillis()/1000.0,ru);
        String text=load.label();Double percent=load.percent;
        text(loadLabel,load.title);text(loadValue,load.figure());loadBar.setContentDescription(text);loadBar.setProgress(percent==null?0:(int)Math.round(percent*10));loadBar.ink(ServerLoadMeter.color(load));
        loadLabel.setTooltipText(load.details);
    }
    private void refreshServerLoads(){if(!loadResumed||isDestroyed()||loadPending)return;loadNext=0;refreshLoad();}
    private void refreshLoad(){
        if(!loadResumed||isDestroyed())return;renderLoad();
        if(loadPending||SystemClock.elapsedRealtime()<loadNext)return;loadPending=true;
        loadWorker.execute(()->{java.util.Map<String,ServerLoad> result=null;try{result=ServerLoad.fetchAll();}catch(Exception ignored){}final java.util.Map<String,ServerLoad> value=result;
            handler.post(()->{if(isDestroyed())return;loadPending=false;loadNext=SystemClock.elapsedRealtime()+15000;
                if(value!=null){serverLoads.clear();serverLoads.putAll(value);}showServers();renderLoad();});});
    }
    /** The rows in the open window and on the Route screen follow the choice and the load. */
    private void showServers(){
        if(easy!=null)easy.servers(gatewayTargets,country,this::pickServer);
        for(LinearLayout list:new LinearLayout[]{sheetServers,route==null?null:route.servers}){
            if(list==null)continue;
            for(int index=0;index<gatewayTargets.length;index++){
                String target=gatewayTargets[index];View row=serverRow(target,list.getChildAt(index),list,list==sheetServers?ServerRow.Form.WINDOW:ServerRow.Form.LINE);
                Rows.choice(row,target.equals(country),()->{if(list==sheetServers)sheet.dismiss();pickServer(target);});if(row.getParent()==null)list.addView(row,new LinearLayout.LayoutParams(-1,-2));
            }
        }
    }
    private final class ServerAdapter extends BaseAdapter {
        public int getCount(){return gatewayTargets.length;}
        public Object getItem(int position){return gatewayTargets[position];}
        public long getItemId(int position){return position;}
        public View getView(int position,View recycled,ViewGroup parent){return serverRow(gatewayTargets[position],recycled,parent,true);}
        public View getDropDownView(int position,View recycled,ViewGroup parent){return serverRow(gatewayTargets[position],recycled,parent,false);}
    }
    private final class MethodAdapter extends BaseAdapter {
        private boolean advice;
        /** After a failure the caption advises to try another method. */
        void advise(boolean value){if(advice!=value){advice=value;notifyDataSetChanged();}}
        public int getCount(){return TRANSPORTS.length;}
        public Object getItem(int position){return TRANSPORTS[position];}
        public long getItemId(int position){return position;}
        public View getView(int position,View recycled,ViewGroup parent){return ServerRow.field(parent,recycled,advice?R.string.pick_method_other:R.string.pick_method,advice?TerminalUi.AMBER:TerminalUi.MUTED,methodLabel(TRANSPORTS[position]));}
    }
    private View serverRow(String code,View recycled,ViewGroup parent,boolean collapsed){
        return collapsed?ServerRow.field(parent,recycled,R.string.pick_server,TerminalUi.MUTED,targetLabel(code)):serverRow(code,recycled,parent,ServerRow.Form.WINDOW);
    }
    private View serverRow(String code,View recycled,ViewGroup parent,ServerRow.Form form){
        boolean ru=getResources().getConfiguration().getLocales().get(0).getLanguage().equals("ru"),reachable=GatewayPicker.available(code,transport),chosen=code.equals(country);
        ServerLoadPresentation presentation=ServerLoadPresentation.from(serverLoads.get(code),code,System.currentTimeMillis()/1000.0,ru);
        View row=ServerRow.show(parent,recycled,form,targetLabel(code),chosen,reachable,presentation);
        row.setContentDescription(targetLabel(code)+" · "+presentation.label()+(chosen?" · "+getString(R.string.gateway_selected):"")+(reachable?"":" · "+getString(R.string.gateway_mesh_unavailable_short)));return row;
    }
    @Override protected void onResume(){super.onResume();SupportAutomation.attach(this::supportCommand);ChatRuntime.deliverSavedNotifications(this);access=getPreferences(MODE_PRIVATE).getBoolean("activated",false);if(access){ChatNotifications.request(this);ChatDeliveryService.start(this);}if(appUpdate!=null){appUpdate.render();appUpdate.onForeground(this::showSettings);}loadResumed=true;follow();handler.post(loadRefresh);handler.post(restrictedRefresh);handler.post(refresh);}
    @Override protected void onPause(){SupportAutomation.detach();place.stop();loadResumed=false;handler.removeCallbacks(loadRefresh);handler.removeCallbacks(restrictedRefresh);handler.removeCallbacks(refresh);super.onPause();}
    @Override protected void onDestroy(){handler.removeCallbacks(refresh);handler.removeCallbacks(restrictedRefresh);if(place!=null)place.stop();if(sheet!=null)sheet.dismiss();loadResumed=false;handler.removeCallbacks(loadRefresh);loadWorker.shutdownNow();if(appUpdate!=null)appUpdate.close();worker.shutdownNow();super.onDestroy();}
}
