using System.Drawing.Drawing2D;
using System.Runtime.InteropServices;
namespace FamilyConnect;

/// <summary>What a part of the window is for the keyboard and for a screen reader.</summary>
internal enum Role{None,Text,Button,Radio,Switch}

/// <summary>Where a part stands: a page scrolls between the header and the menu, both of these stay, a sheet lies over everything and scrolls too, a field stays beside an opened list.</summary>
internal enum Pane{Page,Bar,Sheet,Field}

/// <summary>What the mouse and the keyboard do with a part right now.</summary>
internal readonly record struct Touch(bool Over,bool Down,bool Focus);

/// <summary>One part of the window: its place, its picture and what a press of it does. Sizes are units of 1/96 inch.</summary>
internal sealed class Part
{
    /// <summary>Say and Hint are its name and its description for a screen reader; Mark is everything else its picture depends on.</summary>
    internal string Key="",Say="",Hint="",Mark="";
    /// <summary>Live: a screen reader says a change of it by itself.</summary>
    internal Pane Pane;internal RectangleF Box;internal Role Role;internal bool On,Enabled=true,Round,Live;
    /// <summary>How wide its words are; when it is more than the place they have, the check of the window fails.</summary>
    internal float Need,Has;
    internal Action<Board,RectangleF,Touch>? Draw;internal Action? Press;
    /// <summary>Whether this part looks and answers like the one that stood here before.</summary>
    internal bool Same(Part other)=>Box==other.Box&&Pane==other.Pane&&Role==other.Role&&On==other.On&&Enabled==other.Enabled&&Mark==other.Mark&&Say==other.Say;
}

/// <summary>What the window shows now.</summary>
internal sealed class View
{
    /// <summary>The page and the sheet over it; another page begins at its top.</summary>
    internal string Name="",Cover="";
    internal readonly List<Part> Parts=new();
    /// <summary>The place where the page is seen, and how high the page is; the same for a sheet.</summary>
    internal RectangleF Page,Sheet;internal float PageHeight,SheetHeight;
    /// <summary>How dark everything under a sheet becomes, and what a press outside of the sheet does.</summary>
    internal float Veil;internal Action? Leave;
    /// <summary>The place of the one text field.</summary>
    internal Part? Field;
}

/// <summary>
/// The whole inside of the window. The parts are painted here. Whatever can be pressed or has to be read is also a real button, switch or label of
/// Windows that paints nothing, so the keyboard and screen readers work as in any other program.
/// </summary>
internal sealed class Scene : Panel
{
    const float Notch=54;
    View view=new();readonly Dictionary<string,Control> keys=new();readonly Dictionary<Control,Part> parts=new();
    Control? over,down;Part? held;Point pressed,last;float from,page,sheet;bool dragged,sliding,typing,settling;string opener="";
    internal float Zoom=1;
    /// <summary>The empty places of the header carry the window.</summary>
    internal event Action? Carry;
    /// <summary>The parts have moved: the text field has to follow them.</summary>
    internal event Action? Moved;
    /// <summary>The name of a part that is painted again because it has changed.</summary>
    internal event Action<string>? Changed;
    /// <summary>A press beside the letters of the text field, but inside of its frame.</summary>
    internal event Action? Written;
    /// <summary>The mouse turns the globe; a double click sends it back.</summary>
    internal event Action<float,float>? Turned;internal event Action? Twice;
    internal Scene(){
        SetStyle(ControlStyles.UserPaint|ControlStyles.AllPaintingInWmPaint|ControlStyles.OptimizedDoubleBuffer|ControlStyles.Opaque,true);SetStyle(ControlStyles.Selectable,false);
        TabStop=false;BackColor=Look.Background;
    }
    // The buttons paint nothing, so the picture goes on under them.
    protected override CreateParams CreateParams{get{var all=base.CreateParams;all.Style&=~0x02000000;return all;}}

    internal View View=>view;
    internal bool Covered=>view.Cover.Length>0;
    internal Part? this[string key]=>view.Parts.FirstOrDefault(part=>part.Key==key);
    /// <summary>The button of Windows behind a part; null when it cannot be reached now.</summary>
    internal Control? Key(string key)=>keys.TryGetValue(key,out var control)&&control.Visible?control:null;

