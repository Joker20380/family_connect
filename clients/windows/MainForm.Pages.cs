using System.Globalization;
namespace FamilyConnect;

/// <summary>What stands on the pages and in the sheets, at the places of the approved look. All numbers are units of 1/96 inch.</summary>
internal sealed partial class MainForm
{
    // The logo of Tact VPN, exactly as its drawing gives it: a hexagon whose upper side is the letter T.
    const string MintPart="M75.467 10.971 96.533 47.460 81.067 47.460 67.733 24.366ZM96.533 52.540 75.467 89.029 67.733 75.634 81.067 52.540ZM71.067 91.569 28.933 91.569 36.667 78.175 63.333 78.175Z"+
        "M24.533 89.029 3.467 52.540 18.933 52.540 32.267 75.634ZM3.467 47.460 24.533 10.971 32.267 24.366 18.933 47.460Z",
        LetterPart="M28.933 8.431 71.067 8.431 63.333 21.825 56.697 21.825 56.697 57.390 43.303 57.390 43.303 21.825 36.667 21.825Z",SmallCodeFrame="M-5 14V-5H14M76-5H95V14M95 76V95H76M14 95H-5V76",
        SmallCode="M36 0h6v6h-6zM36 6h6v6h-6zM36 12h6v6h-6zM42 18h6v6h-6zM48 18h6v6h-6zM36 24h6v6h-6zM36 30h6v6h-6zM12 36h6v6h-6zM18 36h6v6h-6zM30 36h6v6h-6zM36 36h6v6h-6zM42 36h6v6h-6zM48 36h6v6h-6z"+
        "M54 36h6v6h-6zM60 36h6v6h-6zM6 42h6v6h-6zM12 42h6v6h-6zM42 42h6v6h-6zM48 42h6v6h-6zM54 42h6v6h-6zM60 42h6v6h-6zM72 42h6v6h-6zM84 42h6v6h-6zM12 48h6v6h-6zM18 48h6v6h-6zM30 48h6v6h-6zM42 48h6v6h-6z"+
        "M48 48h6v6h-6zM66 48h6v6h-6zM72 48h6v6h-6zM78 48h6v6h-6zM42 54h6v6h-6zM48 54h6v6h-6zM54 54h6v6h-6zM60 54h6v6h-6zM72 54h6v6h-6zM84 54h6v6h-6zM36 60h6v6h-6zM48 60h6v6h-6zM60 60h6v6h-6zM66 60h6v6h-6z"+
        "M72 60h6v6h-6zM78 60h6v6h-6zM42 66h6v6h-6zM54 66h6v6h-6zM60 66h6v6h-6zM78 66h6v6h-6zM36 72h6v6h-6zM42 72h6v6h-6zM54 72h6v6h-6zM60 72h6v6h-6zM66 72h6v6h-6zM72 72h6v6h-6zM84 72h6v6h-6zM42 78h6v6h-6z"+
        "M48 78h6v6h-6zM78 78h6v6h-6zM84 78h6v6h-6zM48 84h6v6h-6zM54 84h6v6h-6zM72 84h6v6h-6zM0 0h30v30h-30zM5 5v20h20v-20zM10 10h10v10h-10zM60 0h30v30h-30zM65 5v20h20v-20zM70 10h10v10h-10zM0 60h30v30h-30z"+
        "M5 65v20h20v-20zM10 70h10v10h-10z";
    const string Support="https://t.me/connectfamily_bot";
    const Face Plain=Face.Regular;

    /// <summary>Brings the window in line with everything that is known. Only what has changed is painted again.</summary>
    void PaintState(){
        if(IsDisposed||Disposing)return;
        // An HTTP profile names its own server and a MESH route comes from the signed catalog:
        // the choice of a server is shown as not applying instead of being silently ignored.
        country.Fixed=Selected=="mesh"?T("Шлюз MESH","MESH gateway"):Assigned?T("Сервер профиля","Profile server"):null;
        mode.Enabled=!busy&&!switching&&(Idle||state=="on");country.Enabled=mode.Enabled&&country.Fixed is null;
        Tint(Now switch{Stand.On=>Look.Mint,Stand.Failed=>Look.Coral,Stand.Offline=>Look.Muted,Stand.Silent=>heard?Look.Coral:Look.Muted,_=>Look.Amber});
        if(globe.Update(City,here,ServerName,T("Компьютер","Computer"),Way,Moves))Go();
        field.Hint="https://…/invite/#…";field.AccessibleName=T("Ссылка из приглашения","Link from the invitation");
        scene.Show(Compose());
        // A change is followed more closely than rest.
        int wait=state=="pending"||heard&&state=="unknown"?1000:3000;if(poll.Interval!=wait)poll.Interval=wait;
    }
    View Compose(){
        float low=Math.Max(620,High);var view=new View{Name=simple?"simple":page,Cover=sheet};
        if(simple)Easy(view,Math.Max(560,High));else if(page=="home")Home(view,low);else if(page=="route")Route(view,low);
        else{
            var lay=new Lay(view,Pane.Page,page=="chats"?75:70);Strip(lay);
            switch(page){
                case "chats":Chats(lay);break;case "settings":Settings(lay);break;case "sub":Subscription(lay);break;case "conn":Connection(lay);break;
                case "look":Appearance(lay);break;case "help":Help(lay);break;case "about":About(lay);break;case "invite":Invitation(lay);break;
            }
            view.Page=new(0,62,Wide,High-65-62);view.PageHeight=lay.Y-62;
        }
        Header(view);if(!simple)Sections(view);if(sheet.Length>0)Sheet(view);WindowKeys(view);return view;
    }

    // ---------- words that are used in several places ----------

    /// <summary>The name of a server: the two built-in ones and «Россия» as the window has always called them, a server of the list as the list names it.</summary>
    static string Bare(string target,bool ru)=>target switch{"ru"=>ru?"Россия":"Russia","nl-amsterdam-1"=>ru?"Амстердам 1":"Amsterdam 1","nl-amsterdam-2"=>ru?"Амстердам 2":"Amsterdam 2",
        _ when ServerList.Ident(target)=>ServerList.Current.Find(target)?.Name(ru)??target,_=>ru?"Амстердам":"Amsterdam"};
    /// <summary>The country of a server as a note under its name.</summary>
    string Where(string target)=>target=="nl"?T("Назначенный сервер","Assigned server"):target=="ru"?"":ServerList.Country(ServerList.Ident(target)?target[..2]:"nl",ru);
    /// <summary>The server as a line of a list; the one that the service assigns itself is named so.</summary>
    string Listed(string target)=>Bare(target,ru)+(target=="nl"?T(" · назначенный"," · assigned"):"");
    string ServerName=>country.Fixed??Bare(Target,ru);
    double[]? City=>Assigned?null:Earth.Server(Target);
    RouteSign Way=>Now switch{Stand.Busy=>RouteSign.Connecting,Stand.On=>RouteSign.Connected,Stand.Failed=>RouteSign.Failed,Stand.Offline=>RouteSign.Offline,Stand.Closed=>RouteSign.Closed,_=>RouteSign.Off};
    static (string text,double part,Color ink) Percent(LoadSample? sample)=>
        sample?.Percent is double p?((sample.Estimated?"≈":"")+Math.Round(p).ToString(CultureInfo.InvariantCulture)+"%",p/100,Math.Round(p)>84?Look.Hot:Look.Load):("—",0,Look.Muted);
    CultureInfo Tongue=>CultureInfo.GetCultureInfo(ru?"ru-RU":"en-GB");
    string Number(double value)=>value.ToString("0.0",Tongue);
    string Speed(float kb)=>kb<1000?Math.Round(kb)+"\u00a0"+T("КБ/с","KB/s"):Number(kb/1024)+"\u00a0"+T("МБ/с","MB/s");
    static string Dbm(int value,bool ru)=>"−"+Math.Abs(value)+"\u00a0"+(ru?"дБм":"dBm");
    string Clock(DateTime at)=>at.Date==DateTime.Today?T("Сегодня, ","Today, ")+at.ToString("HH:mm",Tongue):at.ToString("d MMMM, HH:mm",Tongue);
    string Checked(DateTime at)=>at.Date==DateTime.Today?T("Проверено сегодня в ","Checked today at ")+at.ToString("HH:mm",Tongue)+".":T("Проверено ","Checked ")+at.ToString("d MMMM, HH:mm",Tongue)+".";
    string Running=>TransportChoice.Name(TransportChoice.Known(transport)?transport!:Selected);
    /// <summary>What the globe and the map show, in words.</summary>
    string Sight=>Now switch{
        Stand.Busy=>T("Подключаемся к ","Connecting to ")+ServerName+".",Stand.On=>ServerName+T(": компьютер соединён.",": the computer is connected."),
        Stand.Failed=>ServerName+T(": не соединилось.",": could not connect."),Stand.Offline=>T("Выбран ","Chosen: ")+ServerName+T(". Интернета нет.",". There is no internet."),
        _=>T("Выбран ","Chosen: ")+ServerName+T(". VPN выключен.",". The VPN is off.")};

