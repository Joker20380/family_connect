package com.familyconnect.app;

import android.Manifest;
import android.app.Activity;
import android.content.Intent;
import android.graphics.Color;
import android.net.VpnService;
import android.os.*;
import android.view.Gravity;
import android.widget.*;
import java.io.*;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.*;
import javax.net.ssl.HttpsURLConnection;

/** Separate open-test launcher: one-use invitation, no accounts or billing; separate from managed journal. */
public final class FriendsActivity extends LocalizedActivity {
    private static final String[][] TRANSPORTS={{"auto","Auto"},{"awg","AWG 3.1"},{"tcp","TCP REALITY"},{"telemost",TransportPresentation.MESH}};
    private final Handler handler=new Handler(Looper.getMainLooper());
    private final ExecutorService worker=Executors.newSingleThreadExecutor();
    private TextView status,detail,routeCaption,routeStatus,routeDetail,messageRoute;private Button check,activate,speedButton;private TerminalToggle connect;private Spinner countries,transports;
    private boolean busy,reconnect,initializing=true;
    private ConnectionTerminalView vpnTerminal,chatTerminal;
    private LinearLayout connectionWorkspace;
    private TerminalUi.Dial dial;
    private final ExecutorService loadWorker=Executors.newSingleThreadExecutor();
    private TextView loadLabel;private ProgressBar loadBar;
    private final java.util.HashMap<String,ServerLoad> serverLoads=new java.util.HashMap<>();
    private ServerAdapter serverAdapter;
    private boolean loadPending,loadResumed;private long loadNext;
    private final Runnable loadRefresh=new Runnable(){public void run(){refreshLoad();if(loadResumed)handler.postDelayed(this,3000);}};
    private final Runnable restrictedRefresh=new Runnable(){public void run(){if(!loadResumed)return;if(getPreferences(MODE_PRIVATE).getBoolean("activated",false))prewarmReadiness();handler.postDelayed(this,60000);}};
    private AppUpdateUi appUpdate;
    private boolean motion;
    private HomeBrand homeBrand;
    private TextView homeActiveTransport,homeBattery;
    private String country,activeCountry,lastManualGateway,notedSubstitute;
    private String[] gatewayTargets;
    private int targetIndex(){int index=java.util.Arrays.asList(gatewayTargets).indexOf(country);return index<0?0:index;}
    private void saveRoute(){getPreferences(MODE_PRIVATE).edit().putString("country",country.equals("ru")?"ru":"nl").putString("gateway_id",lastManualGateway).putString("transport",transport).apply();}
    private void prewarmReadiness(){
        for(String gateway:GatewayPicker.readinessTargets(country,transport))FriendsRestricted.prewarm(this,gateway);
    }
    private void configureGatewayPicker(){
        country=GatewayPicker.target(country,lastManualGateway,transport);
        gatewayTargets=GatewayPicker.targets(transport);serverAdapter.notifyDataSetChanged();countries.setSelection(targetIndex());
    }
    private String targetLabel(String target){return getString(target.equals("nl-amsterdam-1")?R.string.gateway_amsterdam_1:target.equals("nl-amsterdam-2")?R.string.gateway_amsterdam_2:target.equals("ru")?R.string.gateway_russia:R.string.gateway_assigned);}
    private LiveNetworkPanel telemetry;
    private RouteMapView routeMap, dashboardMap;
    private RouteLocation dashboardLocation;
    private android.location.Location mapOrigin;
    private TerminalUi.Dial routeDial;
    private RouteLocation routeLocation;
    private TextView locationStatus;
    private LinearLayout dashboardRoot;
    private int currentTab;
    private String transport;
    private long telemetryAttempt=-1,telemetrySession=-1;
    private boolean telemetryConnected;
    private final Runnable refresh=new Runnable(){public void run(){render();handler.postDelayed(this,500);}};
    @Override public void onCreate(Bundle state){
        super.onCreate(state);getWindow().addFlags(android.view.WindowManager.LayoutParams.FLAG_SECURE);transport=getPreferences(MODE_PRIVATE).getString("transport","auto");country=getPreferences(MODE_PRIVATE).getString("country","nl");
        TechnicalMetadataUpload.start(this);
        String selectedGateway=getPreferences(MODE_PRIVATE).getString("gateway_id","");lastManualGateway=ControlFriendsCatalog.explicit(selectedGateway)?selectedGateway:"nl-amsterdam-1";
        country=GatewayPicker.target(country,lastManualGateway,transport);gatewayTargets=GatewayPicker.targets(transport);
        motion=getPreferences(MODE_PRIVATE).getBoolean("motion",true);activeCountry=getPreferences(MODE_PRIVATE).getString("session_country",country);
        countries=new Spinner(this){@Override public boolean performClick(){refreshServerLoads();return super.performClick();}};
        countries.setContentDescription(getString(R.string.terminal_country));
        serverAdapter=new ServerAdapter();countries.setAdapter(serverAdapter);
        countries.setBackgroundColor(Color.TRANSPARENT);countries.setPadding(0,0,0,0);
        countries.setPopupBackgroundDrawable(TerminalUi.frame(this,TerminalUi.SURFACE,TerminalUi.FRAME));
        countries.setDropDownWidth(Math.min(TerminalUi.dp(this,340),getResources().getDisplayMetrics().widthPixels-TerminalUi.dp(this,48)));
        countries.setSelection(targetIndex());
        String[] transportLabels=new String[TRANSPORTS.length];for(int i=0;i<TRANSPORTS.length;i++)transportLabels[i]=TRANSPORTS[i][1];
        transports=new Spinner(this);TerminalUi.inlinePicker(transports,transportLabels);
        transports.setContentDescription(getString(R.string.terminal_transport));transports.setSelection(transport.equals("auto")?0:transport.equals("awg")?1:transport.equals("tcp")?2:3);
        countries.setOnItemSelectedListener(new AdapterView.OnItemSelectedListener(){
            public void onNothingSelected(AdapterView<?> parent){}
            public void onItemSelected(AdapterView<?> parent,android.view.View view,int position,long id){
                if(!parent.isShown())return;
                String next=(String)parent.getItemAtPosition(position);if(next.equals(country))return;
                country=next;if(ControlFriendsCatalog.explicit(country))lastManualGateway=country;saveRoute();AutomaticConnection.serverChosen(FriendsActivity.this);detail.setText("");
                if(!initializing&&!ConnectionService.status.equals("off")){reconnect=true;disconnect();}render();
            }
        });
        transports.setOnItemSelectedListener(new AdapterView.OnItemSelectedListener(){
            public void onNothingSelected(AdapterView<?> parent){}
            public void onItemSelected(AdapterView<?> parent,android.view.View view,int position,long id){
                if(!parent.isShown())return;
                String next=position>=0&&position<TRANSPORTS.length?TRANSPORTS[position][0]:"awg";if(next.equals(transport))return;
                transport=next;configureGatewayPicker();saveRoute();
                if(!initializing&&!ConnectionService.status.equals("off")){reconnect=true;disconnect();}render();
            }
        });
        appUpdate=new AppUpdateUi(this);buildDashboard();initializing=false;handleTabIntent();
        handleInvitation();
    }
    private void buildDashboard(){
        LinearLayout root=TerminalUi.dashboard(this);dashboardRoot=root;
        homeBrand=new HomeBrand(this);TerminalUi.dashboardHeader(root);
        LinearLayout panel=TerminalUi.dashboardPanel(root,1);
        dial=new TerminalUi.Dial(this);dial.setMotion(motion);
        dial.setOnClickListener(v->{if(busy)return;if(getPreferences(MODE_PRIVATE).getBoolean("activated",false))toggle();else register(true);});
        panel.addView(dial,new LinearLayout.LayoutParams(-1,0,1));
        status=TerminalUi.compactLabel(panel,"",18,TerminalUi.TEXT);status.setGravity(Gravity.CENTER);status.setMaxLines(2);
        messageRoute=TerminalUi.compactLabel(panel,"",12,TerminalUi.MUTED);
        connect=new TerminalToggle(this);connect.setControlled(true);connect.setMotion(motion);
        connect.setOnClickListener(v->{if(getPreferences(MODE_PRIVATE).getBoolean("activated",false))toggle();else register(true);});
        loadLabel=TerminalUi.compactLabel(panel,"",12,TerminalUi.MUTED);
        loadBar=new ProgressBar(this,null,android.R.attr.progressBarStyleHorizontal);loadBar.setMax(1000);
        loadBar.setProgressTintList(android.content.res.ColorStateList.valueOf(TerminalUi.MINT));
        loadBar.setProgressBackgroundTintList(android.content.res.ColorStateList.valueOf(Color.rgb(16,46,36)));
        LinearLayout.LayoutParams loadLayout=new LinearLayout.LayoutParams(-1,TerminalUi.dp(this,8));loadLayout.bottomMargin=TerminalUi.dp(this,12);panel.addView(loadBar,loadLayout);
        routeCaption=TerminalUi.compactLabel(root,"",12,TerminalUi.MUTED);routeCaption.setGravity(Gravity.CENTER);routeCaption.setMaxLines(2);routeCaption.setVisibility(android.view.View.GONE);
        connectionWorkspace=new LinearLayout(this);connectionWorkspace.setOrientation(LinearLayout.VERTICAL);connectionWorkspace.setTag("connection_workspace");
        telemetry=new LiveNetworkPanel(this);connectionWorkspace.addView(telemetry,new LinearLayout.LayoutParams(-1,-1));
        panel.removeView(messageRoute);telemetry.selectors(countries,transports,messageRoute);
        homeActiveTransport=new TextView(this);TerminalUi.textStyle(homeActiveTransport,12,TerminalUi.MUTED);homeActiveTransport.setTag("home_active_transport");
        homeBattery=new TextView(this);TerminalUi.textStyle(homeBattery,12,TerminalUi.MUTED);homeBattery.setTag("home_battery");
        for(TextView label:new TextView[]{homeActiveTransport,homeBattery}){label.setPadding(0,0,0,0);label.setIncludeFontPadding(false);label.setSingleLine(true);label.setHorizontallyScrolling(false);}
        LinearLayout.LayoutParams telemetryLayout=new LinearLayout.LayoutParams(-1,TerminalUi.dp(this,212));telemetryLayout.topMargin=TerminalUi.dp(this,8);root.addView(connectionWorkspace,telemetryLayout);
        activate=new Button(this);activate.setOnClickListener(v->{
            if(getPreferences(MODE_PRIVATE).getBoolean("activated",false))startActivity(new Intent(this,ReferralActivity.class));else activate();
        });
        TerminalUi.actionStyle(activate);
        detail=TerminalUi.compactLabel(panel,"",12,TerminalUi.MUTED);detail.setMaxLines(2);detail.setVisibility(android.view.View.GONE);
        detail.setEllipsize(android.text.TextUtils.TruncateAt.END);detail.setGravity(Gravity.CENTER);
        vpnTerminal=new ConnectionTerminalView(this,ConnectionTerminal.VPN,false,this::disconnect,true);connectionWorkspace.addView(vpnTerminal,new LinearLayout.LayoutParams(-1,-1));
        vpnTerminal.retry(this::chooseMode);
        status.setOnClickListener(view->vpnTerminal.showHistory());status.setTooltipText(getString(R.string.connection_terminal_vpn));
        chatTerminal=new ConnectionTerminalView(this,ConnectionTerminal.CHAT,true,()->{ConnectionTerminal.CHAT.end(ConnectionTerminal.CHAT.snapshot().attempt,ConnectionTerminal.Stage.CANCELLED,false);stopService(new Intent(this,ChatDeliveryService.class));ChatRuntime.stop();},true);connectionWorkspace.addView(chatTerminal,new LinearLayout.LayoutParams(-1,-1));
        detail.addTextChangedListener(new android.text.TextWatcher(){
            public void beforeTextChanged(CharSequence s,int start,int count,int after){}
            public void onTextChanged(CharSequence s,int start,int before,int count){detail.setVisibility(s.length()==0?android.view.View.GONE:android.view.View.VISIBLE);}
            public void afterTextChanged(android.text.Editable value){}
        });
        check=new Button(this);check.setText(R.string.check_ip);TerminalUi.actionStyle(check);check.setOnClickListener(v->checkIp());
        TerminalUi.tabs(root,this,0);
        dashboardMap=new RouteMapView(this,code->{});dashboardMap.compactPreview();
        dashboardMap.setOnClickListener(v->navigate(2));
        dashboardLocation=new RouteLocation(this,location->{mapOrigin=location;dashboardMap.locate(location);if(routeMap!=null)routeMap.locate(location);},resource->{});
        TerminalUi.compactDashboardDial(root,panel,dial,connectionWorkspace,dashboardMap);
        render();
    }
    void navigate(int tab){
        if(routeLocation!=null){routeLocation.stop();routeLocation=null;}
        locationStatus=null;routeMap=null;routeDial=null;routeStatus=null;routeDetail=null;currentTab=tab;
        if(tab==1)startActivity(new Intent(this,ChatActivity.class).addFlags(Intent.FLAG_ACTIVITY_REORDER_TO_FRONT|Intent.FLAG_ACTIVITY_SINGLE_TOP));
        else if(tab==2)showRoute();else if(tab==3)showSettings();else {setContentView(dashboardRoot);render();}
    }
    @Override public void onBackPressed(){if(currentTab!=0){navigate(0);return;}super.onBackPressed();}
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
    private LinearLayout dialogContent(){
        LinearLayout panel=new LinearLayout(this);panel.setOrientation(LinearLayout.VERTICAL);
        int p=TerminalUi.dp(this,18);panel.setPadding(p,p,p,p);panel.setBackground(TerminalUi.backdrop(this));return panel;
    }
    private void showRoute(){

        countries.setSelection(targetIndex());transports.setSelection(transport.equals("auto")?0:transport.equals("awg")?1:transport.equals("tcp")?2:3);

        LinearLayout page=dialogContent();page.setPadding(TerminalUi.dp(this,12),TerminalUi.dp(this,8),TerminalUi.dp(this,12),TerminalUi.dp(this,8));
        TerminalUi.dashboardHeader(page);
        LinearLayout heading=new LinearLayout(this);heading.setGravity(Gravity.CENTER_VERTICAL);
        TextView title=new TextView(this);TerminalUi.textStyle(title,20,TerminalUi.AMBER);title.setText(R.string.dashboard_route);heading.addView(title);page.addView(heading);
        ScrollView scroll=new ScrollView(this);LinearLayout panel=dialogContent();panel.setPadding(0,0,0,0);scroll.addView(panel);page.addView(scroll,new LinearLayout.LayoutParams(-1,0,1));
        TextView regionInfo=new TextView(this);TerminalUi.textStyle(regionInfo,12,TerminalUi.MUTED);regionInfo.setText(R.string.route_gestures);
        routeMap=new RouteMapView(this,code->regionInfo.setText(getString(R.string.route_preview,getString(code.equals("nl")?R.string.gateway_netherlands:R.string.gateway_russia))));
        if(mapOrigin!=null)routeMap.locate(mapOrigin);
        panel.addView(routeMap,new LinearLayout.LayoutParams(-1,TerminalUi.dp(this,250)));panel.addView(regionInfo);
        locationStatus=TerminalUi.label(panel,getString(R.string.route_location_permission),12,TerminalUi.MUTED);
        routeLocation=new RouteLocation(this,location->{mapOrigin=location;if(dashboardMap!=null)dashboardMap.locate(location);if(routeMap!=null)routeMap.locate(location);},resource->{if(locationStatus!=null)locationStatus.setText(resource);});
        TerminalUi.button(panel,R.string.route_locate,()->{if(routeLocation.permitted())routeLocation.start();else requestPermissions(new String[]{Manifest.permission.ACCESS_COARSE_LOCATION},31);});
        TerminalUi.label(panel,getString(R.string.route_note),11,TerminalUi.MUTED);
        routeStatus=TerminalUi.label(panel,"",14,TerminalUi.TEXT);
        routeDial=new TerminalUi.Dial(this);routeDial.setMotion(motion);
        routeDial.setBackground(TerminalUi.frame(this,TerminalUi.BACKGROUND,TerminalUi.FRAME));
        routeDial.setOnClickListener(v->{if(!busy)connect.performClick();});
        panel.addView(routeDial,new LinearLayout.LayoutParams(-1,TerminalUi.dp(this,250)));

        attach(panel,check);routeDetail=TerminalUi.label(panel,detail.getText().toString(),12,TerminalUi.MUTED);
        TerminalUi.tabs(page,this,2);
        TerminalUi.install(this,page);
        if(routeLocation.permitted())routeLocation.start();render();
    }
    private void showSettings(){


        LinearLayout page=dialogContent();page.setPadding(TerminalUi.dp(this,12),TerminalUi.dp(this,8),TerminalUi.dp(this,12),TerminalUi.dp(this,8));TerminalUi.dashboardHeader(page);
        LinearLayout panel=dialogContent();
        TerminalUi.label(panel,getString(R.string.dashboard_settings),20,TerminalUi.AMBER);
        SubscriptionUi.attach(this,panel);
        TerminalUi.button(panel,R.string.app_vpn_title,()->startActivity(new android.content.Intent(this,AppVpnActivity.class)));
        TerminalUi.label(panel,getString(R.string.dashboard_motion),14,TerminalUi.TEXT);
        TerminalToggle toggle=new TerminalToggle(this);toggle.setMotion(motion);toggle.setChecked(motion);
        toggle.setText(R.string.dashboard_motion);toggle.setContentDescription(getString(R.string.dashboard_motion));
        panel.addView(toggle,new LinearLayout.LayoutParams(-1,TerminalUi.dp(this,52)));
        toggle.setOnCheckedChangeListener((button,checked)->{
            motion=checked;toggle.setMotion(motion);getPreferences(MODE_PRIVATE).edit().putBoolean("motion",motion).apply();dial.setMotion(motion);connect.setMotion(motion);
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
        TerminalUi.install(this,page);
    }
    private TextView label(LinearLayout parent,String text,int size){return TerminalUi.label(parent,text,size,TerminalUi.TEXT);}
    private Button button(LinearLayout parent,int title,Runnable action){return TerminalUi.button(parent,title,action);}
    private void text(TextView view,String value){if(!value.contentEquals(view.getText()))view.setText(value);}
    private void render(){
        if(vpnTerminal!=null)vpnTerminal.refresh();if(chatTerminal!=null)chatTerminal.refresh();
        if(connect==null)return;String value=ConnectionService.status;boolean on=value.equals("on"),off=value.equals("off");
        if(speedButton!=null){speedButton.setEnabled(SpeedProfile.canSelect(value,busy));speedButton.setText(getString(R.string.mesh_speed_profile)+": P"+SpeedProfile.read(this));}
        homeBrand.connection(value,motion);
        String actual=ConnectionService.activeTransport;
        text(homeActiveTransport,!on?"—":actual.equals("awg")?"AWG 3.1":actual.equals("tcp")?"TCP":actual.equals("restricted")||actual.equals("telemost")?TransportPresentation.MESH:"—");
        homeActiveTransport.setContentDescription("VPN · "+getString(R.string.terminal_transport)+": "+homeActiveTransport.getText());
        homeActiveTransport.setTooltipText(homeActiveTransport.getContentDescription());
        int battery=getSystemService(android.os.BatteryManager.class).getIntProperty(android.os.BatteryManager.BATTERY_PROPERTY_CAPACITY);
        text(homeBattery,battery>=0&&battery<=100?battery+"%":"—");
        homeBattery.setContentDescription(getString(R.string.live_battery)+": "+homeBattery.getText());homeBattery.setTooltipText(homeBattery.getContentDescription());
        long attempt=ConnectionTerminal.VPN.snapshot().attempt;
        if(attempt!=telemetryAttempt||on!=telemetryConnected||telemetrySession!=ConnectionService.sessionId){telemetry.pause();telemetryAttempt=attempt;telemetryConnected=on;telemetrySession=ConnectionService.sessionId;}
        int connectionPane=ConnectionTerminal.homePane(value,ConnectionTerminal.VPN.snapshot());
        telemetry.setVisibility(connectionPane==0?android.view.View.VISIBLE:android.view.View.GONE);
        vpnTerminal.setVisibility(connectionPane==1?android.view.View.VISIBLE:android.view.View.GONE);
        chatTerminal.setVisibility(connectionPane==2?android.view.View.VISIBLE:android.view.View.GONE);
        text(messageRoute,getString(R.string.message_configured_route,ChatRuntime.configuredRoute()));
        dial.update(value,ConnectionService.healthStatus);dial.setEnabled(!busy);
        text(status,getString(ConnectionService.failed?ConnectionService.failureMessage:Ui60Presentation.status(value,false)));
        text(connect,getString(Ui60Presentation.action(value)));connect.setChecked(on);connect.setPending(Ui60Presentation.pending(value));boolean enabled=getPreferences(MODE_PRIVATE).getBoolean("activated",false);connect.setEnabled(!busy);text(activate,getString(enabled?R.string.referral_title:R.string.friends_activate));activate.setEnabled(!busy);
        String shownCountry=loadTarget(),substitute=off?null:ConnectionService.substituteGateway;
        String shownTransport=off?transport:ConnectionService.activeTransport;
        String transportLabel=shownTransport.equals("auto")?"Auto":shownTransport.equals("awg")?"AWG 3.1":shownTransport.equals("restricted")||shownTransport.equals("telemost")?TransportPresentation.MESH:"TCP REALITY";
        String summary=targetLabel(shownCountry)+"  /  "+transportLabel;
        text(routeCaption,summary);telemetry.connection(targetLabel(shownCountry),transportLabel,getString(off?R.string.off:on?(ConnectionService.healthStatus.equals("ok")?R.string.health_ok:ConnectionService.healthStatus.equals("unavailable")?R.string.health_unavailable:R.string.health_checking):R.string.connecting));if(connectionPane==0&&on)telemetry.sample();else telemetry.pause();renderLoad();
        String shownRegion=shownCountry.equals("ru")?"ru":"nl";
        telemetry.deviceBattery(battery);
        if(routeDial!=null){routeDial.setMotion(motion);routeDial.update(value,ConnectionService.healthStatus);routeDial.setEnabled(!busy);}
        if(dashboardMap!=null)dashboardMap.update(shownRegion,value,ConnectionService.healthStatus,false);
        if(routeMap!=null){routeMap.update(shownRegion,value,ConnectionService.healthStatus,motion);text(routeStatus,getString(off?R.string.route_selected:R.string.route_active)+" · "+summary+"\n"+getString(R.string.route_core)+": "+getString(off?R.string.route_waiting:on?R.string.on:R.string.connecting)+"\n"+getString(R.string.route_check)+": "+getString(ConnectionService.healthStatus.equals("ok")?R.string.health_ok:ConnectionService.healthStatus.equals("unavailable")?R.string.health_unavailable:off?R.string.route_waiting:R.string.health_checking));text(routeDetail,detail.getText().toString());}
        countries.setEnabled(Ui60Presentation.canSelectRoute(value,busy));check.setEnabled(!busy&&on);transports.setEnabled(Ui60Presentation.canSelectRoute(value,busy));
        if(!java.util.Objects.equals(substitute,notedSubstitute)){
            notedSubstitute=substitute;detail.setText(substitute==null?"":getString(R.string.gateway_mesh_substitute,targetLabel(activeCountry),targetLabel(substitute)));
        }
        if(ConnectionService.failed)text(detail,getString(ConnectionService.failureMessage));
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
        if(pendingInvitation.isEmpty()&&!getPreferences(MODE_PRIVATE).getBoolean("activated",false)){
            recover();return;
        }
        final String invitation=pendingInvitation;
        busy=true;detail.setText(R.string.checking);render();
        worker.execute(()->{
            int message=R.string.friends_unavailable;String device="";
            try{device=new FriendsAccessAndroid(this).register(invitation);message=R.string.friends_activated;}
            catch(FriendsAccessAndroid.Denied denied){message=R.string.friends_invite_rejected;}catch(Exception failure){}
            final String registered=device;final int result=message;
            runOnUiThread(()->{if(isDestroyed())return;busy=false;
                if(!registered.isEmpty()){pendingInvitation="";getPreferences(MODE_PRIVATE).edit().putBoolean("activated",true).putString("device",registered).apply();prewarmReadiness();}
                detail.setText(result);render();if(connectAfter&&!registered.isEmpty())toggle();
            });
        });
    }
    private void recover(){
        // Authenticated recovery: the local identity may already be enrolled server-side.
        busy=true;detail.setText(R.string.checking);render();
        worker.execute(()->{
            int message=R.string.friends_unavailable;String device="";
            try{device=new FriendsAccessAndroid(this).deviceStatus();if(!device.isEmpty())message=R.string.friends_activated;}
            catch(FriendsAccessAndroid.Denied denied){message=R.string.friends_invite_hint;}catch(Exception failure){}
            final String registered=device;final int result=message;
            runOnUiThread(()->{if(isDestroyed())return;busy=false;
                if(!registered.isEmpty())getPreferences(MODE_PRIVATE).edit().putBoolean("activated",true).putString("device",registered).apply();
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
    private void chooseMode(){
        String[] labels=new String[TRANSPORTS.length];for(int index=0;index<labels.length;index++)labels[index]=TRANSPORTS[index][1];
        new android.app.AlertDialog.Builder(this).setTitle(R.string.attempt_other_mode).setItems(labels,(dialog,index)->{
            transport=TRANSPORTS[index][0];configureGatewayPicker();saveRoute();transports.setSelection(index);
            if(!"off".equals(ConnectionService.status)){reconnect=true;disconnect();}else prepareConnect();
            render();
        }).setNegativeButton(android.R.string.cancel,null).show();
    }
    @Override protected void onActivityResult(int request,int result,Intent data){super.onActivityResult(request,result,data);if(request==11){if(result==RESULT_OK)prepareConnect();else detail.setText(R.string.permission_denied);}}
    @Override public void onRequestPermissionsResult(int request,String[] permissions,int[] results){super.onRequestPermissionsResult(request,permissions,results);if(request==31&&routeLocation!=null)routeLocation.start();if(request==12)connectNow();}
    private void checkIp(){
        busy=true;detail.setText(R.string.checking);render();final long session=ConnectionService.sessionId;final String source=ConnectionService.vpnSource;
        worker.execute(()->{
            String result=getString(R.string.failed);HttpsURLConnection connection=null;
            try{
                VpnHealth binding=new VpnHealth(this);android.net.Network network=binding.find(source);if(network==null)throw new IOException();
                connection=(HttpsURLConnection)network.openConnection(new URL("https://www.cloudflare.com/cdn-cgi/trace"));connection.setConnectTimeout(8000);connection.setReadTimeout(8000);connection.setInstanceFollowRedirects(false);
                if(connection.getResponseCode()!=200)throw new IOException();String ip="",region="";int size=0;
                try(BufferedReader input=new BufferedReader(new InputStreamReader(connection.getInputStream(),StandardCharsets.UTF_8))){String line;while((line=input.readLine())!=null){size+=line.length();if(size>4096)throw new IOException();if(line.startsWith("ip="))ip=line.substring(3);if(line.startsWith("loc="))region=line.substring(4);}}
                if(ip.isEmpty()||session!=ConnectionService.sessionId||!network.equals(binding.find(source)))throw new IOException();result="IP: "+ip+" · "+region;
            }catch(Exception failure){}finally{if(connection!=null)connection.disconnect();}
            final String message=result;runOnUiThread(()->{if(isDestroyed())return;busy=false;detail.setText(session==ConnectionService.sessionId?message:getString(R.string.failed));render();});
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
        loadLabel.setText(text);loadBar.setContentDescription(text);loadBar.setProgress(percent==null?0:(int)Math.round(percent*10));
        loadBar.setProgressTintList(android.content.res.ColorStateList.valueOf(ServerLoadMeter.color(load)));
        loadLabel.setTooltipText(load.details);
    }
    private void refreshServerLoads(){if(!loadResumed||isDestroyed()||loadPending)return;loadNext=0;refreshLoad();}
    private void refreshLoad(){
        if(!loadResumed||isDestroyed())return;renderLoad();
        if(loadPending||SystemClock.elapsedRealtime()<loadNext)return;loadPending=true;
        loadWorker.execute(()->{java.util.Map<String,ServerLoad> result=null;try{result=ServerLoad.fetchAll();}catch(Exception ignored){}final java.util.Map<String,ServerLoad> value=result;
            handler.post(()->{if(isDestroyed())return;loadPending=false;loadNext=SystemClock.elapsedRealtime()+15000;
                if(value!=null){serverLoads.clear();serverLoads.putAll(value);}if(serverAdapter!=null)serverAdapter.notifyDataSetChanged();renderLoad();});});
    }
    private final class ServerAdapter extends BaseAdapter {
        public int getCount(){return gatewayTargets.length;}
        public Object getItem(int position){return gatewayTargets[position];}
        public long getItemId(int position){return position;}
        public android.view.View getView(int position,android.view.View recycled,android.view.ViewGroup parent){return serverRow(gatewayTargets[position],recycled,parent,true);}
        public android.view.View getDropDownView(int position,android.view.View recycled,android.view.ViewGroup parent){return serverRow(gatewayTargets[position],recycled,parent,false);}
    }
    private android.view.View serverRow(String code,android.view.View recycled,android.view.ViewGroup parent,boolean collapsed){
        android.content.Context c=parent.getContext();LinearLayout row=(LinearLayout)recycled;
        if(row==null){row=new LinearLayout(c);row.setOrientation(LinearLayout.HORIZONTAL);row.setGravity(Gravity.CENTER_VERTICAL);}
        else row.removeAllViews();
        row.setPadding(0,0,0,0);row.setMinimumHeight(0);row.setBackgroundColor(Color.TRANSPARENT);row.setContentDescription(null);row.setActivated(false);
        boolean ru=code.equals("ru");
        ImageView flag=new ImageView(c);flag.setImageResource(ru?R.drawable.ic_flag_ru:R.drawable.ic_flag_nl);flag.setAdjustViewBounds(true);
        LinearLayout.LayoutParams flagParams=new LinearLayout.LayoutParams(TerminalUi.dp(c,24),TerminalUi.dp(c,16));flagParams.rightMargin=TerminalUi.dp(c,10);row.addView(flag,flagParams);
        TextView name=collapsed?new TerminalUi.InlineLabel(c):new TextView(c);name.setText(targetLabel(code));TerminalUi.textStyle(name,collapsed?12:14,collapsed?TerminalUi.MINT:TerminalUi.TEXT);name.setGravity(Gravity.CENTER_VERTICAL);
        LinearLayout title=new LinearLayout(c);title.setOrientation(LinearLayout.VERTICAL);title.addView(name);
        row.addView(title,new LinearLayout.LayoutParams(0,LinearLayout.LayoutParams.WRAP_CONTENT,1));
        if(collapsed){((TerminalUi.InlineLabel)name).label(name.getText()+"  ▾");name.setMinHeight(Math.max(TerminalUi.dp(c,48),(int)Math.ceil(name.getPaint().getFontMetrics().bottom-name.getPaint().getFontMetrics().top)));return row;}
        boolean locRu=getResources().getConfiguration().getLocales().get(0).getLanguage().equals("ru");
        ServerLoadPresentation presentation=ServerLoadPresentation.from(serverLoads.get(code),code,System.currentTimeMillis()/1000.0,locRu);
        if(!GatewayPicker.available(code,transport)){
            TextView unavailable=new TextView(c);unavailable.setText(R.string.gateway_mesh_unavailable_short);
            TerminalUi.textStyle(unavailable,11,TerminalUi.MUTED);title.addView(unavailable);
        }
        LinearLayout utilization=new LinearLayout(c);utilization.setOrientation(LinearLayout.VERTICAL);utilization.setGravity(Gravity.END);
        TextView load=new TextView(c);load.setText(presentation.percent==null?"—":presentation.value);load.setTooltipText(presentation.details);
        TerminalUi.textStyle(load,12,ServerLoadMeter.color(presentation));load.setGravity(Gravity.CENTER_VERTICAL|Gravity.END);
        utilization.addView(load);
        LinearLayout.LayoutParams meterParams=new LinearLayout.LayoutParams(TerminalUi.dp(c,78),TerminalUi.dp(c,8));meterParams.topMargin=TerminalUi.dp(c,3);
        utilization.addView(new ServerLoadMeter(c,presentation),meterParams);
        boolean stacked=c.getResources().getConfiguration().fontScale>1.15f||c.getResources().getConfiguration().screenWidthDp<340;
        LinearLayout.LayoutParams loadParams=new LinearLayout.LayoutParams(LinearLayout.LayoutParams.WRAP_CONTENT,LinearLayout.LayoutParams.WRAP_CONTENT);
        if(stacked){loadParams.topMargin=TerminalUi.dp(c,6);loadParams.gravity=Gravity.END;title.addView(utilization,loadParams);flagParams.gravity=Gravity.TOP;flagParams.topMargin=TerminalUi.dp(c,4);}
        else{loadParams.leftMargin=TerminalUi.dp(c,10);row.addView(utilization,loadParams);}
        boolean selected=code.equals(country);row.setActivated(selected);
        ImageView check=new ImageView(c);check.setImageResource(R.drawable.ic_check);check.setColorFilter(TerminalUi.MINT);check.setTag("server_selected");
        check.setImportantForAccessibility(android.view.View.IMPORTANT_FOR_ACCESSIBILITY_NO);check.setVisibility(selected?android.view.View.VISIBLE:android.view.View.INVISIBLE);
        LinearLayout.LayoutParams checkParams=new LinearLayout.LayoutParams(TerminalUi.dp(c,20),TerminalUi.dp(c,20));checkParams.leftMargin=TerminalUi.dp(c,8);
        if(stacked){checkParams.gravity=Gravity.TOP;checkParams.topMargin=TerminalUi.dp(c,4);}row.addView(check,checkParams);
        row.setContentDescription(targetLabel(code)+" · "+presentation.label()+(selected?" · "+getString(R.string.gateway_selected):"")+(GatewayPicker.available(code,transport)?"":" · "+getString(R.string.gateway_mesh_unavailable_short)));
        android.graphics.drawable.LayerDrawable background=new android.graphics.drawable.LayerDrawable(new android.graphics.drawable.Drawable[]{
            new android.graphics.drawable.ColorDrawable(selected?0xff183b33:TerminalUi.SURFACE),new android.graphics.drawable.ColorDrawable(0xff29443e)});
        background.setLayerHeight(1,TerminalUi.dp(c,1));background.setLayerGravity(1,Gravity.BOTTOM);row.setBackground(background);
        row.setMinimumHeight(TerminalUi.dp(c,64));row.setPadding(TerminalUi.dp(c,12),TerminalUi.dp(c,10),TerminalUi.dp(c,12),TerminalUi.dp(c,10));return row;
    }
    @Override protected void onResume(){super.onResume();SupportAutomation.attach(this::supportCommand);ChatRuntime.deliverSavedNotifications(this);if(getPreferences(MODE_PRIVATE).getBoolean("activated",false)){ChatNotifications.request(this);ChatDeliveryService.start(this);}if(dashboardLocation!=null&&dashboardLocation.permitted())dashboardLocation.start();if(appUpdate!=null){appUpdate.render();appUpdate.onForeground(this::showSettings);}loadResumed=true;handler.post(loadRefresh);handler.post(restrictedRefresh);handler.post(refresh);if(routeLocation!=null&&routeLocation.permitted())routeLocation.start();}
    @Override protected void onPause(){SupportAutomation.detach();if(dashboardLocation!=null)dashboardLocation.stop();loadResumed=false;handler.removeCallbacks(loadRefresh);handler.removeCallbacks(restrictedRefresh);handler.removeCallbacks(refresh);if(telemetry!=null)telemetry.pause();if(routeLocation!=null)routeLocation.stop();super.onPause();}
    @Override protected void onDestroy(){handler.removeCallbacks(refresh);handler.removeCallbacks(restrictedRefresh);if(routeLocation!=null)routeLocation.stop();loadResumed=false;handler.removeCallbacks(loadRefresh);loadWorker.shutdownNow();if(appUpdate!=null)appUpdate.close();worker.shutdownNow();super.onDestroy();}
}
