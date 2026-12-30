using System.Drawing.Imaging;
using Microsoft.Win32;
namespace FamilyConnect;

/// <summary>
/// The window checks itself: /layout-test and /startup-layout-test run this part where the program has been built. The answers of the service are made
/// up here. Nobody is asked, nothing is sent, and the settings of the user are neither read nor written.
/// </summary>
internal sealed partial class MainForm
{
    const string InviteSite="https://185.251.89.19:8443/invite/#";
    // The three-server list of the shared vectors (tests/vectors/server-list-v1.json), signed with the anchor of the vectors: the two built-in servers and Frankfurt.
    const string SampleAnchor="A6EHv/POEL4dcN0Y50vAmWfk1jCbpQ1fHdyGZBJVMbg=",
        SampleList="{\"payload\":\"eyJzY2hlbWEiOjEsInNlcXVlbmNlIjozLCJzZXJ2ZXJzIjpbeyJjb3VudHJ5IjoibmwiLCJpZCI6Im5sLWFtc3RlcmRhbS0xIiwibmFtZSI6eyJlbiI6IkFtc3RlcmRhbSAxIiwicnUiOiLQkNC80YHRgtC10YDQtNCw0LwgMSJ9LCJwbGFjZSI6WzUyLjM3LDQuOV19LHsiY291bnRyeSI6Im5sIiwiaWQiOiJubC1hbXN0ZXJkYW0tMiIsIm5hbWUiOnsiZW4iOiJBbXN0ZXJkYW0gMiIsInJ1Ijoi0JDQvNGB0YLQtdGA0LTQsNC8IDIifSwicGxhY2UiOls1Mi4zNyw0LjldfSx7ImNvdW50cnkiOiJkZSIsImlkIjoiZGUtZnJhbmtmdXJ0LTEiLCJuYW1lIjp7ImVuIjoiRnJhbmtmdXJ0IiwicnUiOiLQpNGA0LDQvdC60YTRg9GA0YIifSwicGxhY2UiOls1MC4xMSw4LjY4XX1dfQ==\",\"signature\":\"fde9LdEVxTpvSSeXI1z/9gskUWMNpkiDPXkCPw3jV/YaAKMV+5/1VPgm7+hdY5lmvTxKBL+dM62auYrAzY3jAw==\"}";
    static readonly string[] Pages={"home","chats","route","settings","sub","conn","look","help","about","invite"};
    static readonly string A=new('a',64),B=new('b',64);

    static void Must(bool fact,string what){if(!fact)throw new InvalidOperationException(what);}
    static void TraceLayout(string value)=>File.WriteAllText(Path.Combine(Path.GetTempPath(),"fc-layout-progress.txt"),value);
    /// <summary>Goes on as soon as this is so: a press begins work that cannot be waited for in any other way.</summary>
    static void Until(Func<bool> done,string what){
        var deadline=DateTime.UtcNow.AddSeconds(5);while(!done()&&DateTime.UtcNow<deadline)Application.DoEvents();
        if(!done())throw new TimeoutException(what);
    }
    static void Pump(Task task){Until(()=>task.IsCompleted,"UI test continuation");task.GetAwaiter().GetResult();}
    /// <summary>The window of a registered computer with readings of its own, shown and at rest.</summary>
    static MainForm Ready(Action<MainForm>? set=null,bool russian=true){
        var form=new MainForm(true,true){ru=russian,language=russian?"ru":"en",state="off",heard=true,friendsReady=true,awgReady=true,motion=false,device="3f9c71a40011223344556677a9546b2d"};
        form.call=_=>Task.FromException<Reply>(new IOException());form.start=address=>throw new InvalidOperationException("Opened without a press: "+address);
        form.find=()=>throw new InvalidOperationException("Asked for the place without a press");form.signal.Pretend(Signal.Net.Wifi,-52,214,38,84);
        double now=DateTimeOffset.UtcNow.ToUnixTimeSeconds();form.allLoads["nl"]=new("nl",now,30,12.3,45.6,34,true);form.allLoads["ru"]=new("ru",now,10,2,3,27,true);
        set?.Invoke(form);form.Show();form.PaintState();Application.DoEvents();return form;
    }
    /// <summary>Presses a part of the window as the mouse, the keyboard and a screen reader do.</summary>
    void Press(string key){
        Must(scene.Key(key) is {Enabled:true}&&scene[key]?.Press is not null,"Cannot be pressed: "+key);InvokeOnClick(scene.Key(key)!,EventArgs.Empty);Application.DoEvents();
    }
    bool Strike(Keys key){var message=new Message();bool taken=ProcessCmdKey(ref message,key);Application.DoEvents();return taken;}
    string Words(string key)=>scene[key]?.Say??"";
    /// <summary>The picture of the window. Its buttons paint nothing, so the scene and the text field are the whole of it.</summary>
    Bitmap Picture(){
        ActiveControl=null;Application.DoEvents();var picture=new Bitmap(ClientSize.Width,ClientSize.Height);scene.DrawToBitmap(picture,scene.Bounds);
        if(field.Visible){using var letters=new Bitmap(field.Width,field.Height);field.DrawToBitmap(letters,new(Point.Empty,field.Size));using var g=Graphics.FromImage(picture);g.DrawImageUnscaled(letters,field.Location);}
        return picture;
    }
    static int[] Inks(Bitmap picture){
        var all=new int[picture.Width*picture.Height];var data=picture.LockBits(new(Point.Empty,picture.Size),ImageLockMode.ReadOnly,PixelFormat.Format32bppArgb);
        System.Runtime.InteropServices.Marshal.Copy(data.Scan0,all,0,all.Length);picture.UnlockBits(data);return all;
    }
    void Save(string name){using var picture=Picture();picture.Save(Path.Combine(Path.GetTempPath(),"Windows-"+name+".png"),ImageFormat.Png);}

    internal void CheckStartupLayout()
    {
        Must(Application.HighDpiMode==HighDpiMode.PerMonitorV2,"Production startup changed DPI mode");
        Must(Math.Abs(zoom-DeviceDpi/96f)<.001f&&scene.Zoom==zoom&&scene.Bounds==ClientRectangle,"The window does not follow the scale of the screen");
        CheckSize();state="off";awgReady=friendsReady=heard=ru=true;motion=false;signal.Pretend(Signal.Net.Wifi,-52,214,38,84);
        foreach(bool easy in new[]{false,true})foreach(float high in new[]{Tall,1000,Low,420,Tall}){
            simple=easy;tall=high==Tall&&High==Tall?null:high;PaintState();Application.DoEvents();Examine("startup");
            if(high==Tall){tall=null;PaintState();Save(easy?"startup-simple":"startup");}
        }
    }
    /// <summary>One small size on every screen; only a screen that is lower makes the window lower.</summary>
    void CheckSize(){
        var area=Screen.FromControl(this).WorkingArea;var size=new Size((int)MathF.Round(Wide*zoom),Math.Min((int)MathF.Round((area.Height<World*zoom?Low:Tall)*zoom),area.Height));
        Must(FormBorderStyle==FormBorderStyle.None&&!MaximizeBox&&ClientSize==size&&Size==size,$"The window is {ClientSize} instead of {size}");
        Must(area.Top<=Top&&area.Left<=Left&&Bottom<=area.Bottom,"The window begins outside of the screen");
    }
    /// <summary>The usual window shows the whole world, the one of a low screen a strip of it; what stands above the map is the same in both.</summary>
    static void CheckHeights()
    {
        foreach(var (free,high) in new[]{(1032f,715f),(720,715),(715,715),(708,708),(700,700),(699,660),(672,660),(660,660),(640,640),(480,480)})Must(HighOn(free)==high,$"A screen with {free} units has a window of {HighOn(free)}");
        foreach(bool open in new[]{true,false}){
            using var form=Ready(one=>{one.friendsReady=one.awgReady=open;one.state=open?"on":"inactive";});
            (RectangleF[] above,RectangleF map) Parts(float high){
                form.tall=high;form.PaintState();var parts=form.scene.View.Parts.Where(part=>part.Pane==Pane.Page).ToArray();return (parts.Where(part=>part.Key!="map").Select(part=>part.Box).ToArray(),parts.Single(part=>part.Key=="map").Box);
            }
            var (usual,world)=Parts(Tall);var (low,strip)=Parts(Low);
            Must(usual.SequenceEqual(low)&&world.Location==strip.Location,"The main page of a low window differs above its map: "+open);
            Must(world.Bottom==Tall-65&&strip.Bottom==Low-65&&usual.All(box=>box.Bottom<=world.Top),"The map does not reach from the readings to the menu: "+open);
        }
    }

    internal static void CheckLayouts()
    {
        // A mistake inside of an event ends the check at once instead of opening a window of Windows that nobody closes.
        Application.SetUnhandledExceptionMode(UnhandledExceptionMode.ThrowException);
        // As inside of the running program: what waits for an answer goes on in the thread of the window.
        WindowsFormsSynchronizationContext.AutoInstall=false;SynchronizationContext.SetSynchronizationContext(new WindowsFormsSynchronizationContext());
        void Step(string name,Action check){TraceLayout(name);check();}
        Step("start",ServerLoad.Check);Step("map",CheckMap);Step("movement",CheckMovement);
        Step("settings repaint",CheckSettingsRepaint);Step("window",CheckWindow);Step("heights",CheckHeights);Step("settings kept",CheckKept);Step("access page",CheckAccess);
        Step("polling",CheckPolling);Step("transports",CheckTransports);Step("another choice",CheckChoice);Step("failure",CheckFailure);Step("place",CheckPlace);
        Step("servers of the list",CheckServers);
        Step("preview",CheckPreview);Step("pictures",CheckPictures);CheckEveryLayout();TraceLayout("done");
    }

    // ---------- the map, the globe and movement ----------