    /// <summary>The state of the VPN: a title, one sentence and, when there is something to do or to read, a word that can be pressed.</summary>
    (string title,string note,string more,Action? act) Message()=>Now switch{
        Stand.On=>(T("VPN включён","VPN is on"),detail.Length>0?detail:T("Связь проверена, протокол ","Connection checked, protocol ")+Running,"",null),
        Stand.Busy=>(Changing,detail.Length>0?detail:!switching&&!leaving&&CanTurn?T("Чтобы отменить, нажмите ещё раз","Click again to cancel"):T("Подождите несколько секунд","Wait a few seconds"),"",null),
        Stand.Failed=>(T("Не подключилось","Not connected"),Short(last?.Code),T("Что произошло","What happened"),()=>Cover("fail")),
        Stand.Offline=>(T("Нет интернета","No internet"),T("Проверьте Wi-Fi или кабель.","Check Wi-Fi or the cable."),T("Настройки сети","Network settings"),()=>Visit("ms-settings:network-status")),
        Stand.Closed=>(T("Нужно приглашение","Invitation needed"),detail.Length>0?detail:T("Откройте ссылку, которую вам прислали, и нажмите «Открыть приложение»","Open the link you were sent and choose “Open app”"),"",null),
        Stand.Taken=>(T("VPN занят","VPN is in use"),ErrorText("other-user"),"",null),
        Stand.Silent=>heard?(T("Служба не отвечает","The service is silent"),detail.Length>0?detail:Unreachable,"",null):(T("Проверяем","Checking"),T("Спрашиваем службу Tact VPN","Asking the Tact VPN service"),"",null),
        _=>(T("VPN выключен","VPN is off"),detail.Length>0?detail:T("Приложения выходят в сеть напрямую","Apps go online directly"),"",null)};
    string Changing=>switching?T("Переподключение","Reconnecting"):leaving?T("Отключение","Disconnecting"):lastError is "tcp-reconnecting" or "mesh-reconnecting"?T("Восстанавливаем","Reconnecting"):
        lastError=="mesh-cleanup-required"?T("Сеть не восстановлена","Network not restored"):T("Подключение","Connecting");
    /// <summary>The same for the simple mode: large letters, few words.</summary>
    (string title,string hint) Easier(){
        var (title,note,_,_)=Message();
        var (easy,hint)=Now switch{
            Stand.On=>(title,T("Всё работает. Можно открывать другие приложения","Everything works. You can open other apps")),
            Stand.Busy=>(Changing==T("Подключение","Connecting")?T("Подключаем VPN","Connecting"):title,T("Подождите несколько секунд","Wait a few seconds")),
            Stand.Failed=>(T("Не получилось","It did not work"),T("Нажмите на круг ещё раз. Если не поможет, позвоните тому, кто вас пригласил","Click the circle again. If it does not help, call the person who invited you")),
            Stand.Offline=>(title,T("Включите Wi-Fi или проверьте кабель","Turn on Wi-Fi or check the cable")),
            Stand.Closed=>(title,T("Откройте ссылку, которую вам прислали","Open the link you were sent")),
            Stand.Off=>(title,T("Нажмите на круг, чтобы подключить","Click the circle to connect")),_=>(title,note)};
        // What the service has to tell is shown here too as long as it stays short.
        bool told=detail.Length>0&&Now is Stand.On or Stand.Busy or Stand.Closed or Stand.Off&&Look.Wrap(detail,Plain,19.5f,Lay.Room).Count<=4;
        return (easy,told?detail:hint);
    }
    /// <summary>Why it did not connect, in one short sentence. The whole text is one press away.</summary>
    string Short(string? code)=>code switch{
        "network_unavailable" or "service_unavailable"=>T("Сервер регистрации не отвечает.","The registration server does not answer."),
        "request_timeout" or "broker-timeout"=>T("Ответ не пришёл вовремя.","No answer in time."),
        "access_rejected"=>T("Этому компьютеру отказано в доступе.","This computer was refused access."),
        "tls_failed" or "invalid_response"=>T("Ответ сервера не прошёл проверку.","The answer of the server failed the check."),
        "rate_limited"=>T("Слишком часто. Подождите минуту.","Too often. Wait a minute."),
        "awg-engine-missing" or "tcp-engine-missing" or "mesh-engine-missing"=>T("Не хватает части приложения.","A part of the app is missing."),
        "auto-exhausted" or "tcp-recovery-exhausted" or "mesh-recovery-exhausted"=>T("Сервер не отвечает.","The server does not answer."),
        "tcp-engine-exited"=>T("VPN остановился.","The VPN stopped."),
        "auto-cleanup-required" or "tcp-cleanup-required" or "mesh-cleanup-required"=>T("Сеть не восстановлена.","The network was not restored."),
        "mesh-access-denied"=>T("Доступа к MESH пока нет.","There is no MESH access yet."),
        "http-profile-required" or "activation-required"=>T("Нет профиля для этого протокола.","There is no profile for this protocol."),
        _=>T("VPN не включился.","The VPN did not start.")};
    /// <summary>A failure as it is told now, in the language that is chosen now.</summary>
    string Reason(Failure one)=>one.Access?AccessError(one.Code,ru):ErrorText(one.Code,one.Detail);
    string Dialled(Failure one)=>one.Protocol=="mesh"?T("Шлюз MESH","MESH gateway"):TransportChoice.TakesTarget(one.Protocol)?Bare(one.Target,ru):T("Сервер профиля","Profile server");

    // ---------- the frame of the window ----------

