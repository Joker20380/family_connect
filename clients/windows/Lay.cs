namespace FamilyConnect;

/// <summary>One line of a list: a title, a note under it, a sign on the left and something on the right.</summary>
internal sealed class Row
{
    internal string Key="",Title="",Note="",Hint="";internal Color Ink=Look.Text,NoteInk=Look.Muted;
    /// <summary>A sign and its size, or the lamp of a choice.</summary>
    internal string Icon="";internal float IconSize=22;internal Color IconInk=Look.Mint;internal bool Lamp;
    /// <summary>The right side: an arrow, an underlined word, a switch or a picture of its own.</summary>
    internal bool Arrow,Switch;internal string Link="";internal float Knob=-1,SideWidth,SideGap=13;internal Action<Board,float,float>? Side;internal string SideMark="";
    internal float High=54;internal Role Role;internal bool On,Enabled=true;internal Action? Press;
}

/// <summary>What a button is for: the main step of a page, a usual one, one that needs attention, or the way out of a connection.</summary>
internal enum Tone{Go,Plain,Amber,Mint}

/// <summary>Puts the parts of a page or of a sheet one under another, in the sizes of the approved look.</summary>
internal sealed class Lay
{
    internal const float Left=10,Width=360,Inner=25,Room=330,Edge=355,Gap=8;
    /// <summary>The letters of a button stand a little apart.</summary>
    const float Apart=.02f;
    readonly View view;readonly Pane pane;int count,frame=-1;float top;Color border;bool first;
    /// <summary>The height that has been reached.</summary>
    internal float Y;
    internal Lay(View view,Pane pane,float y){this.view=view;this.pane=pane;Y=y;}

    internal Part Part(string key,RectangleF box,Action<Board,RectangleF,Touch>? draw,string mark="",Role role=Role.None,string say="",Action? press=null){
        var part=new Part{Key=key.Length>0?key:$"{pane}-{count++}",Pane=pane,Box=box,Draw=draw,Mark=mark,Role=role,Say=say,Press=press};view.Parts.Add(part);return part;
    }
    static string Mark(params object[] all)=>string.Join('|',all.Select(one=>one is Color ink?ink.ToArgb().ToString("x8"):one.ToString()));

    // ---------- words ----------

    /// <summary>One line of text whose middle is at this height. align: 0 begins at x, 1 stands in the middle of it, 2 ends there. A long line gets smaller, but not below the smallest size.</summary>
    internal Part Words(string key,string text,Face face,float size,Color ink,float x,float middle,int align=0,float room=Room,float smallest=0,Role role=Role.Text,string? say=null){
        float wide=Look.Width(text,face,size);if(wide>room&&smallest>0){size=Math.Max(smallest,size*room/wide);wide=Look.Width(text,face,size);}
        float left=align==0?x:align==1?x-wide/2:x-wide;float letters=size;
        var part=Part(key,new(left,middle-size*.7f,Math.Max(1,wide),size*1.4f),(board,box,_)=>board.Text(text,face,letters,ink,box.X,box.Y+letters*.7f),Mark(text,ink,size),role,say??text);
        part.Need=wide;part.Has=room;return part;
    }
    /// <summary>A text of several lines; returns how many there are.</summary>
    internal int Lines(string key,string text,Face face,float size,float step,Color ink,float x,float y,float room=Room,int align=0){
        if(text.Length==0)return 0;
        var lines=Look.Wrap(text,face,size,room);
        var part=Part(key,new(x,y,room,step*lines.Count),(board,box,_)=>board.Lines(lines,face,size,step,ink,align==0?box.X:align==1?box.X+box.Width/2:box.Right,box.Y,align),Mark(text,ink,size),Role.Text,text);
        part.Need=lines.Max(line=>Look.Width(line,face,size));part.Has=room;return lines.Count;
    }

    // ---------- frames ----------

    /// <summary>Begins a frame: everything up to the next Close lies inside it.</summary>
    internal void Open(Color? edge=null){frame=view.Parts.Count;top=Y;border=edge??Look.Frame;Y+=1;first=true;}
    internal void Close(){
        Y+=1;var ink=border;
        view.Parts.Insert(frame,new Part{Key=$"{pane}-frame-{count++}",Pane=pane,Box=new(Left,top,Width,Y-top),Mark=ink.ToArgb().ToString("x8"),Draw=(board,box,_)=>{board.Fill(Look.Surface,box);board.Edge(ink,box);}});
        frame=-1;Y+=Gap;
    }
    /// <summary>A thin line across the frame.</summary>
    internal void Rule(){float at=Y;Part("",new(Left+1,at,Width-2,1),(board,box,_)=>board.Across(Look.Line,box.X,box.Y,box.Width));Y+=1;first=true;}
    internal void Heading(string text){Words("",text,Face.Regular,12,Look.Amber,Inner,Y+20.7f);Y+=35.4f;first=false;}
    /// <summary>A paragraph with this much room above and below it.</summary>
    internal void Text(string text,float above=0,float below=12,float size=13,Color? ink=null,string key="",int align=0){
        if(text.Length==0)return;
        Y+=above;Y+=Lines(key,text,Face.Regular,size,size*1.45f,ink??Look.Text,Inner,Y,Room,align)*size*1.45f+below;first=false;
    }

    /// <summary>The place of the one text field of the window.</summary>
    internal void Field(RectangleF box,Action<Board,RectangleF,Touch> draw)=>view.Field=Part("link",box,draw);