    /// <summary>Shows these parts. Only what has changed is painted again, and the keyboard stays where it was.</summary>
    internal void Show(View next){
        var before=view;bool other=next.Name!=before.Name,cover=next.Cover!=before.Cover;view=next;
        float was=page,wasSheet=sheet;if(other)page=0;if(cover)sheet=0;Keep();
        string focused=parts.FirstOrDefault(pair=>pair.Key.Focused).Value?.Key??"";
        if(cover&&before.Cover.Length==0)opener=focused;
        SuspendLayout();var left=new HashSet<string>(keys.Keys);parts.Clear();int order=0;
        foreach(var part in next.Parts){
            // What lies under a sheet cannot be reached.
            if(part.Role==Role.None||Covered&&part.Pane is Pane.Page or Pane.Bar)continue;
            var control=keys.TryGetValue(part.Key,out var known)&&Fits(known,part.Role)?known:Add(part);left.Remove(part.Key);parts[control]=part;
            if(control.Text!=part.Say)control.Text=part.Say;
            if((control.AccessibleDescription??"")!=part.Hint)control.AccessibleDescription=part.Hint;
            if(control is RadioButton radio&&radio.Checked!=part.On)radio.Checked=part.On;
            if(control is CheckBox check&&check.Checked!=part.On)check.Checked=part.On;
            if(control.Enabled!=part.Enabled)control.Enabled=part.Enabled;
            if(control.TabIndex!=order)control.TabIndex=order;
            order++;
        }
        Arrange();
        foreach(var control in parts.Keys)if(!control.Visible)control.Visible=true;
        if(cover&&focused.Length>0)Focus(Covered?First():opener);
        // What is not needed now is only hidden: the same button comes back with its page. If the keyboard was there, Windows moves it on by itself; no page may be scrolled by that.
        settling=true;foreach(string key in left)if(keys[key].Visible)keys[key].Visible=false;settling=false;
        ResumeLayout(false);
        if(over is not null&&!parts.ContainsKey(over))over=null;if(down is not null&&down!=this&&!parts.ContainsKey(down))down=null;
        if(other||cover||was!=page||wasSheet!=sheet||before.Page!=next.Page||before.Sheet!=next.Sheet||before.PageHeight!=next.PageHeight||before.SheetHeight!=next.SheetHeight){Changed?.Invoke("*");Invalidate();}
        else Differences(before);
        Moved?.Invoke();
    }
    void Differences(View before){
        var old=before.Parts.ToDictionary(part=>part.Key);
        foreach(var part in view.Parts){
            if(old.Remove(part.Key,out var known)&&known.Same(part))continue;
            if(known is not null)Invalidate(Seen(known,2));
            Changed?.Invoke(part.Key);Invalidate(Seen(part,2));
        }
        foreach(var gone in old.Values){Changed?.Invoke(gone.Key);Invalidate(Seen(gone,2));}
    }
    /// <summary>Where the keyboard begins in a sheet: at the chosen line of a list, otherwise at its first button.</summary>
    string First()=>(view.Parts.FirstOrDefault(part=>part.Pane==Pane.Sheet&&part.Role==Role.Radio&&part.On)??view.Parts.FirstOrDefault(part=>part.Pane==Pane.Sheet&&part.Role is not (Role.None or Role.Text)&&part.Enabled&&part.Key!="leave"))?.Key??"";
    internal void Focus(string key){if(Key(key) is Control control)control.Focus();}
    /// <summary>The frame that shows where the keyboard is appears with the first key and goes with the next press of the mouse.</summary>
    internal void Typing(bool keyboard){if(typing==keyboard)return;typing=keyboard;if(parts.Keys.FirstOrDefault(one=>one.Focused) is Control control)Touched(control);}
    bool Framed=>typing||SystemInformation.MenuAccessKeysUnderlined;
    static bool Fits(Control control,Role role)=>role switch{Role.Text=>control is Label,Role.Radio=>control is RadioButton,Role.Switch=>control is CheckBox,_=>control is Button};
    Control Add(Part part){
        if(keys.Remove(part.Key,out var old)){Controls.Remove(old);old.Dispose();}
        Control control=part.Role switch{Role.Text=>new Label{UseMnemonic=false,LiveSetting=part.Live?System.Windows.Forms.Automation.AutomationLiveSetting.Polite:System.Windows.Forms.Automation.AutomationLiveSetting.Off},Role.Radio=>new Option{AutoCheck=false,UseMnemonic=false,TabStop=true},Role.Switch=>new CheckBox{AutoCheck=false,UseMnemonic=false},_=>new Button{UseMnemonic=false}};
        control.Visible=false;control.Name=part.Key;keys[part.Key]=control;_=new Bare(control);
        if(part.Role!=Role.Text){
            control.Click+=(_,_)=>{if(!dragged)Press(control);};
            // Enter presses every key of this window, not only the buttons.
            control.PreviewKeyDown+=(_,e)=>{if(e.KeyCode==Keys.Enter&&control is not Button)e.IsInputKey=true;};
            control.KeyDown+=(_,e)=>{if(e.KeyCode==Keys.Enter&&control is not Button){e.Handled=true;Press(control);}};
            control.MouseEnter+=(_,_)=>{over=control;Touched(control);};control.MouseLeave+=(_,_)=>{if(over==control)over=null;Touched(control);};
            control.MouseDown+=(_,e)=>{Typing(false);if(e.Button==MouseButtons.Left){Take(control,e);Touched(control);}};
            control.MouseMove+=(_,e)=>Slide(control,e);control.MouseUp+=(_,_)=>{down=null;Touched(control);BeginInvoke(()=>dragged=false);};
            control.GotFocus+=(_,_)=>{Reveal(control);Touched(control);};control.LostFocus+=(_,_)=>Touched(control);
        }
        // Of two parts that touch each other the later one is pressed, as it is also painted over the other: the switch beside the wheel stays a switch.
        Controls.Add(control);Controls.SetChildIndex(control,0);return control;
    }
    void Press(Control control){if(parts.TryGetValue(control,out var part)&&part.Enabled)part.Press?.Invoke();}
    void Touched(Control control){if(parts.TryGetValue(control,out var part))Invalidate(Seen(part,part.Round?part.Box.Width/8:2));}
    /// <summary>Paints one part again: the wheel moves without the rest of the window.</summary>
    internal void Repaint(string key){if(this[key] is Part part)Invalidate(Seen(part));}