    void Header(View view){
        var lay=new Lay(view,Pane.Bar,0);bool name=simple||page=="home";
        lay.Part("",new(10,10,360,simple?72:52),(board,box,_)=>{board.Fill(Look.Background,box);board.Edge(Look.Frame,box);});
        if(simple||!Inner)lay.Part("",simple?new(23,33,5,26):new(19,27,4,18),(board,box,_)=>{
            // Three lamps, one under another.
            float block=box.Width>4?6:4,step=box.Width>4?10:7;for(int i=0;i<3;i++)board.Fill(Look.Amber,new(box.X,box.Y+i*step,box.Width,block));
        });
        if(name){
            lay.Part("",simple?new(40,26,40,40):new(33,22,28,28),(board,box,_)=>{board.Solid(MintPart,Look.LogoMint,box.X,box.Y,box.Width,100);board.Solid(LetterPart,Look.LogoLetter,box.X,box.Y,box.Width,100);});
            lay.Words("head","Tact VPN",Face.Solid,simple?26:18,Look.Text,simple?92:71,simple?46:36);return;
        }
        string title=page switch{"chats"=>T("Чаты","Chats"),"route"=>T("Маршрут","Route"),"settings"=>T("Настройки","Settings"),_=>Section(page)};
        if(Inner){
            var back=lay.Part("back",new(11,12,48,48),(board,box,touch)=>{
                if(touch.Over||touch.Down)board.Fill(Look.Chosen,box);
                board.Sign(Look.Back,Look.Mint,1.2f,box.X+14,box.Y+14,20);if(touch.Focus)Lay.Focus(board,box);
            },"",Role.Button,T("Назад","Back"),()=>Open("settings"));back.Hint=T("Настройки","Settings");
        }
        lay.Words("head",title.ToUpper(Tongue),Face.Dots,Inner?19:22,Inner?Look.Amber:Look.Text,Inner?59:33,36,room:Inner?220:240,smallest:14,say:title);
        if(page!="route")return;
        var (kind,ink,word)=Now switch{
            Stand.On=>('o',Look.Mint,T("Включён","On")),Stand.Busy=>('d',Look.Amber,Changing),Stand.Failed=>('x',Look.Coral,T("Ошибка","Error")),Stand.Offline=>('s',Look.Muted,T("Нет сети","No network")),
            Stand.Closed=>('s',Look.Muted,T("Нет доступа","No access")),Stand.Taken=>('d',Look.Amber,T("Занят","In use")),Stand.Silent=>('s',Look.Muted,heard?T("Нет связи","No answer"):T("Проверяем","Checking")),_=>('s',Look.Muted,T("Выключен","Off"))};
        float wide=Look.Width(word,Plain,13)+14;
        lay.Part("tag",new(275-wide,26,wide,20),(board,box,_)=>{board.Tag(kind,ink,box.X,box.Y+10);board.Text(word,Plain,13,ink,box.Right,box.Y+10,2);},word+kind,Role.Text,"VPN: "+word);
    }
    string Section(string name)=>name switch{"sub"=>T("Подписка","Subscription"),"conn"=>T("Подключение","Connection"),"look"=>T("Вид","Appearance"),"help"=>T("Помощь","Help"),"about"=>T("О приложении","About"),_=>T("Пригласить друга","Invite a friend")};
    void Sections(View view){
        var lay=new Lay(view,Pane.Bar,0);float y=High-66;string now=Inner?"settings":page;int index=0,chosen=0;
        foreach(var (name,word,icon) in new[]{("home",T("Главная","Home"),Look.Home),("chats",T("Чаты","Chats"),Look.Chats),("route",T("Маршрут","Route"),Look.Route),("settings",T("Настройки","Settings"),Look.Settings)}){
            var place=new RectangleF(10+90*index,y,90,56);bool on=name==now;if(on)chosen=index;index++;
            var part=lay.Part("nav-"+name,place,(board,box,touch)=>{
                board.Fill(on?Look.Surface:touch.Over||touch.Down?Look.Over(Look.Chosen,.55f,Look.Background):Look.Background,box);
                board.Sign(icon,on?Look.Amber:Look.Mint,1,box.X+box.Width/2-10.5f,box.Y+8.7f,21);board.Text(word,Plain,10.5f,on?Look.Amber:Look.Muted,box.X+box.Width/2,box.Y+41,1);
                if(touch.Focus)Lay.Focus(board,box);
            },on+word,Role.Button,word,()=>Open(name));
            part.Need=Look.Width(word,Plain,10.5f);part.Has=86;part.Hint=on?T("Этот раздел открыт","This section is open"):"";
        }
        Shared(lay,"nav",y,56,4,chosen);
    }
    /// <summary>The lines of neighbours in a row: two of them share one line, and the chosen one is amber on all its sides.</summary>
    static void Shared(Lay lay,string key,float y,float high,int count,int chosen)=>lay.Part(key+"-lines",new(10,y,360,high),(board,box,_)=>{
        float side=box.Width/count,hair=Board.Hair(board.Zoom)/board.Zoom;board.Edge(Look.Frame,box);for(int i=1;i<count;i++)board.Upright(Look.Frame,box.X+side*i,box.Y,box.Height);
        if(chosen>=0)board.Edge(Look.Amber,new(box.X+side*chosen,box.Y,chosen<count-1?side+hair:side,box.Height));
    },chosen.ToString());
    /// <summary>The two keys of the window. They come last, so the keyboard begins with the round button.</summary>
    void WindowKeys(View view){
        var lay=new Lay(view,Pane.Bar,0);float x=simple?281:285,y=simple?21:11,wide=simple?44:42;
        void Key(string key,string name,string code,float left,bool shut,Action press)=>lay.Part(key,new(left,y,wide,50),(board,box,touch)=>{
            bool live=touch.Over||touch.Down;if(live)board.Fill(shut?Look.Over(Look.Coral,.16f,Look.Background):Look.Chosen,box);
            board.Sign(code,live?shut?Look.Coral:Look.Text:Look.Muted,1.2f,box.X+(box.Width-18)/2,box.Y+16,18,18);if(touch.Focus)Lay.Focus(board,box);
        },"",Role.Button,name,press);
        Key("mini",T("Свернуть","Minimise"),"M4 9H14",x,false,()=>WindowState=FormWindowState.Minimized);
        Key("quit",T("Закрыть","Close"),"M4.5 4.5L13.5 13.5M13.5 4.5L4.5 13.5",x+wide,true,Close);
    }

    // ---------- the main screen ----------