    static void CheckMap()
    {
        const float width=348,height=width*145/360;var dots=FlatMap.Land(Earth.Shores,width,height,height);
        float Nearest(double lon,double lat){
            float x=(float)((lon+180)/360*width),y=(float)((85-lat)/145*height),best=1e9f;for(int i=0;i<dots.Count;i+=2)best=Math.Min(best,MathF.Sqrt((dots[i]-x)*(dots[i]-x)+(dots[i+1]-y)*(dots[i+1]-y)));return best;
        }
        foreach(var (lon,lat) in new[]{(4.9,52.1),(2.35,48.86),(69,41),(37.6,55.75),(-100,40),(20,0),(135,-25),(-42,70),(-60,-10),(100,62),(80,20),(138,36),(179,67.5),(-175,67.5)})Must(Nearest(lon,lat)<2.4f,$"No land at {lon} {lat}");
        foreach(var (lon,lat) in new[]{(-30d,45d),(-140,20),(75,-20),(0,-40),(-160,-30),(170,10),(-5,75)})Must(Nearest(lon,lat)>4,$"Land in the sea at {lon} {lat}");
        float[] zooms={1,1.25f,1.5f,1.75f,2,2.5f,3};
        // A dot takes whole pixels, so none of them is spread over its neighbours.
        foreach(float scale in zooms){
            var cover=FlatMap.Dots(dots,5,3,scale,(int)(360*scale),(int)(height*scale)+6);var seen=cover.Where(value=>value>0).Distinct().ToArray();
            Must(seen.Length==1&&seen[0]==1,$"Map dots blurred across physical pixels: scale={scale}, covers={string.Join(' ',seen)}");
        }
        Must(Earth.Dots.Length==6694*3,"The land of the globe is not whole");
        // One mark for the city and none for a server whose city nobody has confirmed.
        Must(new[]{"nl","nl-amsterdam-1","nl-amsterdam-2"}.All(one=>Earth.Server(one)==Earth.Amsterdam)&&Earth.Server("ru") is null&&Earth.Server(null) is null&&Earth.Server("de-frankfurt-1") is null,"A server stands at a place that is not known");
        using var picture=new Bitmap(360,264);using var g=Graphics.FromImage(picture);var board=new Board(g,1);var box=new RectangleF(0,0,360,264);var here=Earth.At(37.6,55.7);
        foreach(var sign in Enum.GetValues<RouteSign>())foreach(bool known in new[]{false,true}){
            var globe=new Globe();globe.Update(Earth.Amsterdam,known?here:null,"Амстердам 1","Компьютер",sign,false);globe.Paint(board,box,Look.Mint,0,-1);
            var map=new FlatMap();map.Paint(board,new(0,0,358,96),sign,Earth.Amsterdam,known?here:null,Look.Mint,0,-1,false);
            bool own=known&&sign!=RouteSign.Closed,line=known&&sign is RouteSign.Connecting or RouteSign.Connected or RouteSign.Failed;line&=known;
            Must(globe.Own==own&&map.Own==own,"The place of the computer is made up or missing: "+sign);Must(globe.Line==line&&map.Line==line,"A line without a connection, or none with it: "+sign);
        }
        // The whole world, and the strip of it for a low window: a sea as dark as the window, and a land as bright as on the map of the earlier programs, however sharp the screen is.
        foreach(float high in new[]{151f,96f})foreach(float scale in zooms){
            var frame=new RectangleF(0,0,358,high);var area=new Board(g,scale).Box(frame);string where=$"height={high}, scale={scale}";
            using var sheet=new Bitmap(area.Width,area.Height);using var paper=Graphics.FromImage(sheet);var flat=new FlatMap();
            flat.Paint(new(paper,scale),frame,RouteSign.Off,null,null,Look.Mint,0,-1,false);var all=Inks(sheet);
            // Between the lines of the net, which begin in this corner, there are two colours only: no dot is blurred, and nothing else is drawn on the sea.
            var corner=FlatMap.Spot(frame,Earth.At(-180,85));var inks=new Dictionary<int,int>();int sea=Look.Background.ToArgb(),side=FlatMap.Dot(scale).side;
            bool Net(int at,float from){float line=((at+.5f)/scale-from)/16;return MathF.Abs(line-MathF.Round(line))*16*scale<.25f*scale+1.5f;}
            for(int y=0;y<sheet.Height;y++)for(int x=0;x<sheet.Width;x++)if(!Net(x,corner.X)&&!Net(y,corner.Y)){int ink=all[y*sheet.Width+x];inks[ink]=inks.GetValueOrDefault(ink)+1;}
            string seen=string.Join(' ',inks.OrderByDescending(one=>one.Value).Take(9).Select(one=>$"{one.Key:x8}:{one.Value}"));var land=Color.FromArgb(inks.Keys.FirstOrDefault(ink=>ink!=sea));
            Must(inks.Count==2&&inks.GetValueOrDefault(sea)>inks.Values.Sum()/2,$"The sea is not as dark as the window, or the dots of the land are not equally bright: {where}, {seen}");
            Must(Math.Abs((land.G-Look.Background.G)*side*side/(scale*scale)-84)<3,$"The land is not as bright as on the earlier map: {where}, {seen}");
            int Near(double lon,double lat){
                var spot=FlatMap.Spot(frame,Earth.At(lon,lat));int found=0,reach=(int)(5*scale),left=(int)(spot.X*scale)-reach,top=(int)(spot.Y*scale)-reach;
                for(int y=top;y<=top+2*reach&&y<sheet.Height;y++)for(int x=left;x<=left+2*reach;x++)if(all[y*sheet.Width+x]==land.ToArgb())found++;
                return found;
            }
            bool whole=high>140;Must(Near(12,23)>6&&Near(-150,10)==0,"The land is not at its place: "+where);
            Must(FlatMap.Spot(frame,Earth.At(-68,-55)).Y<high==whole&&Near(-70,-50)>6==whole,"The whole world is not whole: "+where);
            // The world stands in the middle of its frame; the strip begins in the north, where Amsterdam is.
            Must(Math.Abs(whole?corner.Y+FlatMap.Spot(frame,Earth.At(0,-60)).Y-high:FlatMap.Spot(frame,Earth.At(0,80)).Y-5)<.01,"The map does not stand at its place: "+where);
            flat.Paint(new(paper,scale),frame,RouteSign.Failed,Earth.Amsterdam,here,Look.Coral,0,-1,false);Must(!Inks(sheet).Contains(Look.Surface.ToArgb()),"The cross of a broken line stands on the ground of the frames: "+where);
        }
        var turned=new Globe();turned.Update(Earth.Amsterdam,null,"Амстердам 1","Компьютер",RouteSign.Off,false);double lon0=turned.Now.Lon;turned.Drag(60,0,264);Must(Math.Abs(turned.Now.Lon-lon0)>10&&!turned.Moving,"The globe does not turn");
        Must(turned.Back(true)&&turned.Moving,"A double click does not bring the globe back");for(int i=0;i<60;i++)turned.Advance(.05f);Must(!turned.Moving&&Math.Abs(turned.Now.Lon-lon0)<.01,"The globe has not come back to its server");
    }
    static void CheckMovement()
    {
        var wheel=new WheelMotion();Must(!wheel.Moving,"The wheel moves by itself");
        float Rest(){float seconds=0;while(wheel.Moving&&seconds<100){wheel.Advance(.05f);seconds+=.05f;}return seconds;}
        wheel.Start();Must(Math.Abs(Rest()-27)<.2f,"A press does not give three rounds");wheel.Start();wheel.Advance(4);wheel.Start();wheel.Start();Must(Math.Abs(Rest()-23)<.2f,"Presses add up");
        wheel.Start();wheel.Advance(12);wheel.Finish();Must(Math.Abs(Rest()-6)<.2f,"The round that goes on is not the last one");wheel.Finish();Must(!wheel.Moving,"The end of a connection starts the wheel");
        Must(Wheel.Lit(null)==0&&Wheel.Lit(0)==0&&Wheel.Lit(34)==22&&Wheel.Lit(50)==32&&Wheel.Lit(100)==64&&Wheel.Lit(130)==64,"The sections do not show the load");
        Must(Percent(new("nl",0,0,0,0,84.4,false)).ink==Look.Load&&Percent(new("nl",0,0,0,0,85,false)).ink==Look.Hot&&Percent(null).text=="—","The load has a wrong colour");
        using var form=Ready();Must(!form.beat.Enabled,"Something moves without a press");
        form.motion=true;form.state="on";form.PaintState();Must(!form.wheel.Moving&&form.marched>=March&&form.waved>=Waves,"A state that comes by itself moves the wheel");
        form.motion=false;form.Beat();form.Wind(true);form.Wave();Must(!form.wheel.Moving&&form.waved>=Waves&&!form.beat.Enabled,"The switch of the movement is not obeyed");
        form.motion=true;
        if(form.Moves){
            form.Wind(true);Must(form.wheel.Moving&&form.beat.Enabled,"A press moves nothing");
            // What nobody sees stands still at once.
            form.WindowState=FormWindowState.Minimized;Until(()=>!form.beat.Enabled,"A window that is not seen goes on moving");Must(!form.wheel.Moving,"The wheel waits in a window that is not seen");
        }
    }

    // ---------- the window ----------