    // ---------- places ----------

    /// <summary>Where a part is in the window now that its page or sheet has been scrolled.</summary>
    internal RectangleF Place(Part part){var box=part.Box;box.Offset(0,part.Pane==Pane.Page?-page:part.Pane==Pane.Sheet?-sheet:0);return box;}
    RectangleF Within(Pane pane)=>pane switch{Pane.Page=>view.Page,Pane.Sheet=>view.Sheet,_=>new(0,0,Width/Zoom,Height/Zoom)};
    /// <summary>The pixels of a part that can be seen.</summary>
    internal Rectangle Seen(Part part,float more=0){
        var box=Place(part);box.Inflate(more,more);box.Intersect(Within(part.Pane));
        return box.Width<=0||box.Height<=0?Rectangle.Empty:Rectangle.FromLTRB((int)MathF.Floor(box.Left*Zoom),(int)MathF.Floor(box.Top*Zoom),(int)MathF.Ceiling(box.Right*Zoom),(int)MathF.Ceiling(box.Bottom*Zoom));
    }
    void Arrange(){
        foreach(var (control,part) in parts){
            var box=Seen(part);
            // What has been scrolled away waits beside the window: the keyboard still finds it and brings it back.
            if(box.IsEmpty)box=new(-9000,-9000,Math.Max(1,(int)(part.Box.Width*Zoom)),Math.Max(1,(int)(part.Box.Height*Zoom)));
            if(control.Bounds==box)continue;
            control.Bounds=box;if(!part.Round)continue;
            using var path=new GraphicsPath();var all=Place(part);path.AddEllipse(all.X*Zoom-box.X,all.Y*Zoom-box.Y,all.Width*Zoom,all.Height*Zoom);
            var old=control.Region;control.Region=box.X<0?null:new Region(path);old?.Dispose();
        }
    }
    float Most=>Math.Max(0,view.PageHeight-view.Page.Height);
    float SheetMost=>Math.Max(0,view.SheetHeight-view.Sheet.Height);
    void Keep(){page=Math.Clamp(page,0,Most);sheet=Math.Clamp(sheet,0,SheetMost);}
    float Gone{get=>Covered?sheet:page;set{if(Covered)sheet=value;else page=value;Keep();}}
    /// <summary>Moves the page, or the sheet that lies over it.</summary>
    internal void Shift(float by){
        float before=Gone;Gone=before+by;if(Gone==before)return;
        Arrange();Invalidate();Moved?.Invoke();
    }
    void Reveal(Control control){
        if(settling||!parts.TryGetValue(control,out var part)||part.Pane is not (Pane.Page or Pane.Sheet))return;
        var box=Place(part);var room=Within(part.Pane);
        if(box.Top<room.Top+8)Shift(box.Top-room.Top-8);else if(box.Bottom>room.Bottom-8)Shift(Math.Min(box.Bottom-room.Bottom+8,box.Top-room.Top-8));
    }