    void Home(View view,float low){
        var lay=new Lay(view,Pane.Page,0);bool closed=Now==Stand.Closed;var (title,note,more,act)=Message();
        var lines=Look.Wrap(note,Plain,12,Lay.Room);float word=more.Length>0?Look.Width(more,Plain,12)+6:0,tail=Look.Width(lines[^1],Plain,12);
        if(tail+word>Lay.Room){lines.Add("");tail=0;}
        // The whole world is so much higher than a strip of it. The words stand at the lower edge of the frame, the wheel takes the room above them.
        float grown=High<World?0:55,bottom=low-171-grown-(closed?0:114),words=bottom-36-18*lines.Count,size=Math.Min(276,words-76),first=bottom-18*lines.Count-1;
        lay.Part("",new(10,61,360,bottom-61),(board,box,_)=>{board.Fill(Look.Surface,box);board.Edge(Look.Frame,box);});
        Dial(lay,(76+words)/2,size,(size-10)/2.5f);Title(lay,title,22,first-22.7f);
        float start=190-(tail+word)/2;
        var text=lay.Part("note",new(Lay.Inner,first-9,Lay.Room,18*lines.Count),(board,box,_)=>{
            for(int i=0;i<lines.Count;i++)board.Text(lines[i],Plain,12,Look.Muted,i==lines.Count-1?start:190,box.Y+18*i+9,i==lines.Count-1?0:1);
        },note+more,Role.Text,note);text.Need=lines.Max(line=>Look.Width(line,Plain,12));text.Has=Lay.Room;
        if(act is not null)lay.Link("why",more,12,start+tail+(tail>0?6:3),first+18*(lines.Count-1),act);
        Corner(lay,80);if(!closed)Tiles(lay,bottom+8);Map(lay,low-163-grown,98+grown);
        view.Page=new(0,61,Wide,High-65-61);view.PageHeight=low-65-61;
    }
    void Title(Lay lay,string title,float size,float middle){
        string text=title.ToUpper(Tongue);float wide=Look.Width(text,Face.Dots,size);if(wide>Lay.Room)size*=Lay.Room/wide;
        var part=lay.Part("title",new(Lay.Inner,middle-size*.7f,Lay.Room,size*1.4f),(board,box,_)=>board.Text(text,Face.Dots,size,Ink,190,box.Y+size*.7f,1),text+size+inkTo.ToArgb(),Role.Text,title);
        part.Live=true;part.Need=Look.Width(text,Face.Dots,size);part.Has=Lay.Room+1;
    }
    /// <summary>The round button. Its sections show the load of the server, its words say what a press does.</summary>
    void Dial(Lay lay,float middle,float size,float r){
        var stand=Now;bool on=stand==Stand.On,turning=stand==Stand.Busy,easy=simple,phrase=stand==Stand.Closed;
        var (first,second)=stand switch{
            Stand.On=>("ON",T("Отключить","Disconnect")),Stand.Failed=>("OFF",easy?T("Повторить","Try again"):T("Повторить","Try again")),Stand.Offline=>("OFF",T("Нет сети","No network")),
            Stand.Closed=>(T("Получить","Get"),T("доступ","access")),Stand.Taken=>("ON",T("Занят","In use")),Stand.Silent=>("…",heard?T("Нет связи","No answer"):T("Проверяем","Checking")),
            Stand.Busy=>("…",easy?!switching&&!leaving&&CanTurn?T("Отменить","Cancel"):T("Подождите","Wait"):leaving||switching?T("Отключаем","Stopping"):T("Подключаем","Connecting")),_=>("OFF",T("Подключить","Connect"))};
        if(easy&&!phrase)(first,second)=(second,"");
        first=first.ToUpper(Tongue);second=second.ToUpper(Tongue);
        var sign=stand switch{Stand.On or Stand.Taken=>WheelSign.Closed,Stand.Failed=>WheelSign.Cross,Stand.Offline=>WheelSign.NoNetwork,Stand.Silent when heard=>WheelSign.Cross,_=>WheelSign.Open};
        var (_,share,color)=Percent(Burden);int lit=stand is Stand.Off or Stand.Busy or Stand.On or Stand.Failed?Wheel.Lit(share*100):0;
        string action=stand switch{
            Stand.On=>T("Отключить","Disconnect"),Stand.Busy=>!switching&&!leaving&&CanTurn?T("Отменить подключение","Cancel connection"):T("Подождите","Wait"),Stand.Failed=>T("Попробовать снова","Try again"),
            Stand.Closed=>T("Получить доступ","Get access"),Stand.Taken=>T("VPN занят","VPN is in use"),Stand.Silent=>T("Проверить ещё раз","Check again"),_=>T("Подключить","Connect")};
        var part=lay.Part("dial",new(190-size/2,middle-size/2,size,size),(board,box,touch)=>
            Wheel.Paint(board,wheel,box.X+box.Width/2,box.Y+box.Height/2,r,easy,Ink,on,turning,lit,color,stand==Stand.Offline?0:touch.Down?1:touch.Over?.75f:.383f,touch.Down||touch.Focus,sign,first,second,phrase),
            string.Join('|',stand,first,second,lit,color.ToArgb(),inkTo.ToArgb()),Role.Button,action,async()=>await Turn());
        part.Round=true;part.Enabled=stand!=Stand.Taken;part.Hint=Message().title;
    }
    /// <summary>The line under the header, the same in both modes: the load of the server and the switch of the modes.</summary>
    void Corner(Lay lay,float middle){
        if(Now!=Stand.Closed){
            string name=T("Нагрузка","Load");var (value,_,ink)=Percent(Now==Stand.Offline?null:Burden);float wide=Look.Width(name,Plain,12)+3;
            lay.Part("load",new(23,middle-10,wide+Look.Width(value,Plain,12),20),(board,box,_)=>{board.Text(name,Plain,12,Look.Muted,box.X,box.Y+10);board.Text(value,Plain,12,ink,box.X+wide,box.Y+10);},
                name+value+ink.ToArgb(),Role.Text,T("Нагрузка сервера: ","Server load: ")+(value=="—"?T("нет данных","no data"):value.Replace("≈",T("примерно ","about "))));
        }
        string mode=T("Простой режим","Simple mode");float left=310-Look.Width(mode,Plain,12)-12,knob=Knob("flip",simple);
        var part=lay.Part("flip",new(left,middle-18,369-left,48),(board,box,touch)=>{
            float line=box.Y+18;board.Text(mode,Plain,12,touch.Over||touch.Down?Look.Text:Look.Muted,310,line,2);board.Switch(319,line,38,Knob("flip",simple));if(touch.Focus)Lay.Focus(board,new(box.X+4,line-14,box.Width-6,28));
        },mode+knob,Role.Switch,mode,()=>Slide("flip",!simple,()=>Simplify(!simple)));part.On=simple;
    }
    /// <summary>The readings on the left, the server and the protocol on the right.</summary>
    void Tiles(Lay lay,float y){
        lay.Part("",new(10,y,360,106),(board,box,_)=>{board.Fill(Look.Surface,box);board.Edge(Look.Frame,box);});
        void Cell(string key,string name,string value,float x,float room){
            float letters=14,wide=Look.Width(value,Plain,letters);if(wide>room){letters=Math.Max(11,letters*room/wide);wide=Look.Width(value,Plain,letters);}
            var part=lay.Part(key,new(x,y+7,room,42),(board,box,_)=>{board.Text(name,Plain,10.5f,Look.Muted,box.X,box.Y+9.4f);board.Text(value,Plain,letters,Look.Mint,box.X,box.Y+28.8f);},name+value,Role.Text,name+": "+(value=="—"?T("нет данных","no data"):value));
            part.Need=wide;part.Has=room;
        }
        Cell("net",T("Сеть","Network"),signal.Kind switch{Signal.Net.None=>T("Нет сети","None"),Signal.Net.Wifi=>"Wi-Fi",Signal.Net.Cable=>T("Кабель","Cable"),Signal.Net.Mobile=>T("Мобильная","Mobile"),_=>"—"},23,64);
        Cell("signal",T("Сигнал","Signal"),signal.Strength is int level?Dbm(level,ru):"—",99.7f,82);
        string flow=T("Трафик","Traffic"),rate=signal.Down is float down&&!signal.Offline?Speed(down+signal.Up):"—";var past=signal.History.ToArray();
        var traffic=lay.Part("traffic",new(23,y+60,155,40),(board,box,_)=>{
            board.Text(flow,Plain,10.5f,Look.Muted,box.X,box.Y+8.5f);board.Text(rate,Plain,12,Look.Text,box.Right,box.Y+7.5f,2);Graph(board,new(box.X,box.Y+21.5f,155,18),past);
        },rate+past.Sum()+past.Length,Role.Text,flow+": "+(rate=="—"?T("нет данных","no data"):rate));traffic.Need=Look.Width(flow,Plain,10.5f)+Look.Width(rate,Plain,12)+6;traffic.Has=155;
        lay.Part("",new(11,y+53,358,1),(board,box,_)=>board.Across(Look.Line,box.X,box.Y,box.Width));lay.Part("",new(190,y+1,1,104),(board,box,_)=>board.Upright(Look.Line,box.X,box.Y,box.Height));
        void Tile(string key,string name,string value,float top,Choice choice,bool hot,string cover){
            float letters=14,wide=Look.Width(value,Plain,letters);const float room=136;if(wide>room){letters=Math.Max(11,letters*room/wide);wide=Look.Width(value,Plain,letters);}
            bool enabled=choice.Enabled;Color Dim(Color ink)=>enabled?ink:Look.Thin(ink,.45f);
            var part=lay.Part(key,new(191,top,178,51.5f),(board,box,touch)=>{
                if(touch.Over||touch.Down)board.Fill(Look.Over(Look.Chosen,touch.Down?.8f:.55f,Look.Surface),box);
                board.Text(name,Plain,10.5f,Dim(hot?Look.Amber:Look.Muted),203,box.Y+(key=="pick-server"?15.4f:14.5f));board.Text(value,Plain,letters,Dim(Look.Mint),203,box.Y+(key=="pick-server"?34.8f:34.3f));
                board.Sign(Look.Down,Dim(Look.Mint),1.2f,345,box.Y+18,16);if(hot)board.Edge(Look.Amber,new(190,box.Y-1,180,53));if(touch.Focus)Lay.Focus(board,box);
            },name+value+hot,Role.Button,name+": "+value,()=>Cover(cover));
            part.Enabled=enabled;part.Hint=T("Выбрать другой","Choose another");part.Need=wide;part.Has=room;
        }
        Tile("pick-server",T("Сервер","Server"),ServerName,y+1,country,false,"server");
        bool other=Now==Stand.Failed;Tile("pick-mode",other?T("Смените протокол","Try another"):T("Протокол","Protocol"),TransportChoice.Name(Selected),y+54,mode,other,"mode");
    }
    /// <summary>Received and sent together for the last minute; the highest point is the top of the scale.</summary>
    static void Graph(Board board,RectangleF box,float[] past){
        using(var thin=new Pen(Look.Frame,.5f*board.Zoom))foreach(float part in new[]{0f,.5f,1})board.Graphics.DrawLine(thin,box.X*board.Zoom,(box.Y+.5f+part*(box.Height-1))*board.Zoom,box.Right*board.Zoom,(box.Y+.5f+part*(box.Height-1))*board.Zoom);
        // Less than a few kilobytes a second is rest, not a wave.
        float most=Math.Max(8,past.Length>0?past.Max():0),floor=box.Bottom-.5f,step=box.Width/(Signal.Past-1);using var line=new Pen(Look.Mint,.8f*board.Zoom){LineJoin=System.Drawing.Drawing2D.LineJoin.Round};
        if(past.Length<2){board.Graphics.DrawLine(line,box.X*board.Zoom,floor*board.Zoom,box.Right*board.Zoom,floor*board.Zoom);return;}
        float left=box.Right-(past.Length-1)*step;if(past.Length<Signal.Past)board.Graphics.DrawLine(line,box.X*board.Zoom,floor*board.Zoom,left*board.Zoom,floor*board.Zoom);
        board.Graphics.DrawLines(line,past.Select((value,i)=>new PointF((left+i*step)*board.Zoom,(floor-value/most*(box.Height-3))*board.Zoom)).ToArray());
    }
    void Map(Lay lay,float y,float high){
        var sign=Way;var city=City;var part=lay.Part("map",new(10,y,360,high),(board,box,touch)=>{
            map.Paint(board,new(box.X+1,box.Y+1,box.Width-2,box.Height-2),sign,city,here,Ink,MarchNow,WaveNow,touch.Over||touch.Down);board.Edge(Look.Frame,box);if(touch.Focus)Lay.Focus(board,box);
        },string.Join('|',sign,city is null,here is null,inkTo.ToArgb()),Role.Button,T("Карта. ","Map. ")+Sight,()=>Open("route"));part.Hint=T("Открыть «Маршрут»","Open Route");
    }