    static void CheckSettingsRepaint()
    {
        using var form=Ready(one=>one.tcpReady=true);var seen=new List<string>();form.scene.Changed+=seen.Add;
        for(int i=0;i<8;i++){form.country.SelectedIndex=(i+1)%2;form.mode.SelectedIndex=i%2;Application.DoEvents();}
        // Another server or protocol changes its own places, the load and the route; the header, the menu and the readings stay as they are.
        var own=new HashSet<string>{"pick-server","pick-mode","load","dial","map"};
        Must(seen.Count>0&&seen.All(own.Contains),"Settings repainted unrelated controls: "+string.Join(' ',seen.Distinct()));
        form.Open("settings");Application.DoEvents();var keys=form.scene.View.Parts.Select(part=>part.Key).ToArray();seen.Clear();
        form.PaintState();Application.DoEvents();Must(seen.Count==0,"Unchanged settings page toggled controls: "+string.Join(' ',seen));
        form.Speak("en");Application.DoEvents();
        Must(form.scene.View.Parts.Select(part=>part.Key).SequenceEqual(keys)&&form.Words("open-conn")=="Connection"&&form.scene.Key("open-conn")?.Text=="Connection","Language change lost settings controls");
        form.call=_=>Task.FromResult(new Reply(true,"off",Code:InviteSite+A));
        foreach(string page in Pages){
            form.Open(page);Application.DoEvents();bool code=form.scene.Key("code") is not null,add=form.scene.Key("add") is not null;
            Must(code==add&&code==(page=="conn"),"Profile controls shown outside the settings page, or missing there: "+page);
        }
    }
    static void CheckWindow()
    {
        using(var form=Ready()){
            form.CheckSize();
            // Beside the wheel the switch of the modes answers, not the wheel.
            Control? At(float x,float y)=>form.scene.GetChildAtPoint(new((int)(x*form.zoom),(int)(y*form.zoom)));var flip=form.scene["flip"]!.Box;
            Must(At(190,170)==form.scene.Key("dial")&&At(flip.X+14,flip.Y+24)==form.scene.Key("flip"),"The wheel takes the press of the switch");
            foreach(var part in form.scene.View.Parts.Where(part=>part.Role!=Role.None)){
                var control=form.scene.Key(part.Key);
                Must(control is not null&&control.Text==part.Say&&control.Enabled==part.Enabled&&(part.Role==Role.Text?control is Label:control.TabStop)&&(control.AccessibleDescription??"")==part.Hint,"A screen reader does not find "+part.Key);
            }
            Must(form.scene.Key("dial") is Button{Text:"Подключить"}&&form.scene.Key("flip") is CheckBox{Checked:false,Text:"Простой режим"},"A screen reader hears wrong words");

            // The two modes: one press there, one press back, always to the main screen.
            form.Press("flip");Must(form.simple&&form.scene["pick-mode"] is not null&&form.scene["nav-home"] is null&&form.scene.Key("flip") is CheckBox{Checked:true},"The simple mode has not opened");
            form.Press("flip");Must(!form.simple&&form.page=="home"&&form.scene["nav-home"] is not null,"The full mode has not come back");
            foreach(string page in new[]{"chats","route","settings"}){form.Press("nav-"+page);Must(form.page==page,"The menu does not open "+page);}
            foreach(string page in new[]{"sub","conn","look","help","about"}){
                form.Press("open-"+page);Must(form.page==page&&form.Inner,"The settings do not open "+page);bool here=form.scene.Key("back")!.Focused;
                form.Press("back");Must(form.page=="settings"&&(!here||form.scene.Key("open-"+page)!.Focused),"The way back is lost");
            }

            // The keyboard: Esc closes a sheet and goes back, the pages scroll, the text field stands before its button.
            form.Open("look");Must(form.Strike(Keys.Escape)&&form.page=="settings","Esc does not go back");
            form.Open("home");form.Press("pick-mode");Must(form.sheet=="mode"&&form.scene.Key("nav-home") is null,"What lies under a sheet can be pressed");
            Must(form.Strike(Keys.Escape)&&form.sheet=="","Esc does not close a sheet");
            form.tall=420;form.Open("sub");float top=form.scene.Place(form.scene["renew"]!).Y;Must(top==form.scene["renew"]!.Box.Y,"A page does not begin at its beginning");form.Strike(Keys.PageDown);Must(form.scene.Place(form.scene["renew"]!).Y<top,"The page does not scroll");
            form.Strike(Keys.End);var enroll=form.scene["enroll"]!;Must(form.scene.Place(enroll).Bottom<=form.scene.View.Page.Bottom+.1f&&form.scene.Bar() is not null,"The end of the page cannot be reached");
            form.Strike(Keys.Home);Must(form.scene.Place(form.scene["renew"]!).Y==top,"The page does not go back to its beginning");
            form.scene.Focus("enroll");if(form.scene.Key("enroll")!.Focused)Must(form.scene.Place(enroll).Bottom<=form.scene.View.Page.Bottom+.1f,"The keyboard goes to a button that is not seen");
            form.tall=null;form.Open("home");
            var pressed=new List<string>();form.start=pressed.Add;form.Open("help");form.Press("write");Must(pressed.Count==1&&pressed[0]==Support,"The support is not opened");form.Open("home");

            // While the VPN works, the window asks before it closes. While something is being done, it stays.
            bool closed=false;form.FormClosed+=(_,_)=>closed=true;form.state="on";form.PaintState();form.Press("quit");
            Must(!closed&&form.sheet=="quit","The window closes over a running VPN without a word");form.Press("quit-no");Must(!closed&&form.sheet=="","The window does not stay");
            form.busy=true;form.Close();Must(!closed&&form.sheet=="","The window closes in the middle of an action");form.busy=false;
            form.Close();Must(!closed&&form.sheet=="quit","The window closes over a running VPN without a word");form.Press("quit-yes");Must(closed,"The window cannot be closed");
        }
        using(var form=Ready()){bool closed=false;form.FormClosed+=(_,_)=>closed=true;form.Press("quit");Must(closed,"The window cannot be closed while the VPN is off");}
        using(var form=Ready()){
            // A service that is gone keeps the window waiting, but not the person.
            bool closed=false;form.FormClosed+=(_,_)=>closed=true;var answer=new TaskCompletionSource<Reply>();form.call=_=>answer.Task;_=form.Execute(new("status"));
            Must(form.busy,"The state is not asked for");form.Press("quit");Must(closed,"The window waits for the service");answer.SetResult(new(true,"on"));Application.DoEvents();
        }
    }
    /// <summary>What the version before this one has saved is read as it was, and nothing else is written over it.</summary>
    static void CheckKept()
    {
        string place=@"Software\family_connect_check_"+Guid.NewGuid().ToString("N");
        try{
            using var key=Registry.CurrentUser.CreateSubKey(place);string? Read(string name)=>key.GetValue(name) as string;
            foreach(var (name,value) in new[]{("Language","en"),("Country","nl"),("Gateway","nl-amsterdam-2"),("Transport","http3")})key.SetValue(name,value);
            using(var form=new MainForm(true,true){kept=place}){
                form.Recall();Must(!form.ru&&form.language=="en"&&form.Target=="nl-amsterdam-2"&&form.preferred=="http3"&&form.Selected=="awg"&&!form.simple&&form.motion&&!form.placed&&form.remembered is null,"Saved settings were read wrongly");
                form.saves=true;form.PaintState();form.Simplify(true);Must(Read("Transport")=="http3"&&Read("Gateway")=="nl-amsterdam-2"&&Read("Country")=="nl"&&Read("Language")=="en"&&Read("View")=="simple","An unrelated setting was changed");
                form.country.SelectedIndex=form.country.Items.IndexOf("nl-amsterdam-1");Must(Read("Country")=="nl"&&Read("Gateway")=="nl-amsterdam-1"&&Read("Transport")=="http3","The choice of a server is saved in another way");
                form.country.SelectedIndex=form.country.Items.IndexOf("nl-amsterdam-2");Must(Read("Country")=="nl"&&Read("Gateway")=="nl-amsterdam-2","The choice of a server is saved in another way");form.country.SelectedIndex=form.country.Items.IndexOf("nl-amsterdam-1");
                form.mode.SelectedIndex=0;Must(Read("Transport")=="tcp"&&Read("Gateway")=="nl-amsterdam-1","The choice of a protocol is saved in another way");
                form.Speak("system");Must(Read("Language") is null,"The language of Windows is saved as a choice");
            }
            using(var form=new MainForm(true,true){kept=place}){form.Recall();Must(form.simple&&form.Target=="nl-amsterdam-1"&&form.Country=="nl"&&form.Selected=="tcp"&&form.preferred=="tcp"&&form.language=="system"&&form.ru==SystemRu,"The settings are not remembered");}
            // «Россия» of an earlier version becomes Amsterdam; the window says so and the choice is written down.
            key.SetValue("Country","ru");key.SetValue("Gateway","");
            using(var form=new MainForm(true,true){kept=place,saves=true}){form.Recall();Must(form.Target=="nl"&&form.Country=="nl"&&Read("Country")=="nl"&&form.actionFailed&&form.detail.Contains(form.ru?"«Россия» закрыт":"Russia is closed")&&form.detail.Contains(Bare("nl",form.ru))&&!form.country.Items.Contains("ru"),"A saved choice of the closed server is kept");}
            // A server of the list is remembered while the list offers it; when it is gone, the assigned server takes its place and the window says so once.
            key.SetValue("Country","de");key.SetValue("Gateway","de-frankfurt-1");key.SetValue("Transport","awg");
            ServerList.Offer(ServerList.Verify(System.Text.Encoding.UTF8.GetBytes(SampleList),Convert.FromBase64String(SampleAnchor)));
            try{using(var form=new MainForm(true,true){kept=place}){form.Recall();Must(form.Target=="de-frankfurt-1"&&form.Country=="de"&&!form.actionFailed,"A server of the list is not remembered");}}
            finally{ServerList.Offer(null);}
            using(var form=new MainForm(true,true){kept=place,saves=true}){form.Recall();Must(form.Target=="nl"&&Read("Gateway")==""&&Read("Country")=="nl"&&form.actionFailed&&form.detail.Contains(form.ru?"больше не предлагается":"no longer offered")&&form.detail.Contains(Bare("nl",form.ru)),"A saved choice of a server that left the list is kept");}
            key.SetValue("Language","de");key.SetValue("Gateway","elsewhere");key.SetValue("Transport","telegraph");key.SetValue("Window","far,away");key.SetValue("Country",7);
            using(var form=new MainForm(true,true){kept=place}){form.Recall();Must(form.language=="system"&&form.Target=="nl"&&form.preferred=="awg"&&form.remembered is null&&!form.actionFailed,"Damaged settings are trusted");}
        }finally{Registry.CurrentUser.DeleteSubKeyTree(place,false);}
    }

