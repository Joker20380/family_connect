using System.Globalization;
using System.Text.RegularExpressions;
using Microsoft.Win32;
namespace FamilyConnect;

/// <summary>
/// The window of the application. This part holds what the service has said, what the user has chosen and what the service is asked for.
/// MainForm.Pages.cs says what stands on the pages, MainForm.Window.cs keeps the window itself, MainForm.Checks.cs is its own check.
/// </summary>
internal sealed partial class MainForm:Form
{
    // ---------- what the service has said ----------

    string state="unknown";string? transport,lastError,sessionNotice,sessionDetail,device;
    bool busy,tcpReady,awgReady,automatic,friendsReady,http2Ready,http3Ready,meshAvailable,polling,pollError;
    long revision;Func<Request,Task<Reply>> call=Wire.Call;
    /// <summary>What the service is doing for the user right now, and whether it has ever answered.</summary>
    string doing="";bool heard,leaving,failed;
    /// <summary>
    /// The answer to the user's last action, a notice of the service or the reason of a failure. A status poll that reports nothing of its own
    /// does not erase a failure before it has been read.
    /// </summary>
    string detail="";bool actionFailed;
    /// <summary>The last failure of a connection, only while the window is open. A failure from before that has no time.</summary>
    sealed record Failure(DateTime? At,string Target,string Protocol,string? Code,string? Detail,bool Access);
    Failure? last;

    // ---------- what the user has chosen ----------

    static readonly bool SystemRu=CultureInfo.CurrentUICulture.TwoLetterISOLanguageName=="ru";
    bool saves;string kept=@"Software\family_connect",language="system";bool ru=SystemRu,simple,motion=true,placed;
    string page="home",sheet="",pendingInvitation="",enterNote="";
    readonly Choice country=new(),mode=new();
    // Keys of the listed transports, in list order (TransportChoice.Offered).
    readonly List<string> modes=new(){"tcp","awg"};
    // The user's own choice. While a session runs the list shows that session instead.
    string preferred=TransportChoice.Default;bool syncing,switching;
    string Selected=>mode.SelectedIndex>=0&&mode.SelectedIndex<modes.Count?modes[mode.SelectedIndex]:TransportChoice.Default;
    string Target=>(string)country.Items[Math.Max(0,country.SelectedIndex)];
    /// <summary>The country of the chosen server: the first two letters of an identifier, the Netherlands for the assigned server.</summary>
    string Country=>Target=="ru"?"ru":ServerList.Ident(Target)?Target[..2]:"nl";
    bool Assigned=>!TransportChoice.TakesTarget(Selected);
    bool Available=>TransportChoice.Available(Selected,friendsReady,tcpReady,awgReady,http2Ready,http3Ready,meshAvailable);
    bool Cancellable=>TransportChoice.Cancellable(automatic,transport);
    bool NeedsInvitation=>(state is "off" or "inactive")&&!friendsReady&&!Available;
    bool Idle=>state is "off" or "inactive";

    /// <summary>What the main screen says. Every state has its own words, its own sign and its own colour.</summary>
    internal enum Stand{Off,Busy,On,Failed,Offline,Closed,Taken,Silent}
    Stand Now=>busy&&doing is "connect" or "disconnect"||switching||state=="pending"?Stand.Busy:state=="on"?Stand.On:state=="other-user"?Stand.Taken:!Idle?Stand.Silent
        :NeedsInvitation?Stand.Closed:failed?Stand.Failed:signal.Offline?Stand.Offline:Stand.Off;
    /// <summary>Whether a press of the round button connects or disconnects now.</summary>
    bool CanTurn=>!busy&&!switching&&(state=="on"||state=="pending"&&Cancellable||Idle&&Available);
    string ConnectionAction()=>state=="on"||(state=="pending"&&Cancellable)?"disconnect":TransportChoice.Connect(Selected,friendsReady,Target);

    // ---------- the parts of the window ----------

    readonly Scene scene=new(){Dock=DockStyle.Fill};readonly LinkBox field=new();readonly Signal signal=new();
    readonly System.Windows.Forms.Timer poll=new(){Interval=3000},loadTimer=new(){Interval=3000},clock=new(){Interval=1000};
    string T(string russian,string english)=>ru?russian:english;
    static string Version=>Application.ProductVersion.Split('+')[0];