    // ---------- the simple mode ----------

    void Easy(View view,float low){
        var lay=new Lay(view,Pane.Page,0);bool closed=Now==Stand.Closed;var (title,hint)=Easier();float letters=19.5f;var lines=Look.Wrap(hint,Plain,letters,Lay.Room);
        // There is room for four lines of large letters. A longer message is written in smaller ones and stays whole.
        while(lines.Count*letters>80&&letters>13){letters-=1.5f;lines=Look.Wrap(hint,Plain,letters,Lay.Room);}
        float step=letters*1.32f,size=Math.Clamp(low-(closed?330:385),200,340),words=Math.Max(134,52.28f+step*lines.Count),top=(130+low-(closed?29:100)-size-words)/2;
        lay.Part("",new(10,81,360,low-(closed?10:81)-81),(board,box,_)=>{board.Fill(Look.Surface,box);board.Edge(Look.Frame,box);});
        Dial(lay,top+size/2,size,Math.Min(107,(size-8)/2.5f));Title(lay,title,33,top+size+8+19.14f);
        lay.Lines("note",hint,Plain,letters,step,Look.Text,Lay.Inner,top+size+52.28f,Lay.Room,1);Corner(lay,100);
        view.Page=new(0,81,Wide,High-(closed?9:81)-81);view.PageHeight=low-(closed?9:81)-81;if(closed)return;
        var fields=new Lay(view,Pane.Field,0);float y=High-82;
        void Field(string key,string name,string value,float x,Choice choice,string list){
            float large=19,wide=Look.Width(value,Face.Medium,large);const float room=134.5f;if(wide>room){large=Math.Max(12,large*room/wide);wide=Look.Width(value,Face.Medium,large);}
            bool open=sheet==list,enabled=choice.Enabled;Color Dim(Color ink)=>enabled?ink:Look.Thin(ink,.45f);
            var part=fields.Part(key,new(x,y,180,72),(board,box,touch)=>{
                board.Fill(touch.Over||touch.Down?Look.Over(Look.Chosen,.55f,Look.Surface):Look.Surface,box);
                board.Text(name,Plain,16,Dim(Look.Muted),box.X+13,box.Y+23.65f);board.Text(value,Face.Medium,large,Dim(Look.Mint),box.X+13,box.Y+46.35f);
                board.Sign(open?Look.Up:Look.Down,Dim(Look.Mint),1.8f,box.Right-29,box.Y+26,20);if(touch.Focus)Lay.Focus(board,box);
            },name+value+open,Role.Button,(list=="server"?T("Сервер","Server"):name)+": "+value,()=>{if(open)Uncover();else Cover(list);});
            part.Enabled=enabled;part.Hint=open?T("Закрыть список","Close the list"):T("Выбрать другой","Choose another");part.Need=wide;part.Has=room;
        }
        Field("pick-server",country.Fixed is null&&Country=="nl"?T("Нидерланды","Netherlands"):T("Сервер","Server"),ServerName,10,country,"server");
        Field("pick-mode",T("Протокол","Protocol"),TransportChoice.Name(Selected),190,mode,"mode");
        Shared(fields,"pick",y,72,2,sheet=="server"?0:sheet=="mode"?1:-1);
    }
    /// <summary>A list over its field, with large letters.</summary>
    void Drop(View view){
        var lay=new Lay(view,Pane.Sheet,0);int from=view.Parts.Count;lay.Y=1;bool first=true;
        void Item(string key,string name,string note,Choice choice,int index){
            const float x=66,room=289;var title=Look.Wrap(name,Face.Medium,22,room);var more=note.Length==0?new List<string>():Look.Wrap(note,Plain,16,room);
            float words=title.Count*28.6f+more.Count*20.8f,high=Math.Max(70,16+words);bool on=choice.SelectedIndex==index,line=!first;first=false;
            var part=lay.Part(key,new(11,lay.Y,358,high),(board,box,touch)=>{
                board.Fill(on?Look.Chosen:touch.Over||touch.Down?Look.Over(Look.Chosen,touch.Down?.8f:.55f,Look.Surface):Look.Surface,box);if(line)board.Across(Look.Line,box.X,box.Y,box.Width);
                float middle=box.Y+box.Height/2,top=middle-words/2;board.Lamp(25,middle,26,on);board.Lines(title,Face.Medium,22,28.6f,Look.Text,x,top);board.Lines(more,Plain,16,20.8f,Look.Muted,x,top+title.Count*28.6f);
                if(touch.Focus)Lay.Focus(board,box);
            },name+note,Role.Radio,name,async()=>await Choose(choice,index));
            part.Hint=note;part.On=on;part.Need=Math.Max(title.Max(one=>Look.Width(one,Face.Medium,22)),more.Count==0?0:more.Max(one=>Look.Width(one,Plain,16)));part.Has=room;lay.Y+=high;
        }
        if(sheet=="server")for(int i=0;i<country.Items.Count;i++){string target=(string)country.Items[i];Item("server-"+target,Bare(target,ru),Where(target),country,i);}
        else foreach(int i in Order)Item("mode-"+modes[i],TransportChoice.Name(modes[i]),About(modes[i]),mode,i);
        Settle(view,from,lay.Y+1,High-81,.72f,Look.Amber);
    }

    // ---------- the lists ----------

    /// <summary>The usual protocol stands first. The positions in the list itself stay as they have always been.</summary>
    IEnumerable<int> Order=>Enumerable.Range(0,modes.Count).OrderBy(index=>modes[index]=="awg"?-1:index);
    string About(string key)=>key switch{
        "awg"=>T("Быстрый, для обычных сетей","Fast, for ordinary networks"),"tcp"=>T("Если сеть не пропускает AWG","If the network blocks AWG"),"http2"=>T("Выглядит как обычный сайт","Looks like an ordinary website"),
        "http3"=>T("Быстрее HTTP/2, но не в каждой сети","Faster than HTTP/2, but not on every network"),_=>T("Запасной путь, медленнее остальных","Backup path, slower than the rest")};
    void Servers(Lay lay,float high,float strokes,bool noted){
        if(country.Fixed is string only){
            lay.Row(new(){Key="server-fixed",Title=only,Note=T("Выбирать сервер для этого протокола не нужно","This protocol needs no choice of a server"),Lamp=true,On=true,High=high,Role=Role.Text});return;
        }
        for(int i=0;i<country.Items.Count;i++){
            int index=i;string target=(string)country.Items[i];var (value,part,ink)=Percent(signal.Offline?null:LoadOf(target));bool hot=ink==Look.Hot;
            lay.Row(new(){Key="server-"+target,Title=Listed(target),Lamp=true,Role=Role.Radio,On=country.SelectedIndex==i,Enabled=country.Enabled,High=high,
                Note=!noted?"":value=="—"?T("нет данных о нагрузке","no data about the load"):T("нагрузка ","load ")+value,NoteInk=hot?Look.Hot:Look.Muted,Hint=T("нагрузка: ","load: ")+(value=="—"?T("нет данных","no data"):value),
                SideWidth=noted?strokes:strokes+43,SideGap=8,SideMark=value+part,Side=(board,x,middle)=>{board.Strokes(x,middle-3.5f,strokes,7,20,part,ink==Look.Muted?Look.Load:ink);if(!noted)board.Text(value,Plain,12,hot?Look.Hot:Look.Muted,Lay.Edge,middle,2);},
                Press=async()=>await Choose(country,index)});
        }
    }

    // ---------- the route ----------