    // ---------- the invitation ----------

    static void CheckAccess()
    {
        foreach(bool russian in new[]{false,true}){
            var calls=new List<Request>();
            using var form=Ready(one=>{one.friendsReady=one.awgReady=false;one.state="inactive";},russian);
            form.call=request=>{calls.Add(request);return Task.FromResult(new Reply(true,"inactive",Code:request.Action=="friends-referral"?InviteSite+A:null,FriendsReady:true));};
            form.Open("sub");form.field.Text=InviteSite.Replace("/invite/","/i/")+B;form.Press("enroll");
            Must(calls.Count==1&&calls[0].Action=="friends-register"&&calls[0].Activation==B&&form.scene.Key("enroll") is {Enabled:true}&&form.field.TextLength==0&&form.friendsReady&&form.enterNote=="","Inline registration failed");
            Must(form.Words("note").Contains(russian?"Доступ готов":"Access is ready"),"The registered access is not announced");
            form.field.Text="not an invitation";form.Press("enroll");Must(calls.Count==1&&form.Words("link-note").Length>0,"Malformed invitation reached broker");
            // Without a link the server is asked about the access that this computer may already have.
            form.field.Clear();form.Press("enroll");Must(calls.Count==2&&calls[1].Action=="friends-register"&&calls[1].Activation=="","The access cannot be checked without a link");
            form.Press("renew");Must(calls.Count==3&&calls[2]==calls[1]&&form.renewed is not null,"The access cannot be checked");
            form.Open("settings");form.Press("open-invite");Must(calls.Count==4&&calls[3].Action=="friends-referral"&&form.link==InviteSite+A&&form.scene["picture"] is not null&&form.scene.Key("copy-link") is {Enabled:true},"Inline sharing failed");
            var cells=QrCode.Draw(form.link);using(var picture=form.Picture()){
                // Every square of the code has the colour it should have in the picture itself.
                var box=form.scene.Place(form.scene["picture"]!);float side=198f/QrCode.Size;
                for(int row=0;row<QrCode.Size;row++)for(int column=0;column<QrCode.Size;column++)
                    Must(picture.GetPixel((int)((box.X+17+(column+.5f)*side)*form.zoom),(int)((box.Y+17+(row+.5f)*side)*form.zoom)).GetBrightness()<.5f==cells[row,column],"The QR code is painted wrongly");
            }
            if(russian)form.Save("invitation");
            form.Open("home");form.Open("invite");Must(calls.Count==4,"The same link is asked for again");
            Must(Application.OpenForms.Count==1,"Access page opened another window");
        }
        using(var form=Ready()){
            // A link that cannot be had is explained, and one press asks again.
            foreach(var refusal in new[]{new Reply(false,"unknown",Error:"network_unavailable"),new Reply(true,"off",Code:"https://example.org/")}){
                form.link="";form.call=_=>Task.FromResult(refusal);form.Open("invite");Must(form.link==""&&form.Words("link-state").Length>0&&form.scene["picture"] is null,"A refused link is not explained");
            }
            form.call=_=>Task.FromResult(new Reply(true,"off",Code:InviteSite+A));form.Press("again");Must(form.link==InviteSite+A,"The link cannot be asked for again");
        }
    }

    // ---------- the answers of the service ----------