    public MainForm(bool smoke,bool layoutTest=false)
    {
        saves=!smoke&&!layoutTest;
        mode.Items.AddRange(new object[]{"TCP REALITY","AWG 3.1"});mode.SelectedIndex=1;
        // The assigned server of the Netherlands, then every server of the list: the two built-in ones, and those learned from the signed list.
        if(saves)ServerListStore.Load();
        country.Items.Add("nl");country.Items.AddRange(ServerList.Current.Idents());country.SelectedIndex=0;
        if(saves)Recall();
        // A transport that is not listed yet (HTTP/2, HTTP/3 and MESH appear with the first status) stays the saved choice.
        country.SelectedIndexChanged+=(_,_)=>SaveSelection();mode.SelectedIndexChanged+=(_,_)=>{if(syncing)return;preferred=Selected;SaveSelection();};
        Text=$"Tact VPN · {Version}";Icon=Icon.ExtractAssociatedIcon(Application.ExecutablePath);Prepare();
        poll.Tick+=async(_,_)=>{if(pendingInvitation.Length>0&&!busy)await AcceptInvitation();else await PollStatus();};
        loadTimer.Tick+=async(_,_)=>{if(DateTime.UtcNow>=listNext)_=RefreshServers();await RefreshLoad();};clock.Tick+=(_,_)=>Measure();
        FormClosed+=(_,_)=>{foreach(var timer in new[]{poll,loadTimer,clock,beat})timer.Dispose();};
        Shown+=async(_,_)=>{
            if(layoutTest)return;
            if(smoke){Close();return;}
            Measure();clock.Start();if(placed)_=FindPlace();
            await Execute(new("status"));if(Idle)await EnsureIdentity();
            if(pendingInvitation.Length>0)await AcceptInvitation();else if(friendsReady&&Idle)await Execute(new("friends-register"));
            poll.Start();loadTimer.Start();await RefreshLoad();
        };
        PaintState();
    }

    // ---------- what is remembered between two starts ----------

    void Recall(){
        try{
            using var key=Registry.CurrentUser.OpenSubKey(kept);string? Read(string name)=>key?.GetValue(name) as string;
            language=Read("Language") is {} saved&&saved is "ru" or "en"?saved:"system";ru=language=="system"?SystemRu:language=="ru";
            bool moved=Read("Country")=="ru";
            string? gateway=Read("Gateway") as string;country.SelectedIndex=Math.Max(0,gateway is not null?country.Items.IndexOf(gateway):-1);
            // A server of the list that is not offered any more: the assigned server takes its place, and the window says so once.
            bool gone=gateway is not null&&ServerList.Ident(gateway)&&!country.Items.Contains(gateway);
            if(Read("Transport") is string chosen&&TransportChoice.Known(chosen))preferred=chosen;
            mode.SelectedIndex=preferred=="tcp"?0:1;
            simple=Read("View")=="simple";motion=Read("Motion")!="off";placed=Read("Place")=="on";
            if(Read("Window")?.Split(',') is [var x,var y]&&int.TryParse(x,out int left)&&int.TryParse(y,out int top))remembered=new(left,top);
            // «Россия» was offered until 0.2.18. Nobody can connect to it any more: a saved choice of it becomes Amsterdam, and the window says so once.
            // It is said last, and as something that stays until the next action: a status without news does not wipe it.
            if(moved){Keep("Country","nl");detail=T("Сервер «Россия» закрыт. Вместо него выбран ","The server Russia is closed. Chosen instead: ")+Bare(Target,ru)+".";actionFailed=true;}
            else if(gone){Keep("Country",Country);Keep("Gateway","");detail=Moved;actionFailed=true;}
        }catch(Exception e) when(e is System.Security.SecurityException or UnauthorizedAccessException or IOException){}
    }
    /// <summary>Writes a setting down; without a value it is as if it had never been chosen.</summary>
    void Keep(string name,string? value){
        if(!saves)return;
        try{using var key=Registry.CurrentUser.CreateSubKey(kept);if(value is null)key.DeleteValue(name,false);else key.SetValue(name,value);}
        catch(Exception e) when(e is System.Security.SecurityException or UnauthorizedAccessException or IOException){detail=T("Не удалось сохранить настройку.","Could not save the setting.");}
    }
    void SaveSelection()
    {
        revision++;loadNext=DateTime.MinValue;
        if(actionFailed||failed){actionFailed=failed=false;detail="";}
        Keep("Country",Country);Keep("Gateway",ServerList.Ident(Target)?Target:"");Keep("Transport",preferred);
        PaintState();
    }
    /// <summary>What the window says once when the server chosen before has left the list.</summary>
    string Moved=>T("Выбранный раньше сервер больше не предлагается. Вместо него выбран ","The server chosen before is no longer offered. Chosen instead: ")+Bare(Target,ru)+".";