    void Route(View view,float low){
        var lay=new Lay(view,Pane.Page,0);float high=low-396;
        lay.Part("globe",new(10,61,360,high),(board,box,_)=>{globe.Paint(board,new(box.X+1,box.Y+1,box.Width-2,box.Height-2),Ink,MarchNow,WaveNow);board.Edge(Look.Frame,box);},
            string.Join('|',Way,ServerName,here is null,inkTo.ToArgb()),Role.Text,T("Глобус. ","Globe. ")+Sight);
        lay.Y=61+high+8;Strip(lay);lay.Open();
        lay.Row(new(){Key="place",Title=here is null?T("Показать моё место","Show my place"):T("Приблизительное место","Approximate place"),Icon=Look.Place,IconSize=20,IconInk=here is null?Look.Amber:Look.Mint,High=52.4f,Role=Role.Button,
            Note=here is not null?T("Не сохраняется и никуда не отправляется","Never saved and never sent"):placing?T("Спрашиваем Windows…","Asking Windows…"):placeAnswer==Place.Answer.Denied?T("Windows не разрешила. Нажмите, чтобы открыть её настройки","Windows did not allow it. Click to open its settings"):
                placeAnswer==Place.Answer.Unknown?T("Windows не знает, где этот компьютер","Windows does not know where this computer is"):T("Windows спросит разрешение","Windows will ask for permission"),
            NoteInk=here is null&&placeAnswer!=Place.Answer.Found&&!placing?Look.Amber:Look.Muted,Press=async()=>await FlipPlace()});
        Servers(lay,50,60,false);lay.Rule();
        var stand=Now;var (text,press)=stand switch{
            Stand.On=>(T("Отключить","Disconnect"),(Action)(async()=>await Turn())),Stand.Offline=>(T("Настройки сети","Network settings"),()=>Visit("ms-settings:network-status")),Stand.Busy=>(CanTurn&&!leaving?T("Отменить","Cancel"):T("Подождите","Wait"),async()=>await Turn()),
            Stand.Failed=>(T("Попробовать снова","Try again"),async()=>await Turn()),Stand.Closed=>(T("Получить доступ","Get access"),async()=>await Turn()),Stand.Taken=>(T("VPN занят","VPN is in use"),()=>{}),
            Stand.Silent=>(T("Проверить ещё раз","Check again"),async()=>await Turn()),_=>(T("Подключить","Connect"),async()=>await Turn())};
        lay.Key("turn",text,stand==Stand.On?Tone.Mint:Tone.Amber,press,stand!=Stand.Taken&&(stand!=Stand.Busy||CanTurn),10,12);lay.Close();
        Details(lay);
        view.Page=new(0,61,Wide,High-65-61);view.PageHeight=lay.Y-61;
    }
    void Details(Lay lay){
        lay.Open();lay.Heading(T("Подробности соединения","Connection details"));
        void Fact(string key,string name,string value,Color? ink=null,float side=0,Action<Board,float,float>? draw=null,string mark="")=>lay.Row(new(){Key=key,Title=name,Note=value,NoteInk=ink??Look.Muted,High=53.4f,Role=Role.Text,SideWidth=side,Side=draw,SideMark=mark});
        Fact("fact-mode",T("Протокол сейчас","Protocol in use"),Now switch{Stand.On=>Running,Stand.Busy=>Changing+": "+Running,_=>T("VPN выключен","The VPN is off")});
        Fact("fact-net",T("Сеть","Network"),signal.Kind switch{
            Signal.Net.None=>T("Нет сети","No network"),Signal.Net.Wifi=>signal.Strength is int level?T("Wi-Fi, сигнал ","Wi-Fi, signal ")+Dbm(level,ru):"Wi-Fi",
            Signal.Net.Cable=>T("Кабель","Cable"),Signal.Net.Mobile=>T("Мобильная сеть","Mobile network"),_=>T("Нет данных","No data")},signal.Offline?Look.Coral:null);
        var load=Burden;string unit=T(" Мбит/с"," Mbit/s");
        Fact("fact-load",T("Нагрузка сервера","Server load"),load is null||signal.Offline?T("Нет данных","No data"):T("Процессор ","Processor ")+Math.Round(load.Cpu)+"%. "+T("Приём ","In ")+Number(load.Rx)+T(", отдача ",", out ")+Number(load.Tx)+unit+
            (load.Estimated?T(". Оценка по каналу 200",". Estimated for a 200")+unit+T(" на отдачу"," uplink"):""));
        var past=signal.History.ToArray();
        Fact("fact-flow",signal.Tunnel?T("Трафик через VPN","Traffic through the VPN"):T("Трафик сети","Network traffic"),signal.Down is float down&&!signal.Offline?T("Приём ","In ")+Speed(down)+T(", отдача ",", out ")+Speed(signal.Up):T("Нет данных","No data"),
            null,112,(board,x,middle)=>Graph(board,new(x,middle-14,112,28),past),past.Sum().ToString(CultureInfo.InvariantCulture)+past.Length);
        if(signal.Battery is int charge)Fact("fact-power",T("Батарея","Battery"),charge+"%");
        lay.Rule();lay.Text(T("Глобус можно вращать мышью, двойной щелчок вернёт к серверу. Линия не показывает настоящий путь данных, точка сервера стоит в центре города.",
            "Turn the globe with the mouse, a double click returns to the server. The line does not show the real path of your data, the server mark stands in the city centre."),11,13,12,Look.Muted);
        lay.Close();
    }

    // ---------- chats and settings ----------