    static void CheckPolling()
    {
        using(var fresh=Ready(one=>{one.friendsReady=one.awgReady=false;one.state="inactive";one.device=null;})){
            var actions=new List<Request>();fresh.call=request=>{actions.Add(request);return Task.FromResult(new Reply(true,"inactive",Code:"{\"device\":\""+new string('a',32)+"\"}"));};
            Pump(fresh.EnsureIdentity());
            Must(fresh.Now==Stand.Closed&&actions.Count==1&&actions[0].Action=="friends-create"&&fresh.device==new string('a',32),"Fresh device onboarding skipped invitation or local key creation");
            fresh.Press("dial");Must(fresh.sheet=="enter"&&fresh.scene.Key("enroll") is {Enabled:true}&&fresh.field.Visible&&actions.Count==1,"Activation entry is unreachable");
            fresh.Uncover();fresh.Simplify(true);fresh.Press("dial");Must(fresh.sheet=="enter"&&fresh.scene.Key("enroll") is {Enabled:true}&&fresh.field.Visible,"Activation entry is unreachable in the simple mode");fresh.Simplify(false);
            // An opened link is taken as it is; anything else is not an invitation.
            foreach(string wrong in new[]{"familyconnect://invite/"+new string('A',64),"familyconnect://invite/"+A+"0","https://invite/"+A})fresh.Invite(wrong);Must(fresh.pendingInvitation=="","A malformed link is taken for an invitation");
            fresh.Invite("familyconnect://invite/"+B);Must(fresh.pendingInvitation==B,"An opened link is lost");
            fresh.call=request=>{actions.Add(request);return Task.FromResult(new Reply(false,"unknown",Error:"network_unavailable"));};Pump(fresh.AcceptInvitation());
            Must(actions[^1]==new Request("friends-register",B)&&fresh.sheet=="enter"&&fresh.field.Text=="familyconnect://invite/"+B&&fresh.Words("link-note")==AccessError("network_unavailable",true),"A refused link is not kept or not explained");
            fresh.call=request=>{actions.Add(request);return Task.FromResult(new Reply(true,"inactive",FriendsReady:true));};fresh.Press("enroll");
            Must(actions[^1]==new Request("friends-register",B)&&fresh.friendsReady&&fresh.sheet==""&&fresh.Now==Stand.Off&&fresh.Words("note").Contains("Доступ готов"),"One press does not repeat the link");
        }
        using var form=Ready(one=>one.friendsReady=false);int changes=0;form.scene.Changed+=_=>changes++;
        var response=new TaskCompletionSource<Reply>();int calls=0;
        form.call=_=>{calls++;return response.Task;};
        Task pending=form.PollStatus();
        if(form.busy||!form.CanTurn||form.scene.Key("dial") is not {Enabled:true}||changes!=0)throw new Exception("Poll changed visible state");
        form.PollStatus().GetAwaiter().GetResult();
        if(calls!=1)throw new Exception("Overlapping polls");
        response.SetResult(new(true,"off",AwgReady:true));
        Pump(pending);if(changes!=0)throw new Exception("Unchanged poll repainted state");
        form.call=_=>Task.FromResult(new Reply(true,"on"));Pump(form.PollStatus());
        if(form.state!="on"||form.Words("title")!="VPN включён"||form.Words("dial")!="Отключить")throw new Exception("State change ignored");
        response=new TaskCompletionSource<Reply>();form.call=_=>response.Task;pending=form.PollStatus();
        form.call=_=>Task.FromResult(new Reply(true,"off"));Pump(form.Execute(new("disconnect")));
        response.SetResult(new(true,"on"));Pump(pending);
        if(form.state!="off")throw new Exception("Stale poll overwrote user action");
        form.call=_=>Task.FromException<Reply>(new IOException());Pump(form.PollStatus());
        if(form.state!="unknown"||form.Now!=Stand.Silent||form.detail!=form.Unreachable)throw new Exception("Poll error hidden");
        // The round button asks again by itself.
        form.call=_=>Task.FromResult(new Reply(true,"off"));form.Press("dial");Until(()=>form.state!="unknown","The service is not asked again");
        if(form.state!="off"||form.detail!="")throw new Exception("Poll recovery failed");
        form.state="inactive";form.tcpReady=true;form.mode.SelectedIndex=0;form.PaintState();
        if(!form.CanTurn||form.ConnectionAction()!="connect-tcp")throw new Exception("TCP-only activation unavailable");
        form.state="pending";form.transport="tcp";form.PaintState();
        if(!form.CanTurn||form.mode.Enabled||form.scene["pick-mode"] is not {Enabled:false}||form.ConnectionAction()!="disconnect"||form.Words("dial")!="Отменить подключение")throw new Exception("TCP cancellation unavailable");
        form.state="inactive";form.lastError=null;form.transport="wg";
        form.call=_=>Task.FromResult(new Reply(true,"inactive",Error:"tcp-engine-exited",TcpReady:true,Transport:"wg"));Pump(form.PollStatus());
        if(form.detail!=form.ErrorText("tcp-engine-exited")||form.Now!=Stand.Failed)throw new Exception("Same-state TCP error hidden");
        form.call=_=>Task.FromResult(new Reply(true,"inactive",TcpReady:false,Transport:"wg"));Pump(form.PollStatus());
        if(form.CanTurn||form.Now!=Stand.Closed||form.detail!="")throw new Exception("TCP readiness or recovery stale");
        form.call=_=>Task.FromResult(new Reply(true,"pending",Error:"tcp-reconnecting",TcpReady:true,Transport:"tcp"));Pump(form.PollStatus());
        if(!form.CanTurn||form.ConnectionAction()!="disconnect"||form.mode.Enabled||form.detail!=form.ErrorText("tcp-reconnecting")||form.Words("note")!=form.detail)throw new Exception("Recovery cancellation UI broken");
        form.call=_=>Task.FromResult(new Reply(true,"on",TcpReady:true,Transport:"tcp"));Pump(form.PollStatus());
        if(form.detail!=""||form.state!="on")throw new Exception("Recovery success UI stale");
        form.call=_=>Task.FromResult(new Reply(true,"inactive",Error:"tcp-recovery-exhausted",TcpReady:true,Transport:"wg"));Pump(form.PollStatus());
        if(!form.CanTurn||form.ConnectionAction()!="connect-tcp"||form.detail!=form.ErrorText("tcp-recovery-exhausted")||form.Words("dial")!="Попробовать снова")throw new Exception("Manual retry unavailable");
        form.automatic=false;form.state="inactive";form.awgReady=true;form.mode.SelectedIndex=1;form.PaintState();
        if(!form.CanTurn||form.ConnectionAction()!="connect-awg")throw new Exception("AWG-only profile unavailable");
        form.call=_=>Task.FromResult(new Reply(true,"pending",Transport:"awg",AwgReady:true));Pump(form.PollStatus());
        if(!form.CanTurn||form.mode.Enabled||form.ConnectionAction()!="disconnect"||form.mode.SelectedIndex!=1)throw new Exception("AWG cancellation unavailable");
        string? dialAction=null;
        form.call=request=>{dialAction=request.Action;return Task.FromResult(new Reply(true,"off",AwgReady:true));};
        form.Press("dial");
        if(dialAction!="disconnect")throw new Exception("Dial did not dispatch existing connection action");
        form.Open("route");dialAction=null;form.Press("turn");if(dialAction!="connect-awg")throw new Exception("The button of the route differs from the dial");form.Open("home");
        form.busy=true;form.PaintState();dialAction=null;if(form.scene.Key("dial") is {Enabled:true})form.Press("dial");
        if(dialAction is not null||form.CanTurn)throw new Exception("Busy dial accepted action");
        form.busy=false;
        // Another account of Windows holds the VPN: this window says so and does nothing.
        form.call=_=>Task.FromResult(new Reply(true,"other-user"));Pump(form.PollStatus());
        if(form.Now!=Stand.Taken||form.scene["dial"] is not {Enabled:false}||form.Words("note")!=form.ErrorText("other-user"))throw new Exception("The VPN of another account looks like the user's own");
    }
    // HTTP/2, HTTP/3 and MESH: listed only when the service reports them, never saved as the
    // user's choice by a running session, and explained when they fail. No service is called.
    static void CheckTransports()
    {
        using var form=Ready(one=>one.friendsReady=one.awgReady=false);
        Reply Idle(bool http2=false,bool http3=false,bool mesh=false,bool friends=true,string? error=null,string? detail=null)=>
            new(true,"off",Error:error,Transport:"wg",AwgReady:true,FriendsReady:friends,Http2Ready:http2,Http3Ready:http3,MeshAvailable:mesh,Detail:detail);
        void Status(Reply reply){form.call=_=>Task.FromResult(reply);Pump(form.PollStatus());}
        Status(Idle());
        if(form.mode.Items.Count!=2||form.modes.Count!=2||form.Selected!="awg")throw new Exception("Transport listed without a profile or worker");
        Status(Idle(http2:true,http3:true,mesh:true));
        if(form.mode.Items.Count!=5||form.Selected!="awg"||form.preferred!="awg"||(form.mode.Items[2] as string)!="HTTP/2 · TLS"||(form.mode.Items[3] as string)!="HTTP/3 · QUIC"||(form.mode.Items[4] as string)!="MESH")
            throw new Exception("Offered transports missing, renamed or selected by themselves");
        if(!form.country.Enabled||form.country.Fixed is not null)throw new Exception("Country choice lost for AWG");
        form.Cover("mode");if(string.Join(' ',form.scene.View.Parts.Where(part=>part.Role==Role.Radio).Select(part=>part.Say))!="AWG 3.1 TCP REALITY HTTP/2 · TLS HTTP/3 · QUIC MESH")throw new Exception("The list of protocols is not whole");form.Uncover();

        // HTTP/3 with its HTTP/2 fallback.
        form.mode.SelectedIndex=3;
        if(form.preferred!="http3"||form.ConnectionAction()!="connect-http3"||!form.CanTurn||form.country.Enabled||form.country.Fixed is null||form.NeedsInvitation)
            throw new Exception("HTTP/3 profile not offered as stored");
        Status(new(true,"pending",Transport:"http3",AwgReady:true,FriendsReady:true,Http2Ready:true,Http3Ready:true,MeshAvailable:true));
        if(form.ConnectionAction()!="disconnect"||!form.CanTurn||form.mode.Enabled||form.Selected!="http3")throw new Exception("HTTP/3 connection cannot be cancelled");
        Status(new(true,"on",Transport:"http2",AwgReady:true,FriendsReady:true,Http2Ready:true,Http3Ready:true,MeshAvailable:true,Notice:"http3-fallback"));
        if(form.Selected!="http2"||form.preferred!="http3"||form.detail!=form.NoticeText("http3-fallback")||form.detail.Length==0||form.Words("note")!=form.detail||form.ConnectionAction()!="disconnect")
            throw new Exception("HTTP/3 fallback hidden or taken for the user's choice");
        Status(Idle(http2:true,http3:true,mesh:true));
        if(form.Selected!="http3"||form.detail!=""||form.ConnectionAction()!="connect-http3")throw new Exception("User's transport not restored after the session");
        // The profile is removed while it is selected: the transport leaves the list.
        Status(Idle(http2:true,mesh:true));
        if(form.mode.Items.Count!=4||form.Selected!="awg"||form.preferred!="http3"||form.modes.Contains("http3"))throw new Exception("Transport without a profile still listed");
        Status(Idle(http2:true,http3:true,mesh:true));
        if(form.Selected!="http3")throw new Exception("Returned transport did not restore the user's choice");

        // MESH: stages, retries with their reason, and a final failure that keeps the choice.
        form.mode.SelectedIndex=4;
        if(form.preferred!="mesh"||form.ConnectionAction()!="friends-connect-mesh"||!form.CanTurn||form.country.Enabled||form.country.Fixed is null)throw new Exception("MESH not offered to a registered device");
        Reply Mesh(string state,string? error=null,string? detail=null,string? notice=null)=>
            new(true,state,Error:error,Transport:"mesh",AwgReady:true,FriendsReady:true,Http2Ready:true,Http3Ready:true,MeshAvailable:true,Notice:notice,Detail:detail);
        foreach(var stage in new[]{"mesh-access","mesh-transport","mesh-routes"}){
            Status(Mesh("pending",notice:stage));
            if(form.detail!=form.NoticeText(stage)||form.detail.Length==0||form.Words("note")!=form.detail||form.ConnectionAction()!="disconnect"||!form.CanTurn||form.mode.Enabled)throw new Exception("MESH stage hidden: "+stage);
        }
        Status(Mesh("pending","mesh-retrying","NETWORK_TIMEOUT"));
        if(form.detail!=form.ErrorText("mesh-retrying","NETWORK_TIMEOUT")||!form.Words("note").Contains("NETWORK_TIMEOUT")||form.ConnectionAction()!="disconnect")throw new Exception("MESH retry or its reason hidden");
        Status(Mesh("pending","mesh-retrying","WORKER_EXITED"));
        if(!form.Words("note").Contains("WORKER_EXITED"))throw new Exception("Changed MESH reason not shown");
        Status(Mesh("on"));
        if(form.detail!=""||form.state!="on"||form.Selected!="mesh")throw new Exception("Connected MESH keeps an old message");
        Status(Mesh("pending","mesh-reconnecting","UNDERLAY_CHANGED"));
        if(form.Words("title")!=form.T("Восстанавливаем","Reconnecting")||form.detail!=form.ErrorText("mesh-reconnecting","UNDERLAY_CHANGED"))throw new Exception("MESH reconnection hidden");
        Status(Mesh("pending","mesh-cleanup-required","NETWORK_SETUP_FAILED"));
        if(form.ConnectionAction()!="disconnect"||!form.CanTurn||form.detail!=form.ErrorText("mesh-cleanup-required","NETWORK_SETUP_FAILED"))throw new Exception("MESH cleanup cannot be retried");
        Status(Idle(http2:true,http3:true,mesh:true,error:"mesh-session-failed",detail:"WORKER_UNAVAILABLE"));
        if(form.Selected!="mesh"||!form.CanTurn||form.ConnectionAction()!="friends-connect-mesh"||form.detail!=form.ErrorText("mesh-session-failed","WORKER_UNAVAILABLE")||!form.detail.Contains("WORKER_UNAVAILABLE"))
            throw new Exception("MESH failure or manual retry hidden");
        // A device that is not registered is sent to the invitation, not to a refusal.
        Status(new(true,"inactive",Transport:"wg",MeshAvailable:true));
        if(form.Selected!="mesh"||form.CanTurn||!form.NeedsInvitation||form.Now!=Stand.Closed)throw new Exception("MESH offered without a registered device");
        // The worker is removed: MESH leaves the list, the saved choice waits for it.
        Status(Idle());
        if(form.mode.Items.Count!=2||form.Selected!="awg"||form.preferred!="mesh")throw new Exception("MESH listed without its worker");
        // An unreachable service says nothing about what is installed.
        Status(Idle(http2:true,mesh:true));
        form.call=_=>Task.FromException<Reply>(new IOException());Pump(form.PollStatus());
        if(form.state!="unknown"||form.mode.Items.Count!=4||form.Selected!="mesh")throw new Exception("Service outage emptied the transport list");
        Status(Idle(http2:true,mesh:true));
        if(form.detail!=""||form.Selected!="mesh")throw new Exception("Service recovery kept the outage message");

        // A refused connection stays explained until the user acts again.
        var actions=new List<string>();
        form.call=request=>{actions.Add(request.Action);return Task.FromResult(new Reply(false,"off",Error:"mesh-engine-missing"));};
        Pump(form.Execute(new(form.ConnectionAction())));
        string refused=form.detail;
        if(actions.Count!=1||actions[0]!="friends-connect-mesh"||refused!=form.ErrorText("mesh-engine-missing")||form.Now!=Stand.Failed)throw new Exception("MESH refusal not explained");
        Status(Idle(http2:true,mesh:true));Status(Idle(http2:true,mesh:true));
        if(form.detail!=refused||form.Now!=Stand.Failed)throw new Exception("Refusal erased by the next status poll");
        form.mode.SelectedIndex=2;
        if(form.detail!=""||form.Now!=Stand.Off||form.preferred!="http2"||form.ConnectionAction()!="connect-http2")throw new Exception("Old refusal kept after a new choice");
        form.call=_=>Task.FromResult(new Reply(false,"unknown",Error:"access_rejected"));form.mode.SelectedIndex=1;
        Pump(form.Execute(new(form.ConnectionAction())));refused=form.detail;
        Status(Idle(http2:true,mesh:true));
        if(refused!=AccessError("access_rejected",form.ru)||form.detail!=refused||form.state!="off")throw new Exception("Access refusal erased by the next status poll");
        Status(new(true,"pending",Transport:"awg",AwgReady:true,FriendsReady:true,Http2Ready:true,MeshAvailable:true));
        if(form.detail!="")throw new Exception("Refusal kept over a new connection");
        Status(Idle(http2:true,mesh:true));

        // Profile import: the file goes to the service unchanged; the stored transport is selected.
        string? sent=null;actions.Clear();
        form.call=request=>{actions.Add(request.Action);sent=request.Activation;return Task.FromResult(new Reply(true,"off",Transport:"http3",Http2Ready:true,Http3Ready:true));};
        Pump(form.ImportProfile("{\"payload\":\"cGF5bG9hZA==\",\"signature\":\"c2ln\"}"));
        if(actions.Count!=1||actions[0]!="activate-http"||sent!="{\"payload\":\"cGF5bG9hZA==\",\"signature\":\"c2ln\"}"||form.Selected!="http3"||form.preferred!="http3"||form.state!="off"||!form.friendsReady||!form.detail.Contains("HTTP/3 · QUIC"))
            throw new Exception("Stored HTTP profile not offered");
        string stored=form.detail;Status(Idle(http2:true,http3:true,mesh:true));
        if(form.detail!=stored)throw new Exception("Import result erased by an unchanged status");
        form.Open("conn");if(form.Words("note")!=stored||form.scene["kept-http3"] is null)throw new Exception("Import result is not seen where the file was chosen");
        form.call=request=>{actions.Add(request.Action);return Task.FromResult(new Reply(false,"unknown",Error:"activation-invalid"));};
        Pump(form.ImportProfile("{}"));refused=form.detail;
        if(form.state!="off"||!form.friendsReady||form.Selected!="http3"||refused.Length==0||refused==stored||refused==form.ErrorText("activation-invalid"))throw new Exception("Refused profile changed the connection state or was not explained");
        Status(Idle(http2:true,http3:true,mesh:true));
        if(form.detail!=refused)throw new Exception("Refused profile message erased by the next status poll");
        actions.Clear();Pump(form.ImportProfile(null));
        if(actions.Count!=0||form.detail.Length==0||form.detail==refused)throw new Exception("Unreadable file reached the service");
        // Files that cannot be a profile never reach the service.
        string folder=Path.Combine(Path.GetTempPath(),"fc-profile-check-"+Guid.NewGuid().ToString("N"));Directory.CreateDirectory(folder);
        try{
            string Write(string name,byte[] data){string path=Path.Combine(folder,name);File.WriteAllBytes(path,data);return path;}
            var body=System.Text.Encoding.UTF8.GetBytes("{\"payload\":\"cGF5bG9hZA==\"}");
            if(ReadProfile(Write("plain",body))!="{\"payload\":\"cGF5bG9hZA==\"}")throw new Exception("Profile file changed while reading");
            if(ReadProfile(Write("marked",new byte[]{0xEF,0xBB,0xBF}.Concat(body).ToArray()))!="{\"payload\":\"cGF5bG9hZA==\"}")throw new Exception("Byte order mark kept in a profile");
            if(ReadProfile(Write("empty",Array.Empty<byte>())) is not null||ReadProfile(Write("large",new byte[8193])) is not null||ReadProfile(Write("binary",new byte[]{0x7B,0xFF,0xFE,0x7D})) is not null
                ||ReadProfile(Write("quotes",Enumerable.Repeat((byte)0x22,8192).ToArray())) is not null||ReadProfile(Path.Combine(folder,"missing")) is not null||ReadProfile(folder) is not null)
                throw new Exception("File that cannot be a profile accepted");
        }finally{Directory.Delete(folder,true);}
        // The device code is copied, never shown as state.
        form.call=request=>Task.FromResult(new Reply(true,"inactive",Code:request.Action=="request"?"FC1-"+A.ToUpperInvariant():null));
        Pump(form.CopyDeviceCode());
        if(form.state!="off"||!form.friendsReady||form.detail.Length==0||form.scene.View.Parts.Any(part=>(part.Say+part.Hint+part.Mark).Contains("FC1-")))throw new Exception("Device code request changed the connection state");
        form.Close();
    }
    /// <summary>Another server or protocol: a running connection is ended and begun again, one that does not run is left alone.</summary>
    static void CheckChoice()
    {
        using var form=Ready();var asked=new List<string>();int waits=1;string busy="awg";
        form.call=request=>{
            asked.Add(request.Action);if(request.Action.Contains("connect-",StringComparison.Ordinal))busy=request.Action.Split('-')[2];
            return Task.FromResult(new Reply(true,request.Action=="status"&&waits--<=0?"off":"pending",Transport:busy,AwgReady:true,FriendsReady:true,Http2Ready:true,MeshAvailable:true));
        };
        form.Press("pick-server");form.Press("server-nl-amsterdam-1");Must(form.sheet==""&&form.Target=="nl-amsterdam-1"&&asked.Count==0,"A choice without a connection asks the service");
        form.state="on";form.transport="awg";form.PaintState();form.Press("pick-server");form.Press("server-nl-amsterdam-1");Must(asked.Count==0&&form.state=="on","The server that is already chosen breaks the connection");
        form.Press("pick-server");form.Press("server-nl-amsterdam-2");Must(form.Now==Stand.Busy&&!form.CanTurn&&!form.country.Enabled&&form.Words("title")=="Переподключение","Another server does not reconnect");
        Until(()=>!form.switching,"The connection does not come back");
        Must(string.Join(' ',asked)=="disconnect status status friends-connect-awg-nl-amsterdam-2"&&form.state=="pending"&&form.CanTurn,"Another server asks for other things: "+string.Join(' ',asked));
        // While a connection is being made nothing can be chosen.
        Must(form.scene["pick-server"] is {Enabled:false}&&form.scene["pick-mode"] is {Enabled:false}&&!form.mode.Enabled,"A choice in the middle of a connection");
        form.Cover("server");Must(form.scene["server-nl"] is {Enabled:false},"A choice in the middle of a connection");form.Uncover();
        // The service refuses to end it: nothing new is begun, the choice goes back to what is connected, and the window says so.
        form.state="on";form.PaintState();asked.Clear();form.call=request=>{asked.Add(request.Action);return Task.FromResult(new Reply(false,"on",Error:"busy"));};
        string way=form.preferred,kept=form.Target;
        form.Press("pick-mode");form.Press("mode-tcp");Until(()=>!form.switching,"A refusal is waited for");Must(string.Join(' ',asked)=="disconnect"&&form.state=="on","A refusal is not respected");
        Must(way!="tcp"&&form.preferred==way&&form.Selected==way&&form.detail.StartsWith("VPN не отключился",StringComparison.Ordinal)&&form.Words("note")==form.detail,"The protocol of a refused change stays chosen");
        asked.Clear();form.Press("pick-server");form.Press("server-nl-amsterdam-1");Until(()=>!form.switching,"A refusal is waited for");
        Must(string.Join(' ',asked)=="disconnect"&&kept=="nl-amsterdam-2"&&form.Target==kept&&form.Now==Stand.On&&form.detail.EndsWith(form.ErrorText("busy"),StringComparison.Ordinal),"The server of a refused change stays chosen");
    }
    static void CheckFailure()
    {
        using var form=Ready();form.Open("help");Must(form.scene["last"] is {Role:Role.Text}&&form.last is null,"A failure that has never been");form.Open("home");
        form.call=_=>Task.FromResult(new Reply(true,"off",Error:"mesh-recovery-exhausted",Transport:"wg",AwgReady:true,FriendsReady:true,Detail:"NETWORK_TIMEOUT"));Pump(form.PollStatus());
        Must(form.Now==Stand.Failed&&form.Words("title")=="Не подключилось"&&form.Words("why")=="Что произошло","A failure is not shown");form.Press("why");
        Must(form.sheet=="fail"&&form.scene.View.Parts.Any(part=>part.Say==form.ErrorText("mesh-recovery-exhausted","NETWORK_TIMEOUT"))&&form.scene.View.Parts.Any(part=>part.Say.Contains("mesh-recovery-exhausted")),"The failure is not told in full");
        form.Press("other");Must(form.sheet=="mode","Another protocol is not offered");form.Press("leave");
        // It stays in the help after the VPN has worked again.
        form.call=_=>Task.FromResult(new Reply(true,"on",Transport:"awg",AwgReady:true,FriendsReady:true));Pump(form.PollStatus());form.Open("help");
        Must(form.Now==Stand.On&&form.scene["last"] is {Role:Role.Button},"The last failure is forgotten");form.Press("last");Must(form.sheet=="fail","The last failure cannot be read");
        form.Uncover();form.Open("home");form.state="off";form.failed=false;form.signal.Pretend(Signal.Net.None,null,0,0,null);form.PaintState();
        var opened=new List<string>();form.start=opened.Add;Must(form.Now==Stand.Offline&&form.Words("load").Contains("нет данных"),"A computer without a network looks like a usual one");form.Press("why");Must(opened.Count==1&&opened[0]=="ms-settings:network-status","The settings of the network are not opened");
    }
    /// <summary>The place of the computer: asked for after a press only, rounded, forgotten after the next one.</summary>
    static void CheckPlace()
    {
        using var form=Ready();form.Open("route");Must(form.here is null&&form.Words("place")=="Показать моё место","The place is shown without a question");
        int asked=0;var opened=new List<string>();form.start=opened.Add;var answer=(Place.Answer.Found,37.6,55.8);form.find=()=>{asked++;return Task.FromResult(answer);};
        form.Press("place");Must(asked==1&&form.here is not null&&form.placed&&form.Words("place")=="Приблизительное место","The place is not shown after a press");
        form.Press("place");Must(asked==1&&form.here is null&&!form.placed,"The place cannot be taken away");
        answer=(Place.Answer.Denied,0,0);form.Press("place");Must(asked==2&&form.here is null&&form.scene["place"]!.Hint.Contains("не разрешила")&&opened.Count==0,"A refusal of Windows is hidden");
        form.Press("place");Must(asked==2&&opened.Count==1&&opened[0]=="ms-settings:privacy-location","The settings of the place are not opened");
        answer=(Place.Answer.Unknown,0,0);form.Press("place");Must(asked==3&&form.here is null&&form.scene["place"]!.Hint.Contains("не знает"),"A place is made up");
    }