    // ---------- the list of servers ----------

    DateTime listNext=DateTime.MinValue;bool listPending;
    /// <summary>Asks the server for the public list at most once in fifteen minutes; a changed list is shown at once.</summary>
    async Task RefreshServers(){
        if(listPending||!saves)return;listPending=true;listNext=DateTime.UtcNow.AddMinutes(15);
        try{if(await ServerListStore.Refresh()&&!IsDisposed&&!Disposing)ListServers();}
        catch(Exception){}
        finally{listPending=false;}
    }
    /// <summary>Brings the servers of the window in line with the current list. A choice that is gone becomes the assigned server, and the window says so once.</summary>
    internal void ListServers(){
        var offered=new List<object>{"nl"};offered.AddRange(ServerList.Current.Idents());
        if(offered.SequenceEqual(country.Items))return;
        string before=Target;country.Items.Clear();country.Items.AddRange(offered);
        int index=country.Items.IndexOf(before);country.SelectedIndex=Math.Max(0,index);
        if(index<0){detail=Moved;actionFailed=true;Keep("Country",Country);Keep("Gateway","");}
        // The loads were taken for the lines of the list before.
        allLoads.Clear();loadNext=DateTime.MinValue;PaintState();
    }
    void Speak(string value){language=value;ru=value=="system"?SystemRu:value=="ru";Keep("Language",value=="system"?null:value);if(!actionFailed)detail=heard&&state=="unknown"?Unreachable:Told();PaintState();}

    // ---------- what is asked of the service ----------

    internal void Invite(string uri){
        if(!Regex.IsMatch(uri,@"\Afamilyconnect://invite/[0-9a-f]{64}\z"))return;
        pendingInvitation=uri["familyconnect://invite/".Length..];page="home";sheet="";
        if(WindowState==FormWindowState.Minimized)WindowState=FormWindowState.Normal;
        Activate();
    }
    async Task EnsureIdentity(){
        try{
            var reply=await call(new("friends-create"));
            if(!reply.Ok||reply.Code is null){detail=AccessError(reply.Error,ru);return;}
            using var identity=System.Text.Json.JsonDocument.Parse(reply.Code);
            var reference=identity.RootElement.GetProperty("device").GetString();
            if(reference is null||!Regex.IsMatch(reference,@"\A[0-9a-f]{32}\z"))throw new IOException();
            device=reference;
        }catch(Exception){detail=T("Не удалось создать или открыть ключ устройства. Перезапустите приложение или установите его ещё раз.","Could not create or open the device key. Restart the app or install it again.");}
        finally{PaintState();}
    }
    async Task AcceptInvitation(){
        if(busy)return;
        string token=pendingInvitation;pendingInvitation="";
        var reply=await Execute(new("friends-register",token));
        if(reply?.Ok==true)Welcome();
        // The link stays in the field, so one press repeats the attempt.
        else{field.Text="familyconnect://invite/"+token;Ask(detail);}
    }
    /// <summary>Activates the access with the link from the field. Without a link the server is asked about the access that this computer may already have.</summary>
    async Task Enroll(){
        if(busy)return;
        var match=Regex.Match(field.Text.Trim(),@"\A(?:(?:https://185\.251\.89\.19:8443/(?:invite|i)/#|familyconnect://invite/)([0-9a-f]{64}))?\z");
        if(!match.Success){enterNote=T("Вставьте полную ссылку приглашения, полученную в приложении на телефоне.","Paste the full invitation link from the app on your phone.");PaintState();return;}
        enterNote=T("Подождите…","Please wait…");
        var reply=await Execute(new("friends-register",match.Groups[1].Value));
        if(reply?.Ok==true){field.Clear();Welcome();}else{enterNote=detail;detail="";PaintState();}
    }
    /// <summary>The place for a link, with the reason why the last one was not taken.</summary>
    void Ask(string reason){enterNote=reason;detail="";page="home";sheet="enter";PaintState();}
    void Welcome(){
        enterNote="";sheet="";detail=page=="home"?T("Доступ готов. Нажмите на круг, чтобы подключить.","Access is ready. Click the circle to connect."):T("Доступ готов. Подключитесь на главном экране.","Access is ready. Connect on the main screen.");PaintState();
    }
    /// <summary>Asks the server whether the access of this computer goes on, as at every start.</summary>
    async Task RenewAccess(){
        var reply=await Execute(new("friends-register",""));
        if(reply?.Ok==true){renewed=DateTime.Now;PaintState();}
    }
    DateTime? renewed;