    /// <summary>What the service has answered, on every page that has no other place for it.</summary>
    void Strip(Lay lay){if(detail.Length==0)return;lay.Open(Look.Amber);lay.Text(detail,11,12,key:"note");lay.Close();}
    void Chats(Lay lay){
        lay.Open();lay.Words("",T("Чатов здесь пока нет","No chats here yet"),Plain,18,Look.Mint,24,lay.Y+29);
        lay.Y+=55;lay.Y+=21*lay.Lines("",T("Переписка работает в приложении для Android. Версия для Windows в разработке.","Messages work in the Android app. The Windows version is in progress."),Plain,15,21,Look.Text,24,lay.Y,332)+19;lay.Close();
    }
    void Settings(Lay lay){
        float y=lay.Y;string name=T("Пригласить друга","Invite a friend"),note=T("QR-код и ссылка","QR code and link");
        var invite=lay.Part("open-invite",new(10,y,360,66),(board,box,touch)=>{
            board.Fill(touch.Over||touch.Down?Look.Over(Look.Chosen,touch.Down?.8f:.55f,Look.Surface):Look.Surface,box);board.Edge(Look.Amber,box);
            var state=board.Graphics.Save();board.Graphics.TranslateTransform(40*6/102f*board.Zoom,40*6/102f*board.Zoom);board.Solid(SmallCode,Look.Amber,25,box.Y+13,40,102);board.Sign(SmallCodeFrame,Look.Amber,1,25,box.Y+13,40,102);board.Graphics.Restore(state);
            board.Text(name,Plain,14.5f,Look.Amber,79,box.Y+24);board.Text(note,Plain,12,Look.Muted,79,box.Y+42.3f);board.Sign(Look.Next,Look.Mint,1.2f,339,box.Y+25,16);if(touch.Focus)Lay.Focus(board,box);
        },name,Role.Button,name,()=>Open("invite"));invite.Hint=note;lay.Y=y+66+Lay.Gap;
        lay.Open();
        void Line(string key,string icon,string value,Color? ink=null)=>lay.Row(new(){Key="open-"+key,Title=Section(key),Note=value,NoteInk=ink??Look.Muted,Icon=icon,Arrow=true,High=62,Role=Role.Button,Press=()=>Open(key)});
        var (word,shade,_,_)=Access();Line("sub",Look.Access,word,shade==Look.Muted?null:shade);
        Line("conn",Look.Connection,T("Через VPN: весь компьютер","Through VPN: the whole computer"));
        Line("look",Look.View,T("Расширенный, русский, ","Full, English, ")+(motion?T("с анимацией","animation on"):T("без анимации","no animation")));
        Line("help",Look.Help,device is {Length:>8} number?T("Номер ","Number ")+number[..8]:T("Поддержка","Support"));
        Line("about",Look.About,availableUpdate is null?T("Версия ","Version ")+Version:T("Есть версия ","New version ")+availableUpdate.Version,availableUpdate is null?null:Look.Amber);
        lay.Close();
    }
    /// <summary>What the program knows about the access: a word, its colour, a large line and what follows from it. The end date is not known to it.</summary>
    (string word,Color ink,string large,string note) Access(){
        string date=T("До какого числа, программа не знает: это подскажет поддержка.","The program does not know the end date: support can tell it.");
        if(state is "unknown" or "other-user")return (T("Нет данных","No data"),Look.Muted,T("Пока неизвестно","Not known yet"),T("Служба Tact VPN ещё не ответила.","The Tact VPN service has not answered yet."));
        if(friendsReady)return (T("Доступ открыт","Access is open"),Look.Mint,T("VPN доступен","VPN is available"),date);
        if(Available||tcpReady||awgReady||http2Ready||http3Ready)return (T("Доступ по профилю","Access by profile"),Look.Mint,T("VPN доступен","VPN is available"),date);
        return (T("Нет доступа","No access"),Look.Amber,T("Нужно приглашение","Invitation needed"),T("Откройте ссылку, которую вам прислали, или вставьте её ниже.","Open the link you were sent or paste it below."));
    }
    void Subscription(Lay lay){
        var (word,ink,large,note)=Access();bool open=ink==Look.Mint;lay.Open(open||ink==Look.Muted?null:Look.Amber);lay.Y+=14;float middle=lay.Y+9.4f;
        lay.Part("",new(Lay.Inner,middle-10,200,20),(board,box,_)=>{board.Tag(open?'o':ink==Look.Muted?'s':'d',ink,box.X,box.Y+10);board.Text(word,Plain,13,ink,box.X+14,box.Y+10);},word,Role.Text,word);
        lay.Y+=18.85f+4;lay.Words("",large,Face.Light,25,Look.Text,Lay.Inner,lay.Y+15.6f);lay.Y+=31.25f;
        lay.Text((renewed is DateTime at&&open?Checked(at)+" ":"")+note,8,14,13,Look.Muted);
        lay.Key("renew",T("Проверить сейчас","Check now"),Tone.Plain,async()=>await RenewAccess(),!busy&&Idle,0,friendsReady&&!Idle?6:14);
        if(friendsReady&&state=="on")lay.Text(T("Проверить можно, когда VPN выключен.","It can be checked while the VPN is off."),2,13,12,Look.Muted);
        lay.Close();
        lay.Open();lay.Heading(T("Если доступ закончился","If access has ended"));lay.Text(T("Напишите в поддержку или тому, кто вас пригласил.","Write to support or to the person who invited you."));
        lay.Row(new(){Key="write",Title=T("Написать в поддержку","Write to support"),Note=T("Откроется Telegram, бот @connectfamily_bot","Opens Telegram, @connectfamily_bot"),Arrow=true,Role=Role.Button,Press=()=>Visit(Support)});lay.Close();
        lay.Open();lay.Heading(T("Новое приглашение","New invitation"));lay.Text(EnterText);LinkField(lay);
        lay.Key("enroll",T("Активировать доступ","Activate access"),Tone.Plain,async()=>await Enroll(),!busy,10,14);lay.Close();
    }
    string EnterText=>T("Откройте ссылку приглашения и нажмите «Открыть приложение». Или вставьте ссылку сюда.","Open the invitation link and choose “Open app”. Or paste the link here.");
    void LinkField(Lay lay){
        lay.Field(new(Lay.Inner,lay.Y,Lay.Room,48),(board,box,_)=>{
            board.Fill(Look.Background,box);board.Edge(field.Focused?Look.Mint:Look.Frame,box);
            // While the field itself is hidden behind the edge of the page or a sheet, its text is still seen.
            if(!field.Visible)board.Text(field.TextLength>0?Look.Wrap(field.Text,Plain,14,box.Width-28)[0]:field.Hint,Plain,14,field.TextLength>0?Look.Text:Look.Muted,box.X+14,box.Y+24);
        });
        lay.Y+=48;lay.Text(enterNote,8,0,12,busy?Look.Muted:Look.Coral,"link-note");
    }
    void Connection(Lay lay){
        lay.Open();lay.Heading(T("Что идёт через VPN","What goes through the VPN"));
        lay.Row(new(){Key="whole",Title=T("Весь компьютер","The whole computer"),Note=T("Все приложения работают через VPN","All apps work through the VPN"),Lamp=true,On=true,Role=Role.Text});lay.Close();
        lay.Open();lay.Heading(T("Профили HTTP/2 и HTTP/3","HTTP/2 and HTTP/3 profiles"));
        lay.Text(T("Профиль выдают вашему компьютеру. Передайте код устройства тому, кто вас пригласил, и добавьте файл, который он пришлёт.","A profile is issued to your computer. Give the device code to the person who invited you and add the file they send."));
        string kept=T("сохранён","stored");float wide=Look.Width(kept,Plain,12);
        foreach(var (ready,key) in new[]{(http2Ready,"http2"),(http3Ready,"http3")})if(ready)lay.Row(new(){Key="kept-"+key,Title=TransportChoice.Name(key),Hint=kept,Role=Role.Text,SideWidth=wide,Side=(board,x,middle)=>board.Text(kept,Plain,12,Look.Mint,x,middle),SideMark=kept});
        lay.Row(new(){Key="code",Title=T("Код устройства","Device code"),Note=T("Для того, кто выдаёт профиль","For the person who issues the profile"),Link=copied=="code"?T("Скопировано","Copied"):T("Скопировать","Copy"),Enabled=!busy,Role=Role.Button,Press=async()=>await CopyDeviceCode()});
        lay.Row(new(){Key="add",Title=T("Добавить профиль","Add a profile"),Note=state=="on"?T("Сначала отключите VPN","Turn the VPN off first"):T("Файл для HTTP/2 или HTTP/3","A file for HTTP/2 or HTTP/3"),Arrow=true,Enabled=!busy&&Idle,Role=Role.Button,Press=async()=>await AddProfile()});lay.Close();
    }
    void Appearance(Lay lay){
        void Pick(string key,string name,string note,bool on,Action press)=>lay.Row(new(){Key=key,Title=name,Note=note,Lamp=true,Role=Role.Radio,On=on,Press=press});
        lay.Open();lay.Heading(T("Режим приложения","App mode"));Pick("view-simple",T("Простой","Simple"),T("Одна большая кнопка и крупные слова","One large button and large words"),simple,()=>Simplify(true));
        Pick("view-full",T("Расширенный","Full"),T("Показания, карта, чаты и настройки","Readings, map, chats and settings"),!simple,()=>Simplify(false));lay.Close();
        lay.Open();lay.Heading(T("Язык","Language"));foreach(var (key,name) in new[]{("system",T("Как в Windows","Same as Windows")),("ru","Русский"),("en","English")})Pick("language-"+key,name,"",language==key,()=>Speak(key));lay.Close();
        lay.Open();lay.Heading(T("Анимация","Animation"));
        lay.Row(new(){Key="motion",Title=T("Движение после нажатия","Movement after a click"),Note=T("Три круга, потом всё останавливается","Three rounds, then everything stops"),Switch=true,Knob=Knob("motion",motion),On=motion,Role=Role.Switch,Press=()=>Slide("motion",!motion,()=>{motion=!motion;Keep("Motion",motion?"on":"off");PaintState();})});lay.Close();
    }
    void Help(Lay lay){
        lay.Open();lay.Key("write",T("Написать в поддержку","Write to support"),Tone.Go,()=>Visit(Support),true,12,0);lay.Text(T("Откроется Telegram, бот @connectfamily_bot","Opens Telegram, @connectfamily_bot"),8,12,12,Look.Muted);lay.Close();
        lay.Open();lay.Heading(T("Номер устройства","Device number"));
        string number=device is {Length:32} one?one[..8]+"…"+one[^8..]:T("Пока нет","Not yet");lay.Words("device",number,Face.Light,22,Look.Text,Lay.Inner,lay.Y+13.75f,say:device??number);lay.Y+=27.5f;
        lay.Text(T("Назовите его в переписке, чтобы поддержка нашла ваше устройство.","Give it to support so that they can find your device."),2,12,12,Look.Muted);
        lay.Key("copy-device",copied=="device"?T("Скопировано","Copied"):T("Скопировать","Copy"),Tone.Go,()=>Copy(device!,"device"),device is not null);lay.Close();
        lay.Open();
        if(last is null)lay.Row(new(){Key="last",Title=T("Последняя неудача","Last failure"),Note=T("С открытия окна не было","None since the window was opened"),Role=Role.Text});
        else lay.Row(new(){Key="last",Title=T("Последняя неудача","Last failure"),Note=(last.At is DateTime at?Clock(at):T("До открытия окна","Before the window was opened"))+". "+Short(last.Code),NoteInk=Look.Coral,Arrow=true,Role=Role.Button,Press=()=>Cover("fail")});
        lay.Close();
    }
    void About(Lay lay){
        lay.Open();float y=lay.Y;lay.Part("",new(Lay.Inner,y+16,66,66),(board,box,_)=>{board.Solid(MintPart,Look.LogoMint,box.X,box.Y,box.Width,100);board.Solid(LetterPart,Look.LogoLetter,box.X,box.Y,box.Width,100);});
        lay.Words("",  "Tact VPN",Face.Solid,25,Look.Text,107,y+40.4f);lay.Words("",T("Связь на высоких скоростях","Connectivity at high speed"),Plain,12,Look.Muted,107,y+64.7f,room:248);lay.Y=y+98;lay.Close();
        lay.Open();lay.Row(new(){Key="version",Title=T("Версия","Version"),Note=Version,Role=Role.Text});lay.Close();
        var update=availableUpdate;string number=update?.Version??"";
        var (kind,ink,title,note,action)=updating?update is null?('d',Look.Amber,T("Проверяем обновления","Checking for updates"),T("Это займёт несколько секунд.","This takes a few seconds."),T("Подождите","Wait")):
                ('d',Look.Amber,T("Скачиваем ","Downloading ")+number,T("Потом проверим подпись и откроем установщик.","The signature is checked next, then the installer opens."),T("Подождите","Wait")):
            update is not null?('d',Look.Amber,T("Есть версия ","New version ")+number,(update.Size>0?Math.Max(1,Math.Round(update.Size/1048576.0))+T(" МБ. "," MB. "):"")+T("Доступ и настройки сохранятся.","Your access and settings are kept."),T("Скачать и установить","Download and install")):
            updateChecked is DateTime at&&updateNote.Length==0?('o',Look.Mint,T("У вас последняя версия","The latest version"),Checked(at),T("Проверить обновления","Check for updates")):
            ('s',Look.Muted,T("Обновления","Updates"),T("Приложение проверит их, когда вы нажмёте.","The app checks for them when you press."),T("Проверить обновления","Check for updates"));
        lay.Open(kind=='d'?Look.Amber:null);lay.Y+=12;float line=lay.Y+9.8f;
        lay.Part("update-state",new(Lay.Inner,line-10,Lay.Room,20),(board,box,_)=>{board.Tag(kind,ink,box.X,box.Y+10);board.Text(title,Plain,14.5f,ink,box.X+14,box.Y+10);},title+kind,Role.Text,title);
        lay.Y+=19.6f;lay.Text(note,4,12,13,Look.Muted);if(updateNote.Length>0)lay.Text(updateNote,0,12,13,Look.Coral,"update-note");
        lay.Key("update",action,update is null||updating?Tone.Plain:Tone.Go,async()=>await Upgrade(),!busy,0,0);
        lay.Text(T("Личный ключ хранится на компьютере. При обычном обновлении доступ сохраняется.","Your personal key stays on this computer. Updates preserve access."),11,12,12,Look.Muted);lay.Close();
    }
    (string link,bool[,] cells)? drawn;
    void Invitation(Lay lay){
        lay.Open();lay.Text(T("Покажите код другу: откроется страница, где можно скачать приложение.","Show this code to a friend: it opens the page where they can download the app."),13,16);
        if(link.Length>0){
            if(drawn?.link!=link)drawn=(link,QrCode.Draw(link));
            var cells=drawn!.Value.cells;lay.Part("picture",new(74,lay.Y,232,232),(board,box,_)=>{
                board.Fill(Look.Text,box);float side=198f/QrCode.Size,left=box.X+17,top=box.Y+17;
                for(int row=0;row<QrCode.Size;row++)for(int column=0;column<QrCode.Size;column++){
                    // Neighbours in a row are painted as one piece.
                    int end=column;while(end<QrCode.Size&&cells[row,end])end++;
                    if(end>column){board.Fill(Look.Background,RectangleF.FromLTRB(left+column*side,top+row*side,left+end*side,top+(row+1)*side));column=end;}
                }
            },link,Role.Text,T("QR-код со ссылкой-приглашением","QR code with the invitation link"));lay.Y+=232+16;
            lay.Key("copy-link",copied=="link"?T("Скопировано","Copied"):T("Скопировать ссылку","Copy link"),Tone.Go,()=>Copy(link,"link"),true,0,16);
        }else if(linkPending)lay.Text(T("Готовим ссылку…","Preparing the link…"),40,60,13,Look.Muted,"link-state",1);
        else{lay.Text(linkNote,0,14,13,Look.Coral,"link-state");lay.Key("again",T("Повторить","Try again"),Tone.Go,async()=>await Share(),true,0,16);}
        lay.Close();
    }

