using System.Diagnostics;
using System.Runtime.InteropServices;
namespace FamilyConnect;

/// <summary>The window itself: one size on every computer, no title bar of Windows, movement only after a press.</summary>
internal sealed partial class MainForm
{
    /// <summary>
    /// The size of the window in units of 1/96 inch. A screen lower than World has no room for the whole world on the main page: there the window is Low,
    /// and its map is a strip. A screen that is lower still makes the window lower; then its pages scroll.
    /// </summary>
    internal const float Wide=380,Tall=715,Low=660,World=700;
    /// <summary>How high the window is on a screen with so much free room.</summary>
    static float HighOn(float free)=>Math.Min(free,free<World?Low:Tall);
    float zoom=1;Point? remembered;bool confirmed;
    float High=>tall??ClientSize.Height/zoom;
    /// <summary>A height that the screen of the check does not have.</summary>
    float? tall;

    [DllImport("user32.dll")]static extern bool ReleaseCapture();
    [DllImport("user32.dll")]static extern IntPtr SendMessage(IntPtr window,int message,IntPtr wide,IntPtr more);
    [DllImport("user32.dll")]static extern bool SystemParametersInfo(uint action,uint more,ref int value,uint change);
    [DllImport("dwmapi.dll")]static extern int DwmSetWindowAttribute(IntPtr window,int attribute,ref int value,int size);

    void Prepare(){
        AutoScaleMode=AutoScaleMode.None;FormBorderStyle=FormBorderStyle.None;MaximizeBox=false;StartPosition=FormStartPosition.Manual;
        BackColor=Look.Background;ForeColor=Look.Text;field.Visible=false;Controls.Add(field);Controls.Add(scene);
        scene.Carry+=()=>{ReleaseCapture();SendMessage(Handle,0xA1,2,0);}; // The header is the title bar: Windows itself moves the window.
        scene.Moved+=PlaceField;scene.Written+=()=>field.Focus();field.GotFocus+=(_,_)=>scene.Repaint("link");field.LostFocus+=(_,_)=>scene.Repaint("link");
        scene.Turned+=(x,y)=>{globe.Drag(x,y,scene["globe"]?.Box.Height??1);scene.Repaint("globe");};
        scene.Twice+=()=>{if(globe.Back(Moves))Go();scene.Repaint("globe");};
        field.Sent+=async()=>await Enroll();beat.Tick+=(_,_)=>Beat();
        FormClosing+=(_,e)=>{
            bool user=e.CloseReason==CloseReason.UserClosing;
            // Only the question about the state may stay without an answer: it changes nothing, and a service that is gone keeps silent for half a minute.
            if(user&&busy&&doing!="status"){e.Cancel=true;return;}
            if(user&&!confirmed&&state is "on" or "pending"){
                // The VPN goes on without the window; the user should know that.
                e.Cancel=true;if(WindowState==FormWindowState.Minimized)WindowState=FormWindowState.Normal;Cover("quit");
            }
        };
        Fit();
    }
    protected override CreateParams CreateParams{get{
        // The task bar minimises and restores the window as any other one; a shadow divides it from the windows behind.
        var all=base.CreateParams;all.Style|=0x20000|0x80000;all.ClassStyle|=0x20000;return all;
    }}
    protected override void OnHandleCreated(EventArgs e){
        base.OnHandleCreated(e);
        // Dark, with square corners like every frame inside it.
        foreach(var (attribute,wanted) in new[]{(20,1),(33,1)}){int value=wanted;DwmSetWindowAttribute(Handle,attribute,ref value,sizeof(int));}
        Rescale(DeviceDpi/96f,null);
    }
    protected override void OnDpiChanged(DpiChangedEventArgs e){e.Cancel=true;base.OnDpiChanged(e);Rescale(e.DeviceDpiNew/96f,e.SuggestedRectangle.Location);}
    void Rescale(float value,Point? at){
        zoom=scene.Zoom=value;if(at is not null)remembered=at;
        Fit();field.Font=Look.Font(Face.Regular,14*zoom);PaintState();scene.Invalidate();
    }
    void Fit(){
        var area=(remembered is Point place?Screen.FromPoint(place):Screen.PrimaryScreen??Screen.AllScreens[0]).WorkingArea;
        var size=new Size((int)MathF.Round(Wide*zoom),(int)MathF.Round(HighOn(area.Height/zoom)*zoom));
        var at=remembered??new(area.X+(area.Width-size.Width)/2,area.Y+(area.Height-size.Height)/2);
        at=new(Math.Clamp(at.X,area.X,Math.Max(area.X,area.Right-size.Width)),Math.Clamp(at.Y,area.Y,Math.Max(area.Y,area.Bottom-size.Height)));
        if(Bounds!=new Rectangle(at,size))Bounds=new(at,size);
    }
    protected override void OnResizeEnd(EventArgs e){
        base.OnResizeEnd(e);if(WindowState!=FormWindowState.Normal)return;
        remembered=Location;Keep("Window",$"{Left},{Top}");
    }