    // The link of an invitation is asked for once and lives in the memory of the window.
    string link="",linkNote="";bool linkPending;
    async Task Share(){
        if(linkPending||link.Length>0)return;
        linkPending=true;linkNote="";PaintState();
        try{
            var reply=await call(new("friends-referral"));
            if(!reply.Ok)linkNote=AccessError(reply.Error,ru);
            else if(reply.Code is null||!Regex.IsMatch(reply.Code,@"\Ahttps://185\.251\.89\.19:8443/(?:invite|i)/#[0-9a-f]{64}\z"))throw new IOException();
            else link=reply.Code;
        }catch(OperationCanceledException){linkNote=AccessError("broker-timeout",ru);}
        catch(Exception){linkNote=AccessError("broker-unavailable",ru);}
        finally{linkPending=false;if(!IsDisposed)PaintState();}
    }

    /// <summary>The round button and the button of the route.</summary>
    async Task Turn(){
        if(Now==Stand.Closed){if(!busy)Cover("enter");return;}
        if(Now==Stand.Silent){await PollStatus();return;}
        if(!CanTurn)return;
        var action=new Request(ConnectionAction());Wind(action.Action!="disconnect");await Execute(action);
    }
    /// <summary>Another server or another protocol. A running connection is stopped and started again: the service changes nothing while it runs.
    /// When the service does not stop it, the connection is the old one, and so is the choice.</summary>
    async Task Choose(Choice choice,int index){
        Uncover();if(!choice.Enabled||choice.SelectedIndex==index)return;
        bool again=state=="on";int before=choice.SelectedIndex;string way=preferred;choice.SelectedIndex=index;Wave();
        if(!again){PaintState();return;}
        switching=true;Wind(true);
        try{
            await Execute(new("disconnect"));
            for(int wait=0;wait<60&&state=="pending"&&!IsDisposed;wait++){await Task.Delay(500);await PollStatus();}
        }finally{switching=false;}
        if(IsDisposed)return;
        if(Idle&&Available){await Execute(new(ConnectionAction()));return;}
        if(state=="on"){
            string reason=detail;
            if(choice==mode){preferred=way;SyncModes();SaveSelection();}else choice.SelectedIndex=before;
            detail=T("VPN не отключился, поэтому всё осталось по-прежнему. ","The VPN did not turn off, so everything is as it was. ")+reason;
        }
        PaintState();
    }