    // ---------- sheets ----------

    void Sheet(View view){
        if(simple&&sheet is "server" or "mode"){Drop(view);return;}
        var lay=new Lay(view,Pane.Sheet,0);int from=view.Parts.Count;
        var (title,lead)=sheet switch{
            "server"=>(T("Сервер","Server"),country.Fixed is null?T("Если VPN включён, он переподключится сам.","If the VPN is on, it reconnects by itself."):""),"mode"=>(T("Протокол подключения","Connection protocol"),T("Обычно хватает AWG 3.1.","AWG 3.1 is usually enough.")),
            "fail"=>(T("Последняя неудача","Last failure"),last?.At is DateTime at?Clock(at):T("До открытия окна","Before the window was opened")),"quit"=>(T("Закрыть окно?","Close the window?"),""),_=>(T("Приглашение","Invitation"),"")};
        lay.Words("cover-title",title,Plain,17,Look.Amber,Lay.Inner,26.5f,room:280);if(lead.Length>0)lay.Words("cover-lead",lead,Plain,12,Look.Muted,Lay.Inner,48.6f,room:280);
        lay.Y=lead.Length>0?67.35f:57;
        switch(sheet){
            case "server":lay.Rule();Servers(lay,62,78,true);lay.Rule();break;
            case "mode":
                lay.Rule();foreach(int i in Order){int index=i;lay.Row(new(){Key="mode-"+modes[i],Title=TransportChoice.Name(modes[i]),Note=About(modes[i]),Lamp=true,Role=Role.Radio,On=mode.SelectedIndex==i,Enabled=mode.Enabled,High=60,Press=async()=>await Choose(mode,index)});}
                lay.Rule();break;
            case "fail" when last is not null:
                Line(lay,T("Сервер","Server"),Dialled(last));Line(lay,T("Протокол","Protocol"),TransportChoice.Name(last.Protocol));Line(lay,T("Причина","Reason"),Reason(last));
                Line(lay,T("Код ошибки","Error code"),(last.Code??"unknown")+(last.Detail is {Length:>0} more?" · "+more:""));
                lay.Key("other",T("Попробовать другой протокол","Try another protocol"),Tone.Go,()=>Cover("mode"),mode.Enabled&&!simple,16,0);break;
            case "quit":
                lay.Text(T("VPN продолжит работать. Чтобы отключить его, снова откройте Tact VPN.","The VPN keeps working. To turn it off, open Tact VPN again."),0,0);
                lay.Key("quit-yes",T("Закрыть окно","Close the window"),Tone.Go,()=>{confirmed=true;Close();},true,16,10);lay.Key("quit-no",T("Остаться","Stay"),Tone.Plain,Uncover,true,0,0);break;
            case "enter":lay.Text(EnterText,0,14);LinkField(lay);lay.Key("enroll",T("Активировать доступ","Activate access"),Tone.Go,async()=>await Enroll(),!busy,16,0);break;
        }
        lay.Part("leave",new(317,7,48,48),(board,box,touch)=>{if(touch.Over||touch.Down)board.Fill(Look.Chosen,box);board.Sign(Look.Close,touch.Over?Look.Text:Look.Muted,1.2f,box.X+14,box.Y+14,20);if(touch.Focus)Lay.Focus(board,box);},"",Role.Button,T("Закрыть","Close"),Uncover);
        Settle(view,from,lay.Y+17,High-10,.8f,Look.Frame);
    }
    static void Line(Lay lay,string name,string value){
        float y=lay.Y,wide=Look.Width(name,Plain,13);lay.Part("",new(Lay.Inner,y,Lay.Room,1),(board,box,_)=>board.Across(Look.Line,box.X,box.Y,box.Width));lay.Words("",name,Plain,13,Look.Muted,Lay.Inner,y+19.4f);
        lay.Y+=19+18.85f*lay.Lines("",value,Plain,13,18.85f,Look.Text,Lay.Inner+wide+14,y+10,Lay.Room-wide-14,2);
    }
    /// <summary>A sheet is laid out from the top. Then it moves down until its lower edge stands at this height; a sheet that is too high scrolls.</summary>
    void Settle(View view,int from,float high,float bottom,float veil,Color side){
        float top=Math.Max(10,bottom-high);
        view.Parts.Insert(from,new Part{Key="cover",Pane=Pane.Sheet,Box=new(10,0,360,high),Draw=(board,box,_)=>{board.Fill(Look.Surface,box);board.Edge(side,box);board.Across(Look.Amber,box.X,box.Y,box.Width);}});
        for(int i=from;i<view.Parts.Count;i++)view.Parts[i].Box.Offset(0,top);
        view.Sheet=new(10,top,360,bottom-top);view.SheetHeight=high;view.Veil=veil;view.Leave=Uncover;
    }
}