    /// <summary>The servers of the signed list: offered with their names and places, chosen and connected to by their identifiers, with a load of their own; a server that leaves the list gives its place up.</summary>
    static void CheckServers()
    {
        var listed=ServerList.Verify(System.Text.Encoding.UTF8.GetBytes(SampleList),Convert.FromBase64String(SampleAnchor));
        Must(listed.Idents().SequenceEqual(new[]{"nl-amsterdam-1","nl-amsterdam-2","de-frankfurt-1"}),"The sample list is not the one of the vectors");
        ServerList.Offer(listed);
        try{
            using var form=Ready();
            Must(form.country.Items.Cast<string>().SequenceEqual(new[]{"nl","nl-amsterdam-1","nl-amsterdam-2","de-frankfurt-1"}),"The servers of the list are not offered");
            Must(Bare("de-frankfurt-1",true)=="Франкфурт"&&Bare("de-frankfurt-1",false)=="Frankfurt"&&Bare("nl-amsterdam-1",true)=="Амстердам 1"&&Bare("de-berlin-1",true)=="de-berlin-1","The names of the list");
            Must(form.Where("de-frankfurt-1")=="Германия"&&form.Where("nl-amsterdam-2")=="Нидерланды"&&ServerList.Country("de",false)=="Germany"&&ServerList.Country("zz",true)=="ZZ","The countries of the list");
            var place=Earth.Server("de-frankfurt-1");
            Must(place is not null&&Math.Abs(Earth.Longitude(place!)-8.68)<1e-9&&Math.Abs(Earth.Latitude(place!)-50.11)<1e-9&&Earth.Server("nl-amsterdam-2")==Earth.Amsterdam&&Earth.Server("de-berlin-1") is null,"The places of the list");
            form.Press("pick-server");Must(form.sheet=="server"&&form.scene["server-de-frankfurt-1"] is {Enabled:true}&&form.scene["server-de-frankfurt-1"]!.Say.Contains("Франкфурт"),"Frankfurt is not in the sheet");
            form.Press("server-de-frankfurt-1");
            Must(form.sheet==""&&form.Target=="de-frankfurt-1"&&form.Country=="de"&&form.Words("pick-server").Contains("Франкфурт")&&form.ConnectionAction()=="friends-connect-awg-de-frankfurt-1","Frankfurt cannot be chosen");
            form.mode.SelectedIndex=0;Must(form.ConnectionAction()=="friends-connect-tcp-de-frankfurt-1","Frankfurt over TCP");form.mode.SelectedIndex=1;
            Must(form.City is double[] city&&Math.Abs(Earth.Latitude(city)-50.11)<1e-9&&form.Sight.Contains("Франкфурт"),"The globe does not show Frankfurt");
            // The load of a server of the list comes under its identifier; the two built-in servers have theirs too now.
            double now=DateTimeOffset.UtcNow.ToUnixTimeSeconds();form.allLoads["de-frankfurt-1"]=new("de",now,60,1,2,60,false);form.allLoads["nl-amsterdam-1"]=new("nl",now,20,1,2,20,false);form.PaintState();
            Must(form.Burden?.Percent==60&&form.LoadOf("nl-amsterdam-1")?.Percent==20&&form.LoadOf("nl-amsterdam-2") is null&&form.LoadOf("nl")?.Percent==34,"The load of a listed server");
            form.Open("route");Must(form.scene["server-de-frankfurt-1"] is not null&&form.Words("server-de-frankfurt-1").Contains("Франкфурт"),"Frankfurt is not on the route page");form.Open("home");
            // Frankfurt leaves the list: the assigned server takes its place, the window says so once, and the saved choice is cleared.
            ServerList.Offer(null);form.ListServers();
            Must(form.Target=="nl"&&form.country.Items.Count==3&&!form.country.Items.Contains("de-frankfurt-1")&&form.actionFailed&&form.detail==form.Moved&&form.detail.Contains("больше не предлагается")&&form.allLoads.Count==0,"A server that left the list keeps the choice");
            form.ListServers();Must(form.Target=="nl"&&form.actionFailed,"An unchanged list changes the window");
            // The list comes back: nothing is said, the choice stays.
            ServerList.Offer(listed);form.ListServers();Must(form.Target=="nl"&&form.country.Items.Count==4,"A returned list is not offered");
        }finally{ServerList.Offer(null);}
    }