    // The code names this device's public key. Whoever issues an HTTP/2 or HTTP/3 profile binds
    // the profile to it, so the file works on this device only.
    async Task CopyDeviceCode()
    {
        var reply=await Execute(new("request"));
        if(reply is not {Ok:true,Code:{Length:>0} code})return;
        detail=Copy(code,"code")?T("Код устройства скопирован. Передайте его тому, кто выдаёт вам профиль HTTP/2 или HTTP/3.","Device code copied. Send it to whoever issues your HTTP/2 or HTTP/3 profile.")
            :T("Не удалось скопировать код устройства. Повторите попытку.","Could not copy the device code. Try again.");
        PaintState();
    }
    async Task AddProfile(){
        if(busy||!Idle)return;
        string? text;
        using(var dialog=new OpenFileDialog{Title=T("Добавить профиль HTTP/2 или HTTP/3","Add an HTTP/2 or HTTP/3 profile"),CheckFileExists=true,RestoreDirectory=true,
            Filter=T("Профиль Tact VPN|*.fchttpactivation;*.json|Все файлы|*.*","Tact VPN profile|*.fchttpactivation;*.json|All files|*.*")}){
            if(dialog.ShowDialog(this)!=DialogResult.OK)return;
            text=ReadProfile(dialog.FileName);
        }
        await ImportProfile(text);
    }
    // A signed profile is small. Anything that cannot be one is refused here, before the service
    // is asked: the request that carries it has a fixed size limit.
    static string? ReadProfile(string path)
    {
        try{
            using var stream=new FileStream(path,FileMode.Open,FileAccess.Read,FileShare.Read);
            if(stream.Length<2||stream.Length>8192)return null;
            var data=new byte[(int)stream.Length];stream.ReadExactly(data);
            int start=data.Length>=3&&data[0]==0xEF&&data[1]==0xBB&&data[2]==0xBF?3:0;
            string text=new System.Text.UTF8Encoding(false,true).GetString(data,start,data.Length-start);
            return System.Text.Json.JsonSerializer.SerializeToUtf8Bytes(new Request("activate-http",text),Activation.Json).Length>16384?null:text;
        }catch(Exception e) when(e is IOException or UnauthorizedAccessException or System.Security.SecurityException or NotSupportedException or ArgumentException){return null;}
    }
    // The service verifies the profile: signature, this device's key, age and sequence. The
    // window only passes the file on and offers the transport once it is stored.
    async Task ImportProfile(string? text)
    {
        if(busy)return;
        if(text is null){
            actionFailed=true;detail=T("Файл не прочитан или не является профилем Tact VPN.","The file could not be read or is not a Tact VPN profile.");PaintState();return;
        }
        var reply=await Execute(new("activate-http",text));
        if(reply is {Ok:false,Error:"activation-invalid"}){
            detail=T("Профиль не принят. Он недействителен, устарел, выдан другому устройству или уже заменён более новым.","Profile refused. It is invalid, expired, issued for another device or already replaced by a newer one.");PaintState();
        }
        if(reply is not {Ok:true,Error:null}||reply.Transport is not ("http2" or "http3"))return;
        preferred=reply.Transport;SyncModes();SaveSelection();
        detail=T("Профиль ","Profile ")+TransportChoice.Name(reply.Transport)+T(" сохранён и выбран. Подключитесь на главном экране."," is stored and selected. Connect on the main screen.");PaintState();
    }

    // Brings the list in line with what the service reported. It never changes the user's own
    // choice: a transport that is gone falls back to the default only for as long as it is gone.
    void SyncModes()
    {
        var offered=TransportChoice.Offered(http2Ready,http3Ready,meshAvailable,state,transport);
        syncing=true;
        try{
            if(!offered.SequenceEqual(modes)){
                mode.Items.RemoveRange(2,mode.Items.Count-2);modes.RemoveRange(2,modes.Count-2);
                foreach(var key in offered.Skip(2)){modes.Add(key);mode.Items.Add(TransportChoice.Name(key));}
                // Positions moved: a load sample taken for a position no longer describes it.
                loadSample=null;loadNext=DateTime.MinValue;
            }
            mode.SelectedIndex=modes.IndexOf(TransportChoice.Shown(modes,preferred,state,transport));
        }finally{syncing=false;}
    }
    async Task PollStatus()
    {
        if(busy||polling||IsDisposed)return;
        polling=true;long started=revision;
        try{
            Reply reply;
            try{reply=await call(new("status"));}
            catch(Exception){reply=new(false,"unknown");}
            if(IsDisposed||Disposing||busy||started!=revision)return;
            bool error=!reply.Ok;
            string next=error?"unknown":reply.State;
            // An unreachable service says nothing about stored profiles or the MESH worker.
            bool offered=error||(http2Ready==reply.Http2Ready&&http3Ready==reply.Http3Ready&&meshAvailable==reply.MeshAvailable);
            if(heard&&next==state&&error==pollError&&tcpReady==reply.TcpReady&&awgReady==reply.AwgReady&&transport==reply.Transport&&lastError==reply.Error&&automatic==reply.Automatic&&friendsReady==reply.FriendsReady
                &&offered&&sessionNotice==reply.Notice&&sessionDetail==reply.Detail)return;
            bool first=!heard;state=next;tcpReady=reply.TcpReady;awgReady=reply.AwgReady;transport=reply.Transport;lastError=reply.Error;automatic=reply.Automatic;friendsReady=reply.FriendsReady;device=reply.Device??device;
            sessionNotice=reply.Notice;sessionDetail=reply.Detail;heard=true;
            if(!error){http2Ready=reply.Http2Ready;http3Ready=reply.Http3Ready;meshAvailable=reply.MeshAvailable;}
            SyncModes();string told=Told();if(state!="pending")leaving=false;
            if(error){detail=Unreachable;actionFailed=failed=false;}
            else if(told.Length>0||!actionFailed||state is "on" or "pending"){detail=told;actionFailed=false;failed=false;if(reply.Error is not null&&Idle)Fail(reply.Error,false,first?null:DateTime.Now);}
            pollError=error;PaintState();
        }finally{polling=false;}
    }
    /// <summary>What the last status says about the connection, in words.</summary>
    string Told()=>lastError is null?NoticeText(sessionNotice):ErrorText(lastError,sessionDetail);
    string Unreachable=>T("Служба Tact VPN недоступна. Повторно запустите установщик приложения.","Tact VPN service is unavailable. Run the application installer again.");
    void Fail(string? code,bool access,DateTime? at){failed=true;last=new(at,Target,Selected,code,sessionDetail,access);}