    // ---------- the keyboard ----------

    protected override bool ProcessCmdKey(ref Message m,Keys key){
        if((key&Keys.KeyCode) is Keys.Tab or Keys.Up or Keys.Down or Keys.Left or Keys.Right or Keys.Enter or Keys.Space or Keys.Escape)scene.Typing(true);
        switch(key){
            case Keys.Escape when sheet.Length>0:Uncover();return true;
            case Keys.Escape when !simple&&Inner:Open("settings");return true;
            case Keys.PageDown:scene.Shift(300);return true;
            case Keys.PageUp:scene.Shift(-300);return true;
            case Keys.Home when !field.Focused:scene.Shift(-9999);return true;
            case Keys.End when !field.Focused:scene.Shift(9999);return true;
        }
        return base.ProcessCmdKey(ref m,key);
    }
    // The text field lies over the picture and not among its buttons, but it belongs before the button that uses its text.
    protected override bool ProcessTabKey(bool forward){
        if(field.Visible&&scene.Key("enroll") is Control next){
            Control? before=next;do before=scene.GetNextControl(before,false);while(before is not null&&!(before.TabStop&&before.Visible&&before.Enabled));
            if(field.Focused){(forward?next:before??next).Focus();return true;}
            if(ActiveControl is Control now&&(forward?now==before:now==next)){field.Focus();return true;}
        }
        return base.ProcessTabKey(forward);
    }
    void PlaceField(){
        bool seen=false;
        if(scene.View.Field is Part part){
            var box=scene.Place(part);var room=part.Pane==Pane.Sheet?scene.View.Sheet:scene.View.Page;
            seen=box.Top>=room.Top&&box.Bottom<=room.Bottom&&part.Pane==Pane.Sheet==scene.Covered;
            if(seen){int high=field.PreferredHeight;var at=new Rectangle((int)((box.X+14)*zoom),(int)((box.Y+box.Height/2)*zoom)-high/2,(int)((box.Width-28)*zoom),high);if(field.Bounds!=at)field.Bounds=at;}
        }
        if(field.Visible!=seen)field.Visible=seen;
    }

    // ---------- pages, sheets and lists ----------

    /// <summary>A page behind the settings: it has a key that leads back.</summary>
    bool Inner=>page is "sub" or "conn" or "look" or "help" or "about" or "invite";
    void Open(string name){
        string left=page;bool back=Inner&&name=="settings";page=name;sheet="";enterNote="";PaintState();
        // The keyboard goes to the way back, and on the way back to the line it came from.
        if(Inner)scene.Focus("back");else if(back)scene.Focus("open-"+left);
        if(name=="invite")_=Share();
    }
    void Cover(string name){
        if(sheet=="enter"||name=="enter")enterNote="";
        sheet=name;PaintState();if(name=="enter"&&field.Visible)field.Focus();
    }
    void Uncover(){if(sheet.Length>0)Cover("");}
    void Simplify(bool easy){if(simple==easy)return;simple=easy;Keep("View",easy?"simple":"full");page="home";sheet="";PaintState();}

    /// <summary>The button that says «Copied» for a moment.</summary>
    string copied="";
    bool Copy(string text,string key){
        try{Clipboard.SetText(text);}catch(ExternalException){return false;}
        copied=key;PaintState();Unsay(key);return true;
    }
    async void Unsay(string key){await Task.Delay(2400);if(!IsDisposed&&copied==key){copied="";PaintState();}}
    /// <summary>Opens the browser, Telegram or a page of the settings of Windows.</summary>
    void Visit(string address){
        try{start(address);}
        catch(Exception e) when(e is System.ComponentModel.Win32Exception or InvalidOperationException or FileNotFoundException){detail=T("Windows не смогла открыть: ","Windows could not open: ")+address;PaintState();}
    }

    Action<string> start=address=>Process.Start(new ProcessStartInfo(address){UseShellExecute=true})?.Dispose();

    // ---------- the readings and the place of the computer ----------

    void Measure(){if(!Visible||WindowState==FormWindowState.Minimized)return;signal.Take();PaintState();}
    /// <summary>The approximate place, only in the memory of this window. What is remembered is the wish to see it.</summary>
    double[]? here;bool placing;Place.Answer placeAnswer=Place.Answer.Found;
    Func<Task<(Place.Answer answer,double lon,double lat)>> find=Place.Find;
    async Task FindPlace(){
        if(placing)return;placing=true;PaintState();
        var (answer,lon,lat)=await find();if(IsDisposed)return;
        bool wanted=placing;placing=false;placeAnswer=answer;here=wanted&&answer==Place.Answer.Found?Earth.At(lon,lat):null;PaintState();
    }
    async Task FlipPlace(){
        if(here is not null||placing){here=null;placing=placed=false;Keep("Place",null);PaintState();return;}
        if(placeAnswer==Place.Answer.Denied){placeAnswer=Place.Answer.Found;Visit("ms-settings:privacy-location");PaintState();return;}
        placed=true;Keep("Place","on");await FindPlace();
    }