    // ---------- the mouse ----------

    protected override void OnMouseWheel(MouseEventArgs e){base.OnMouseWheel(e);Shift(-e.Delta/120f*Notch);if(e is HandledMouseEventArgs all)all.Handled=true;}
    RectangleF Room=>Covered?view.Sheet:view.Page;
    void Take(Control source,MouseEventArgs e){down=source;pressed=source.PointToScreen(e.Location);from=Gone;dragged=false;}
    // A page follows a finger or the pressed mouse; then the button under it is not pressed.
    void Slide(Control source,MouseEventArgs e){
        if(e.Button!=MouseButtons.Left||down!=source)return;
        float moved=(source.PointToScreen(e.Location).Y-pressed.Y)/Zoom,at=PointToClient(pressed).Y/Zoom;
        if(!dragged&&Math.Abs(moved)<10||(Covered?SheetMost:Most)<=0||at<Room.Top||at>Room.Bottom)return;
        dragged=true;Shift(from-moved-Gone);
    }
    Part? Grip(Point at){
        float x=at.X/Zoom,y=at.Y/Zoom;if(Covered||this["globe"] is not Part part||!view.Page.Contains(x,y))return null;
        var box=Place(part);return Globe.Hit(box,x-box.X,y-box.Y)?part:null;
    }
    bool Writes(Point at)=>view.Field is Part text&&text.Pane==Pane.Sheet==Covered&&Place(text).Contains(at.X/Zoom,at.Y/Zoom);
    protected override void OnMouseDown(MouseEventArgs e){
        base.OnMouseDown(e);Typing(false);if(e.Button!=MouseButtons.Left)return;
        float x=e.X/Zoom,y=e.Y/Zoom;
        if(Bar() is RectangleF bar&&x>=bar.X-4&&x<=bar.Right+4&&Room.Top<=y&&y<=Room.Bottom){sliding=true;SlideBar(y);return;}
        if(Covered&&!view.Sheet.Contains(x,y)){view.Leave?.Invoke();return;}
        if(Writes(e.Location)){Written?.Invoke();return;}
        if(Grip(e.Location) is Part part){held=part;last=e.Location;Cursor=Cursors.SizeAll;return;}
        if(!Covered&&y<view.Page.Top){Carry?.Invoke();return;}
        Take(this,e);
    }
    protected override void OnMouseMove(MouseEventArgs e){
        base.OnMouseMove(e);
        if(sliding){SlideBar(e.Y/Zoom);return;}
        if(held is not null){Turned?.Invoke((e.X-last.X)/Zoom,(e.Y-last.Y)/Zoom);last=e.Location;return;}
        Slide(this,e);var cursor=Writes(e.Location)?Cursors.IBeam:Grip(e.Location) is null?Cursors.Default:Cursors.Hand;if(Cursor!=cursor)Cursor=cursor;
    }
    protected override void OnMouseUp(MouseEventArgs e){base.OnMouseUp(e);sliding=dragged=false;held=null;if(down==this)down=null;}
    protected override void OnMouseDoubleClick(MouseEventArgs e){base.OnMouseDoubleClick(e);if(e.Button==MouseButtons.Left&&Grip(e.Location) is not null)Twice?.Invoke();}
    /// <summary>The thin bar on the right that shows how far a page goes on; null when all of it is seen.</summary>
    internal RectangleF? Bar(){
        var room=Room;float all=Covered?view.SheetHeight:view.PageHeight;if(all<=room.Height+.5f||room.Height<=0)return null;
        float high=Math.Max(28,room.Height*room.Height/all);return new(Covered?room.Right-6:Width/Zoom-7,room.Top+(room.Height-high)*Gone/(all-room.Height),4,high);
    }
    void SlideBar(float y){
        if(Bar() is not RectangleF bar)return;
        var room=Room;float part=Math.Clamp((y-room.Top-bar.Height/2)/Math.Max(1,room.Height-bar.Height),0,1);Shift(part*(Covered?SheetMost:Most)-Gone);
    }