    async Task<Reply?> Execute(Request action)
    {
        if(busy)return null;
        bool connect=action.Action.StartsWith("connect",StringComparison.Ordinal)||action.Action.StartsWith("friends-connect-",StringComparison.Ordinal);
        // The device code and a profile import do not change the connection; their replies do not describe it either.
        bool local=action.Action is "request" or "activate-http";
        revision++;busy=true;doing=connect?"connect":action.Action;leaving=action.Action=="disconnect";actionFailed=false;if(!local)failed=false;if(connect||leaving)detail="";PaintState();
        try{
            var reply=await call(action);
            if(!local){
                // A refusal says why nothing has happened. What is ready on this computer it does not say; the next status does.
                if(reply.Ok){
                    state=reply.State;transport=reply.Transport;automatic=reply.Automatic;friendsReady=reply.FriendsReady;device=reply.Device??device;sessionNotice=reply.Notice;
                    if(action.Action is "status" or "activate-tcp" or "connect-tcp")tcpReady=reply.TcpReady;
                    if(action.Action is "status" or "activate-awg" or "connect-awg")awgReady=reply.AwgReady;
                }else if(reply.State!="unknown")state=reply.State;
                lastError=reply.Error;sessionDetail=reply.Detail;heard=true;
                if(action.Action=="status"){http2Ready=reply.Http2Ready;http3Ready=reply.Http3Ready;meshAvailable=reply.MeshAvailable;}
            }
            if(action.Action=="activate-http"&&reply.Ok){http2Ready=reply.Http2Ready;http3Ready=reply.Http3Ready;}
            SyncModes();if(state!="pending")leaving=false;
            if(!reply.Ok||reply.Error is not null){
                bool access=action.Action.StartsWith("friends-",StringComparison.Ordinal)&&reply.Error?.StartsWith("mesh-",StringComparison.Ordinal)!=true;
                detail=access?AccessError(reply.Error,ru):ErrorText(reply.Error,reply.Detail);
                actionFailed=!reply.Ok&&(local||connect);
                if(Idle&&(connect&&!reply.Ok||!local&&reply is {Ok:true,Error:not null}))Fail(reply.Error,access,action.Action=="status"?null:DateTime.Now);
            }
            else detail=NoticeText(reply.Notice);
            return reply;
        }catch(Exception){state="unknown";leaving=false;heard=true;detail=Unreachable;return null;}
        finally{busy=false;doing="";PaintState();}
    }

    // ---------- words of the service ----------