    // ---------- movement ----------

    // Nothing moves by itself. A press that connects gives the wheel three rounds, the dots of the map three steps; a chosen server gets three waves.
    const float March=4.2f,Waves=3.9f;
    readonly System.Windows.Forms.Timer beat=new(){Interval=33};readonly Stopwatch watch=new();
    readonly WheelMotion wheel=new();readonly Globe globe=new();readonly FlatMap map=new();
    float marched=March,waved=Waves,fade=1;Color inkFrom=Look.Amber,inkTo=Look.Amber;
    readonly Dictionary<string,(float from,float to,float part,Action then)> slides=new();
    /// <summary>Neither Windows nor the settings of the app ask for a still window.</summary>
    bool Moves{get{int on=1;SystemParametersInfo(0x1042,0,ref on,0);return motion&&on!=0;}}
    float MarchNow=>marched<March&&Now==Stand.Busy?marched%1.4f/1.4f*20:0;
    float WaveNow=>waved<Waves?waved%1.3f/1.3f:-1;
    /// <summary>The colour of the state; it goes over to the next one in six tenths of a second.</summary>
    Color Ink=>Look.Over(inkTo,fade,inkFrom);
    void Tint(Color want){if(want==inkTo)return;inkFrom=Ink;inkTo=want;fade=Visible&&Moves?0:1;if(fade<1)Go();}
    void Wind(bool connects){if(!Moves)return;if(connects){wheel.Start();marched=0;}else wheel.Finish();Go();}
    void Wave(){if(!Moves)return;waved=0;Go();}
    /// <summary>The knob of a switch slides first, then the change comes.</summary>
    void Slide(string key,bool on,Action then){
        if(slides.ContainsKey(key))return;
        if(!Moves){then();return;}
        slides[key]=(on?0:1,on?1:0,0,then);Go();
    }
    float Knob(string key,bool on)=>slides.TryGetValue(key,out var slide)?slide.from+(slide.to-slide.from)*slide.part:on?1:0;
    void Go(){if(beat.Enabled)return;watch.Restart();beat.Start();}
    void Beat(){
        float seconds=Math.Min(.1f,(float)watch.Elapsed.TotalSeconds);watch.Restart();
        // What nobody sees stands still at once.
        if(!Visible||WindowState==FormWindowState.Minimized||!Moves)seconds=1000;
        bool ground=globe.Moving||marched<March||waved<Waves||fade<1,dial=wheel.Moving||fade<1;
        if(seconds>1){wheel.End();globe.End();}else{wheel.Advance(seconds);globe.Advance(seconds);}
        marched=Math.Min(March,marched+seconds);waved=Math.Min(Waves,waved+seconds);fade=Math.Min(1,fade+seconds/.6f);
        foreach(var (key,slide) in slides.ToArray()){
            float part=slide.part+seconds/.22f;if(part<1){slides[key]=slide with{part=part};scene.Repaint(key);continue;}
            slides.Remove(key);slide.then();
        }
        if(dial){scene.Repaint("dial");scene.Repaint("title");}
        if(ground){scene.Repaint("map");scene.Repaint("globe");}
        if(!wheel.Moving&&!globe.Moving&&marched>=March&&waved>=Waves&&fade>=1&&slides.Count==0)beat.Stop();
    }
}

/// <summary>The one field for writing: a link of an invitation.</summary>
internal sealed class LinkBox : TextBox
{
    internal event Action? Sent;internal string Hint="";
    internal LinkBox(){BorderStyle=BorderStyle.None;BackColor=Look.Background;ForeColor=Look.Text;MaxLength=256;TabStop=false;AutoSize=false;}
    protected override void OnKeyDown(KeyEventArgs e){base.OnKeyDown(e);if(e.KeyCode==Keys.Enter){e.Handled=e.SuppressKeyPress=true;Sent?.Invoke();}}
    protected override void WndProc(ref Message m){
        base.WndProc(ref m);if(m.Msg!=0x0F||TextLength>0||Hint.Length==0)return;
        using var g=CreateGraphics();TextRenderer.DrawText(g,Hint,Font,ClientRectangle,Look.Muted,BackColor,TextFormatFlags.Left|TextFormatFlags.VerticalCenter|TextFormatFlags.NoPadding|TextFormatFlags.NoPrefix);
    }
}