    // ---------- things to press ----------

    /// <summary>A line of a list. From the second one on a thin line divides it from what stands above.</summary>
    internal Part Row(Row row){
        if(!first){float at=Y;Part("",new(Left+1,at,Width-2,1),(board,box,_)=>board.Across(Look.Line,box.X,box.Y,box.Width));}
        float line=first?0:1,sign=row.Lamp?20:row.Icon.Length>0?row.IconSize:0,x=Inner+(sign>0?sign+13:0);
        float link=row.Link.Length>0?Look.Width(row.Link,Face.Regular,13):0,side=row.Arrow?16:row.Switch?46:link>0?link:row.SideWidth,room=Edge-x-(side>0?side+row.SideGap:0);
        var title=Look.Wrap(row.Title,Face.Regular,14.5f,room);var note=row.Note.Length==0?new List<string>():Look.Wrap(row.Note,Face.Regular,12,room);
        float words=title.Count*19.575f+note.Count*16.8f,high=Math.Max(row.High,line+16+words),knob=row.Knob<0?row.On?1:0:row.Knob;first=false;
        Color Dim(Color ink)=>row.Enabled?ink:Look.Thin(ink,.45f);
        var part=Part(row.Key,new(Left+1,Y+line,Width-2,high-line),(board,box,touch)=>{
            if(row.Lamp&&row.On)board.Fill(Look.Chosen,box);else if(touch.Over||touch.Down)board.Fill(Look.Over(Look.Chosen,touch.Down?.8f:.55f,Look.Surface),box);
            float middle=box.Y+box.Height/2,up=middle-words/2;
            if(row.Lamp)board.Lamp(Inner,middle,20,row.On);else if(sign>0)board.Sign(row.Icon,Dim(row.IconInk),row.IconSize<22?1.2f:1,Inner,middle-sign/2,sign);
            board.Lines(title,Face.Regular,14.5f,19.575f,Dim(row.Ink),x,up);board.Lines(note,Face.Regular,12,16.8f,Dim(row.NoteInk),x,up+title.Count*19.575f);
            if(row.Arrow)board.Sign(Look.Next,Dim(Look.Mint),1.2f,Edge-16,middle-8,16);
            else if(row.Switch)board.Switch(Edge-46,middle,46,knob,row.Enabled);
            else if(link>0){board.Text(row.Link,Face.Regular,13,Dim(Look.Mint),Edge,middle,2);board.Across(Dim(Look.Mint),Edge-link,middle+9,link);}
            row.Side?.Invoke(board,Edge-row.SideWidth,middle);
            if(touch.Focus)Focus(board,box);
        },Mark(row.Title,row.Note,row.Ink,row.NoteInk,row.IconInk,row.Link,knob,row.SideMark),row.Role,row.Title,row.Press);
        part.Hint=row.Hint.Length>0?row.Hint:row.Note;part.On=row.On;part.Enabled=row.Enabled;part.Has=room;
        part.Need=title.Concat(new[]{""}).Max(one=>Look.Width(one,Face.Regular,14.5f));if(note.Count>0)part.Need=Math.Max(part.Need,note.Max(one=>Look.Width(one,Face.Regular,12)));
        Y+=high;return part;
    }
    /// <summary>A button over the whole width of the frame.</summary>
    internal Part Key(string key,string text,Tone tone,Action press,bool enabled=true,float above=0,float below=14){
        Y+=above;Color ink=tone switch{Tone.Plain=>Look.Text,Tone.Amber=>Look.Amber,_=>Look.Mint},edge=tone==Tone.Plain?Look.Frame:ink;
        var part=Part(key,new(Inner,Y,Room,48),(board,box,touch)=>{
            Color back=tone==Tone.Go?touch.Over||touch.Down?Color.FromArgb(0x17,0x40,0x2f):Look.Fill:touch.Over||touch.Down?Look.Chosen:Look.Surface;
            if(!enabled)back=Look.Surface;
            board.Fill(back,box);board.Edge(enabled?edge:Look.Line,box);board.Text(text,Face.Regular,14,enabled?ink:Look.Thin(ink,.45f),box.X+box.Width/2,box.Y+24,1,Apart);if(touch.Focus)Focus(board,box);
        },Mark(text,ink),Role.Button,text,press);
        part.Enabled=enabled;part.Need=Look.Width(text,Face.Regular,14,Apart);part.Has=Room-32;Y+=48+below;first=false;return part;
    }
    /// <summary>An underlined word that can be pressed in the middle of a text.</summary>
    internal Part Link(string key,string text,float size,float x,float middle,Action press){
        float wide=Look.Width(text,Face.Regular,size);
        return Part(key,new(x-6,middle-24,wide+12,48),(board,box,touch)=>{
            float line=box.Y+24;board.Text(text,Face.Regular,size,touch.Over?Look.Text:Look.Mint,box.X+6,line);board.Across(touch.Over?Look.Text:Look.Mint,box.X+6,line+size*.65f,wide);if(touch.Focus)Focus(board,new(box.X,line-13,box.Width,26));
        },Mark(text,size),Role.Button,text,press);
    }
    /// <summary>The frame of the keyboard.</summary>
    internal static void Focus(Board board,RectangleF box){board.Edge(Look.Text,box);board.Edge(Look.Text,new(box.X+1,box.Y+1,box.Width-2,box.Height-2));}
}