    // What a connection that is being set up, or is running, has to tell. Never a failure.
    string NoticeText(string? notice)=>notice switch{
        "mesh-access"=>T("Получаем доступ к MESH…","Getting MESH access…"),
        "mesh-transport"=>T("Соединяемся со шлюзом MESH…","Connecting to the MESH gateway…"),
        "mesh-routes"=>T("Настраиваем маршруты и DNS…","Setting up routes and DNS…"),
        "http3-fallback"=>T("HTTP/3 не подключился в этой сети. Работаем через HTTP/2.","HTTP/3 did not connect on this network. Running over HTTP/2."),
        _=>""
    };
    string ErrorText(string? error,string? reason=null)=>error switch{
        "http-profile-required"=>T("Профиль для этого протокола не найден. Добавьте профиль HTTP/2 или HTTP/3 в настройках.","No profile is stored for this protocol. Add an HTTP/2 or HTTP/3 profile in Settings."),
        "mesh-engine-missing"=>T("Компонент MESH не установлен. Установите версию приложения с MESH.","The MESH component is not installed. Install an application build that includes MESH."),
        "mesh-retrying"=>T("MESH пока не подключился. Повторяем попытку; можно отменить.","MESH has not connected yet. Retrying; you can cancel.")+TransportChoice.Reason(reason,ru),
        "mesh-reconnecting"=>T("MESH прервался. Восстанавливаем подключение; можно отменить.","MESH was interrupted. Reconnecting; you can cancel.")+TransportChoice.Reason(reason,ru),
        "mesh-recovery-exhausted"=>T("MESH не подключился за несколько попыток. Проверьте сеть и подключитесь снова.","MESH did not connect after several attempts. Check your network and connect again.")+TransportChoice.Reason(reason,ru),
        "mesh-access-denied"=>T("Этому устройству не выдан доступ к MESH. Обратитесь к владельцу семьи.","This device has not been given MESH access. Contact the family owner.")+TransportChoice.Reason(reason,ru),
        "mesh-session-failed"=>T("Не удалось включить MESH.","Could not start MESH.")+TransportChoice.Reason(reason,ru),
        "mesh-cleanup-required"=>T("Настройки сети после MESH не восстановлены. Нажмите на круг ещё раз или перезапустите службу Tact VPN.","Network settings were not restored after MESH. Click the circle again or restart the Tact VPN service.")+TransportChoice.Reason(reason,ru),
        "activation-invalid"=>T("Активация недействительна, истекла или выдана другому устройству.","Activation is invalid, expired or belongs to another device."),
        "activation-required"=>T("Откройте файл активации выбранного подключения.","Open the activation file for the selected connection."),
        "other-user"=>T("Сначала отключите VPN в другой учётной записи Windows.","Disconnect the VPN in the other Windows account first."),
        "disconnect-first" or "busy"=>T("Сначала отключите VPN.","Disconnect the VPN first."),
        "awg-engine-missing"=>T("Компонент AWG отсутствует. Повторно запустите установщик.","AWG component is missing. Run the installer again."),
        "tcp-engine-missing"=>T("Компонент TCP отсутствует. Повторно запустите установщик.","TCP component is missing. Run the installer again."),
        "auto-switching"=>T("Проверяем соединение и выбираем доступный протокол…","Checking connectivity and selecting a protocol…"),
        "auto-exhausted"=>T("Доступные протоколы исчерпаны. Проверьте сеть и подключитесь повторно.","No working protocol remains. Check your network and connect again."),
        "auto-cleanup-required"=>T("Переключение остановлено: сеть не очищена. Перезапустите службу Tact VPN.","Switching stopped: network cleanup failed. Restart the Tact VPN service."),
        "auto-session-failed"=>T("Автоматическое подключение не удалось.","Automatic connection failed."),
        "tcp-reconnecting"=>T("VPN прервался. Повторяем подключение; можно отменить.","VPN was interrupted. Retrying; you can cancel."),
        "tcp-recovery-exhausted"=>T("VPN не удалось восстановить за три попытки. Проверьте сеть и подключитесь вручную.","VPN recovery stopped after three attempts. Check your network and connect manually."),
        "tcp-engine-exited"=>T("VPN остановился. Можно подключиться повторно.","VPN stopped. You can connect again."),
        "tcp-session-failed"=>T("Не удалось включить VPN. Проверьте настройки сети и повторите попытку.","Could not start VPN. Check network settings and try again."),
        "tcp-cleanup-required"=>T("Не удалось восстановить настройки сети. Перезапустите службу Tact VPN или Windows.","Could not restore network settings. Restart the Tact VPN service or Windows."),
        _=>T("Не удалось выполнить действие. Код: ","Operation failed. Code: ")+error
    };
    internal static string AccessError(string? code,bool ru)=>code switch{
        "access_rejected"=>ru?"Откройте ссылку приглашения и нажмите «Открыть приложение». Если доступ отозван, обратитесь к владельцу.":"Open an invitation link or paste it here. If access was revoked, contact the owner.",
        "tls_failed"=>ru?"Не удалось проверить защищённое соединение. Проверьте дату и время Windows.":"Could not verify the secure connection. Check Windows date and time.",
        "request_timeout"=>ru?"Сервер не ответил вовремя. Повторите попытку.":"The server did not respond in time. Retry.",
        "network_unavailable" or "service_unavailable"=>ru?"Сервер регистрации недоступен. Проверьте интернет и повторите попытку.":"Registration is unavailable. Check your connection and retry.",
        "rate_limited"=>ru?"Подождите минуту и повторите попытку.":"Wait a minute and retry.",
        "disconnect-first" or "busy"=>ru?"Сначала отключите VPN.":"Disconnect VPN first.",
        "invalid_response"=>ru?"Ответ сервера не прошёл проверку. Проверьте дату и версию приложения.":"The server response could not be verified. Check the date and app version.",
        "broker-timeout"=>ru?"Служба Windows не ответила. Перезапустите приложение.":"The Windows service did not respond. Restart the app.",
        "broker-unavailable"=>ru?"Нет связи со службой Tact VPN. Повторно запустите установщик.":"Cannot reach the Tact VPN service. Run the installer again.",
        _=>ru?"Действие не выполнено. Код: "+code:"Could not complete the action. Code: "+code
    };