    // ---------- pictures ----------

    static void CheckPreview()
    {
        using var form=Ready(one=>{one.tcpReady=true;one.here=Earth.At(37.6,55.7);});form.Save("preview");
        form.Press("pick-server");Must(form.sheet=="server"&&form.scene.View.Parts.Count(part=>part.Role==Role.Radio)==form.country.Items.Count,"Country list did not open");
        form.Press("server-nl-amsterdam-1");Must(form.Target=="nl-amsterdam-1"&&form.scene["server-ru"] is null&&form.sheet==""&&form.Words("pick-server").Contains("Амстердам 1"),"Country selection lost");form.country.SelectedIndex=0;
        form.Press("pick-mode");Must(form.sheet=="mode"&&form.scene.View.Parts.Count(part=>part.Role==Role.Radio)==2,"Transport list did not open");
        form.Press("mode-tcp");Must(form.Selected=="tcp"&&form.preferred=="tcp"&&form.sheet=="","Transport selection lost");form.mode.SelectedIndex=1;
        form.Press("map");Must(form.page=="route","The map does not open the route");form.Save("route");
        form.Simplify(true);form.Save("simple");form.Press("pick-server");Must(form.sheet=="server"&&form.scene["server-nl-amsterdam-2"] is not null,"Country list did not open in the simple mode");
        form.Press("pick-server");Must(form.sheet=="","The list does not close with its own field");form.Press("pick-mode");form.Press("mode-tcp");Must(form.Selected=="tcp"&&form.sheet=="","Transport selection lost in the simple mode");
    }
    /// <summary>Every page once, on a usual screen and on one with twice as many pixels, for the eyes of a person as well.</summary>
    static void CheckPictures()
    {
        void On(MainForm one){one.state="on";one.transport=one.Selected;}void New(MainForm one){one.friendsReady=one.awgReady=false;one.state="inactive";}void None(MainForm one)=>one.signal.Pretend(Signal.Net.None,null,0,0,null);
        void Busy(MainForm one){one.state="pending";one.transport="awg";}void Fail(MainForm one){one.detail=one.ErrorText("tcp-recovery-exhausted");one.Fail("tcp-recovery-exhausted",false,DateTime.Now);}
        void All(MainForm one){one.tcpReady=one.http2Ready=one.http3Ready=one.meshAvailable=true;one.SyncModes();}
        var shots=new (string name,Action<MainForm> set)[]{
            ("home-off",_=>{}),("home-on",On),("home-busy",Busy),("home-fail",Fail),("home-none",None),("home-new",New),("home-silent",one=>{one.state="unknown";one.detail=one.Unreachable;}),("home-taken",one=>one.state="other-user"),
            ("easy-off",one=>one.simple=true),("easy-on",one=>{one.simple=true;On(one);}),("easy-busy",one=>{one.simple=true;Busy(one);}),("easy-fail",one=>{one.simple=true;Fail(one);}),("easy-none",one=>{one.simple=true;None(one);}),
            ("easy-new",one=>{one.simple=true;New(one);}),("easy-server",one=>{one.simple=true;one.sheet="server";}),("easy-mode",one=>{one.simple=true;one.sheet="mode";All(one);}),
            ("route-on",one=>{one.page="route";On(one);}),("route-off",one=>{one.page="route";one.here=null;}),("chats",one=>one.page="chats"),("settings",one=>one.page="settings"),("sub",one=>one.page="sub"),("sub-new",one=>{one.page="sub";New(one);}),
            ("conn",one=>{one.page="conn";one.http3Ready=true;one.SyncModes();}),("look",one=>one.page="look"),("help",one=>{Fail(one);one.failed=false;one.detail="";one.page="help";}),("about",one=>one.page="about"),
            ("about-new",one=>{one.page="about";one.availableUpdate=new("0.2.21",1,1,"","",32505856);}),("invite",one=>{one.page="invite";one.link=InviteSite+A;}),
            ("sheet-server",one=>{one.sheet="server";On(one);}),("sheet-mode",one=>{one.sheet="mode";All(one);}),("sheet-enter",one=>{one.sheet="enter";New(one);}),("sheet-fail",one=>{Fail(one);one.sheet="fail";}),("sheet-quit",one=>{one.sheet="quit";On(one);}),
            ("strip",one=>{one.page="settings";one.detail=one.ErrorText("tcp-cleanup-required");})};
        foreach(bool russian in new[]{true,false})foreach(var (name,set) in shots){
            TraceLayout($"picture {name} {russian}");using var form=Ready(one=>{one.here=Earth.At(37.6,55.7);set(one);},russian);form.Examine(name);
            using(var picture=form.Picture()){
                // The frame, the letters and the signs are there: a window that has not been painted has one colour.
                var colours=new HashSet<int>();for(int y=0;y<picture.Height;y+=3)for(int x=0;x<picture.Width;x+=3)colours.Add(picture.GetPixel(x,y).ToArgb());Must(colours.Count>=12,$"Nothing is painted: {name}, {colours.Count} colours");
                picture.Save(Path.Combine(Path.GetTempPath(),$"Windows-{(russian?"":"en-")}{name}.png"),ImageFormat.Png);
            }
            if(!russian)continue;
            foreach(float scale in new[]{1.5f,2f,2.5f}){form.Rescale(scale,null);Application.DoEvents();form.Examine(name);using var picture=form.Picture();}
        }
    }