    // ---------- the picture ----------

    protected override void OnPaint(PaintEventArgs e){
        base.OnPaint(e);var g=e.Graphics;using(var dark=new SolidBrush(Look.Background))g.FillRectangle(dark,e.ClipRectangle);
        var board=new Board(g,Zoom);Layer(board,e.ClipRectangle,Pane.Page);Layer(board,e.ClipRectangle,Pane.Bar);
        if(!Covered){Layer(board,e.ClipRectangle,Pane.Field);if(Bar() is RectangleF bar)board.Fill(Look.Bar,bar);}
        board.Edge(Look.Rim,new(0,0,Width/Zoom,Height/Zoom));if(!Covered)return;
        using(var veil=new SolidBrush(Look.Thin(Look.Background,view.Veil)))g.FillRectangle(veil,ClientRectangle);
        Layer(board,e.ClipRectangle,Pane.Field);Layer(board,e.ClipRectangle,Pane.Sheet);if(Bar() is RectangleF thin)board.Fill(Look.Bar,thin);
    }
    void Layer(Board board,Rectangle clip,Pane pane){
        var g=board.Graphics;var state=g.Save();if(pane is Pane.Page or Pane.Sheet)g.SetClip(board.Box(Within(pane)),CombineMode.Intersect);
        foreach(var part in view.Parts){
            if(part.Pane!=pane||part.Draw is null)continue;
            var seen=Seen(part,2);if(seen.IsEmpty||!seen.IntersectsWith(clip))continue;
            var control=part.Role!=Role.None&&keys.TryGetValue(part.Key,out var known)&&parts.TryGetValue(known,out var now)&&now==part?known:null;bool live=control is not null&&part.Enabled;
            part.Draw(board,Place(part),new(live&&over==control&&down is null,live&&down==control&&!dragged,live&&control!.Focused&&Framed));
        }
        g.Restore(state);
    }

    /// <summary>A line of a list. Windows chooses one as soon as the keyboard comes to it; here only a press chooses.</summary>
    sealed class Option : RadioButton{protected override void OnEnter(EventArgs e){}}

    /// <summary>Keeps a button of Windows from painting: its picture is a part of the window.</summary>
    sealed class Bare : NativeWindow
    {
        [StructLayout(LayoutKind.Sequential)]struct Position{public IntPtr Window,After;public int X,Y,Width,Height;public uint Flags;}
        [DllImport("user32.dll")]static extern bool ValidateRect(IntPtr window,IntPtr area);
        readonly Control control;
        internal Bare(Control control){
            this.control=control;control.HandleCreated+=(_,_)=>AssignHandle(control.Handle);control.HandleDestroyed+=(_,_)=>ReleaseHandle();if(control.IsHandleCreated)AssignHandle(control.Handle);
        }
        protected override void WndProc(ref Message m){
            switch(m.Msg){
                case 0x14:m.Result=1;return;                                  // WM_ERASEBKGND
                case 0x0F:ValidateRect(m.HWnd,IntPtr.Zero);m.Result=0;return; // WM_PAINT
                case 0x317:case 0x318:m.Result=0;return;                      // WM_PRINT and WM_PRINTCLIENT
                case 0x84 when control is Label:m.Result=-1;return;           // WM_NCHITTEST: the mouse meets what lies under a text
                case 0x46:                                                    // WM_WINDOWPOSCHANGING: a move paints nothing, the whole picture follows it
                    var place=Marshal.PtrToStructure<Position>(m.LParam);place.Flags|=0x108;Marshal.StructureToPtr(place,m.LParam,false);break;
            }
            base.WndProc(ref m);
        }
    }
}