    // ---------- the load of the servers ----------

    LoadSample? loadSample;bool loadPending;DateTime loadNext=DateTime.MinValue;long loadRevision=-1;int loadMode=-1;
    readonly Dictionary<string,LoadSample> allLoads=new();
    /// <summary>The load of one line of the list: of a country, or of a server that the monitor names by its identifier.</summary>
    LoadSample? LoadOf(string target)=>allLoads.TryGetValue(target,out var sample)&&sample.Fresh?sample:null;
    /// <summary>The load of the chosen server; null without fresh data.</summary>
    LoadSample? Burden=>!Assigned&&LoadOf(Target) is {} known?known:loadSample is {Fresh:true}&&loadRevision==revision&&loadMode==mode.SelectedIndex?loadSample:null;
    async Task RefreshLoad(){
        if(IsDisposed||Disposing)return;PaintState();
        if(loadPending||busy||page is not ("home" or "route"))return;
        if(DateTime.UtcNow<loadNext&&loadRevision==revision&&loadMode==mode.SelectedIndex)return;
        loadPending=true;long started=revision;int selected=mode.SelectedIndex;
        try{
            if(friendsReady&&!Assigned){
                var loads=await ServerLoad.FetchAll();
                if(!IsDisposed&&!Disposing&&started==revision&&selected==mode.SelectedIndex){
                    allLoads.Clear();foreach(var pair in loads)allLoads[pair.Key]=pair.Value;
                    loadSample=null;loadRevision=started;loadMode=selected;
                }
            }else{
                var target=await call(new("load-country",Selected));
                var sample=target.Ok&&target.Code is "ru" or "nl"?await ServerLoad.Fetch(target.Code):null;
                if(!IsDisposed&&!Disposing&&started==revision&&selected==mode.SelectedIndex){loadSample=sample;loadRevision=started;loadMode=selected;}
            }
        }catch(Exception){if(started==revision)loadSample=null;}
        finally{loadPending=false;loadNext=DateTime.UtcNow.AddSeconds(15);if(!IsDisposed&&!Disposing)PaintState();}
    }

    // ---------- updates ----------

    AppUpdate? availableUpdate;string updateNote="";DateTime? updateChecked;bool updating;
    async Task Upgrade(){
        if(busy)return;revision++;busy=true;doing="update";updating=true;updateNote="";PaintState();
        try{
            if(availableUpdate is null){availableUpdate=await Updates.Check(Version);updateChecked=DateTime.Now;}
            else{
                string installer=await Updates.Download(availableUpdate);Updates.LaunchInstaller(installer,availableUpdate);
                busy=false;state="off";Close();
            }
        }catch(Exception){updateNote=T("Обновление недоступно или не прошло проверку. Текущая версия сохранена.","Update unavailable or verification failed. The current version is preserved.");}
        finally{busy=updating=false;doing="";if(!IsDisposed)PaintState();}
    }
}