    // ---------- nothing is cut, nothing lies over something else, everything can be reached ----------

    void Examine(string where)
    {
        var view=scene.View;float high=High;
        void Fail(string what,Part part,Part? other=null)=>throw new InvalidOperationException($"{what}: {where}, page={page}, sheet={sheet}, simple={simple}, ru={ru}, state={Now}, protocol={Selected}, zoom={zoom}, high={high}, part={part.Key} {part.Box} «{part.Say}», words={part.Need} of {part.Has}"+(other is null?"":$", other={other.Key} {other.Box}"));
        static bool Pressed(Part part)=>part.Role is Role.Button or Role.Radio or Role.Switch;
        static bool Meet(RectangleF a,RectangleF b)=>Math.Min(a.Right,b.Right)-Math.Max(a.Left,b.Left)>.6f&&Math.Min(a.Bottom,b.Bottom)-Math.Max(a.Top,b.Top)>.6f;
        foreach(var part in view.Parts){
            if(part.Need>part.Has+.5f)Fail("Clipped text",part);
            var room=part.Pane switch{Pane.Page=>new RectangleF(0,view.Page.Top,Wide,Math.Max(view.PageHeight,view.Page.Height)),Pane.Sheet=>new(view.Sheet.Left,view.Sheet.Top,view.Sheet.Width,Math.Max(view.SheetHeight,view.Sheet.Height)),_=>new RectangleF(0,0,Wide,high)};
            if(part.Box.Left<room.Left-.1f||part.Box.Right>room.Right+.1f||part.Box.Top<room.Top-.6f||part.Box.Bottom>room.Bottom+.6f)Fail("Outside of the place where it can be seen",part);
            if(part.Role==Role.None)continue;
            if(part.Say.Length==0)Fail("A part without a name",part);if(Pressed(part)&&(part.Box.Height<47.9f||part.Box.Width<41.9f))Fail("Too small to press",part);
            if(!ru&&part.Key!="language-ru"&&(part.Say+part.Hint).Any(one=>one is >='А' and <='я'))Fail("Not translated",part);
        }
        var all=view.Parts.Where(part=>part.Role!=Role.None).ToArray();
        for(int i=0;i<all.Length;i++)for(int j=i+1;j<all.Length;j++){
            var (a,b)=(all[i],all[j]);if(a.Pane!=b.Pane||Pressed(a)!=Pressed(b))continue;
            RectangleF one=a.Box,two=b.Box;
            // The box of a line of text is higher than its letters; the switch stands over the empty corner of the round wheel.
            if(!Pressed(a)){one.Inflate(0,-one.Height*.13f);two.Inflate(0,-two.Height*.13f);}else if(a.Round&&b.Key=="flip")continue;
            if(Meet(one,two))Fail("Two parts at one place",a,b);
        }
        if(scene["dial"] is Part dial&&dial.Box.Height<150)Fail("The wheel is too small",dial);
        if(!simple&&!Pages.Take(4).All(name=>scene["nav-"+name] is Part part&&part.Box.Height>=48&&part.Box.Bottom<=high))throw new InvalidOperationException("Clipped navigation: "+where);
        if(view.Sheet.Height>0&&(view.Sheet.Top<0||view.Sheet.Bottom>high))throw new InvalidOperationException("The sheet leaves the window: "+where);
        if(field.Visible!=(view.Field is Part text&&Shown(text)))throw new InvalidOperationException("The text field is not at its place: "+where);
        bool Shown(Part part){var box=scene.Place(part);var room=part.Pane==Pane.Sheet?view.Sheet:view.Page;return part.Pane==Pane.Sheet==scene.Covered&&box.Top>=room.Top&&box.Bottom<=room.Bottom;}
    }
    /// <summary>Every state, protocol, page and sheet, in both modes and languages, in windows of several heights, with the longest messages.</summary>
    static void CheckEveryLayout()
    {
        string[] states={"inactive","off","pending","recovering","on","failed","offline","other-user","unknown","first"},protocols={"awg","tcp","http2","http3","mesh"};
        string[] errors={"http-profile-required","mesh-engine-missing","mesh-retrying","mesh-reconnecting","mesh-recovery-exhausted","mesh-access-denied","mesh-session-failed","mesh-cleanup-required","activation-invalid","activation-required","other-user","busy",
            "awg-engine-missing","tcp-engine-missing","auto-switching","auto-exhausted","auto-cleanup-required","auto-session-failed","tcp-reconnecting","tcp-recovery-exhausted","tcp-engine-exited","tcp-session-failed","tcp-cleanup-required","something-new"};
        float[] heights={Tall,Low,620,560,480,420};
        foreach(bool russian in new[]{true,false}){
            using var form=Ready(russian:russian);form.tcpReady=form.http2Ready=form.http3Ready=form.meshAvailable=true;form.SyncModes();form.link=InviteSite+A;
            void Pose(string state,string protocol){
                form.state=state switch{"recovering"=>"pending","failed" or "offline"=>"off","first"=>"unknown",_=>state};form.heard=state!="first";form.friendsReady=state!="inactive";form.tcpReady=form.awgReady=form.http2Ready=form.http3Ready=state!="inactive";
                form.meshAvailable=true;form.transport=state is "pending" or "recovering" or "on"?protocol:"wg";form.lastError=state=="recovering"?protocol=="mesh"?"mesh-reconnecting":"tcp-reconnecting":null;form.failed=false;form.preferred=protocol;form.SyncModes();
                form.detail=state=="recovering"?form.ErrorText(form.lastError,"UNDERLAY_CHANGED"):state=="unknown"?form.Unreachable:"";if(state=="failed")form.Fail("mesh-recovery-exhausted",false,DateTime.Now);
                form.signal.Pretend(state=="offline"?Signal.Net.None:Signal.Net.Mobile,-101,1900,38,100);form.PaintState();
            }
            void Look(string where){form.PaintState();form.Examine(where);}
            foreach(string state in states)foreach(string protocol in protocols){
                TraceLayout($"case {russian} {state} {protocol}");Pose(state,protocol);
                if(state!="inactive"&&(form.Selected!=protocol||(form.country.Fixed is null)!=(protocol is "tcp" or "awg")&&form.Now!=Stand.Silent))throw new InvalidOperationException("Transport list and country field disagree: "+protocol);
                // HTTP/2 and HTTP/3 differ from MESH by one word, TCP REALITY from AWG; for them the highest and the lowest window are enough.
                foreach(float high in protocol is "awg" or "mesh"?heights:new[]{heights[0],heights[^1]}){
                    form.tall=high;form.sheet="";
                    foreach(bool easy in new[]{true,false}){form.simple=easy;form.page="home";Look(state);foreach(string sheet in new[]{"server","mode","quit","enter"}){form.sheet=sheet;Look(state);}form.sheet="";}
                    if(protocol is "awg" or "mesh")foreach(string page in Pages){form.page=page;Look(state);}
                }
            }
            // The longest words of the service stay whole beside a wheel that can still be pressed, on every page and in both modes.
            foreach(string state in new[]{"inactive","off","pending","on","unknown"})foreach(string error in errors){
                TraceLayout($"message {russian} {state} {error}");Pose(state,"mesh");string text=form.ErrorText(error,"CHALLENGE_TEMPORARY_SERVER_FAILURE");
                foreach(float high in new[]{Tall,480f})foreach(bool easy in new[]{true,false}){form.tall=high;form.simple=easy;form.page="home";form.detail=text;Look(error);if(!easy)foreach(string page in new[]{"route","settings","conn","about"}){form.page=page;Look(error);}}
                if(state!="off")continue;
                form.simple=false;form.page="home";form.Fail(error,false,DateTime.Now);form.sessionDetail="CHALLENGE_TEMPORARY_SERVER_FAILURE";form.Fail(error,false,null);foreach(string sheet in new[]{"","fail"}){form.sheet=sheet;Look(error);}form.sheet="";form.failed=false;
            }
            foreach(string code in new[]{"access_rejected","tls_failed","request_timeout","network_unavailable","rate_limited","busy","invalid_response","broker-timeout","broker-unavailable","something-new"})foreach(float high in new[]{Tall,480f}){
                Pose("inactive","awg");form.tall=high;form.simple=false;form.enterNote=form.linkNote=AccessError(code,russian);form.page="sub";Look(code);form.page="home";form.sheet="enter";Look(code);form.sheet="";form.link="";form.page="invite";Look(code);form.link=InviteSite+A;form.enterNote="";
            }
            form.state="off";
        }
    }
}
