using System.Drawing.Drawing2D;
namespace FamilyConnect;

/// <summary>
/// The whole globe of the «Route» page, the same as in the Android application (RouteMapView.java). The line joins two places; it is not the real
/// way of the traffic. The place of the computer is only drawn: it is never saved, sent or logged.
/// </summary>
internal sealed class Globe
{
    static readonly Color Lines=Color.FromArgb(107,148,137);
    /// <summary>The ball of the drawing; every other size of the globe is given for this radius.</summary>
    const float Ball=265;const int Parts=48;
    double[]? server=Earth.Amsterdam,here;string name="",word="";RouteSign sign=RouteSign.Off;
    /// <summary>How the mouse or an animation has turned the globe; null while it stands at the server.</summary>
    Earth.Turn? turn;Earth.Turn from,to;float moved=1;
    readonly List<PointF?> way=new();
    /// <summary>What the last picture showed besides the server: the line, and the place of the computer.</summary>
    internal bool Line{get;private set;}internal bool Own{get;private set;}
    int corner=-1,beside=-1;RectangleF phone;

    /// <summary>Returns true when the globe has to turn to another place.</summary>
    internal bool Update(double[]? server,double[]? here,string name,string word,RouteSign sign,bool motion){
        bool other=this.name.Length>0&&this.name!=name||(this.here is null)!=(here is null);var before=Now;
        this.server=server;this.here=here;this.name=name;this.word=word;this.sign=sign;
        return other&&Go(before,motion);
    }
    double[]? Shown=>sign==RouteSign.Closed?null:here;
    internal Earth.Turn Now=>turn??Earth.Turn.Start(server,Shown);
    /// <summary>Back to the server: a double click or a press of the keyboard.</summary>
    internal bool Back(bool motion)=>Go(Now,motion);
    bool Go(Earth.Turn before,bool motion){
        turn=null;from=before;to=Now;
        if(!motion||from.Way(to)+Math.Abs(from.Tilt-to.Tilt)<.5)return false;
        moved=0;turn=from;return true;
    }
    internal void Drag(float dx,float dy,float height){moved=1;double step=56/(Radius(height));turn=Now.By(-dx*step,dy*step);}
    internal bool Moving=>moved<1;
    internal void Advance(float seconds){
        if(moved>=1)return;
        moved=Math.Min(1,moved+seconds*1000/(1100+6*(float)from.Way(to)));float t=moved,k=t<.5f?4*t*t*t:1-(2-2*t)*(2-2*t)*(2-2*t)/2;turn=t<1?from.Towards(to,k):null;
    }
    internal void End(){if(moved<1){moved=1;turn=null;}}
    static float Radius(float height)=>(height-14)*Ball/712;
    /// <summary>Whether the mouse is on the ball or its ring: outside of it the page scrolls.</summary>
    internal static bool Hit(RectangleF box,float x,float y){float r=Radius(box.Height),cy=14+r*326/Ball;return Math.Sqrt(Math.Pow(x-box.Width/2,2)+Math.Pow(y-cy,2))<r*314/Ball;}

    internal void Paint(Board board,RectangleF box,Color ink,float march,float wave){
        var g=board.Graphics;float z=board.Zoom,r=Radius(box.Height),k=r/Ball,cx=box.Width/2,cy=14+r*326/Ball;var now=Now;var area=board.Box(box);
        var all=g.Save();g.SetClip(area,CombineMode.Intersect);
        var size=(area.Width,area.Height);if(size.Width<=0||size.Height<=0){g.Restore(all);return;}
        if(ground is null||drawn!=size){ground?.Dispose();ground=Ground(size.Width,size.Height,box.Width,box.Height,z);drawn=size;}
        g.DrawImageUnscaled(ground,area.Location);
        g.TranslateTransform(area.X+cx*z,area.Y+cy*z);
        // From here on sizes are those of the drawing; a pen of one unit is as thin as every other line of the window.
        var middle=g.Save();g.ScaleTransform(k*z,k*z);float hair=1/k;
        Pen Pen(Color color,float alpha,float width)=>new(Look.Thin(color,alpha),width*hair);
        using(var pen=Pen(Lines,.16f,1))foreach(var row in Earth.Net){
            var line=new List<PointF>();
            for(int i=0;i<row.Length;i+=3){
                var (x,y,front)=now.Place(row[i],row[i+1],row[i+2]);
                if(front<0){if(line.Count>1)g.DrawLines(pen,line.ToArray());line.Clear();}else line.Add(new(x*Ball,y*Ball));
            }
            if(line.Count>1)g.DrawLines(pen,line.ToArray());
        }
        using(var land=Land(now,r*z,sign==RouteSign.Offline?.34f:.58f)){g.Restore(middle);g.DrawImageUnscaled(land,-land.Width/2,-land.Height/2);middle=g.Save();g.ScaleTransform(k*z,k*z);}
        bool known=server is not null&&sign!=RouteSign.Closed;float shown=0,sx=0,sy=0;
        if(known){var (x,y,front)=now.Place((float)server![0],(float)server[1],(float)server[2]);shown=Math.Clamp(front*6,0,1);sx=x*Ball;sy=y*Ball;}
        if(shown>0){
            float across=MathF.Sqrt(Math.Max(0,Ball*Ball-sy*sy)),along=MathF.Sqrt(Math.Max(0,Ball*Ball-sx*sx));using var pen=Pen(ink,.45f*shown,1);
            void Line(float x,float y,float x2,float y2){if(x2>x||y2>y)g.DrawLine(pen,x,y,x2,y2);}
            Line(-across,sy,sx-26,sy);Line(sx+26,sy,across,sy);Line(sx,-along,sx,sy-30);Line(sx,sy+30,sx,along);
        }
        using(var pen=Pen(Lines,.45f,1))g.DrawEllipse(pen,-273,-273,546,546);
        var ring=g.Save();g.RotateTransform((float)-now.Lon);
        using(var pen=Pen(Lines,.5f,1)){g.DrawEllipse(pen,-302,-302,604,604);for(int a=5;a<360;a+=10)Ray(pen,a,302,308);}
        using(var pen=Pen(Lines,1,1))for(int a=0;a<360;a+=10)Ray(pen,a,302,314);
        for(int a=0;a<360;a+=30){Look.Put(g,a+"°",Face.Regular,9.5f*hair,Look.Muted,0,-326,1);g.RotateTransform(30);}
        g.Restore(ring);
        using(var amber=new SolidBrush(Look.Amber))g.FillPath(amber,Look.Shape("M0 -296L-9 -278H9Z"));
        foreach(var (w,h) in new[]{(228,20),(244,23)}){using var pen=Pen(Lines,.7f,1);g.DrawArc(pen,-w,160-h,2*w,2*h,0,180);}
        using(var pen=Pen(Lines,.45f,1))for(int a=2;a<180;a+=4){float x=MathF.Cos(a*MathF.PI/180),y=MathF.Sin(a*MathF.PI/180);g.DrawLine(pen,228*x,160+20*y,244*x,160+23*y);}
        void Ray(Pen pen,int angle,float a,float b){float x=MathF.Cos(angle*MathF.PI/180),y=MathF.Sin(angle*MathF.PI/180);g.DrawLine(pen,a*x,a*y,b*x,b*y);}
        g.Restore(middle);
        // The route is drawn in units of the window around the middle of the ball.
        way.Clear();phone=RectangleF.Empty;Line=Own=false;
        if(known){
            sx*=k;sy*=k;var place=Shown;float w=box.Width,h=box.Height;
            if(place is not null){
                var arc=Earth.Way(place,server!,Parts,.13);
                for(int i=0;i<=Parts;i++){var (x,y,front)=now.Place(arc[i*3],arc[i*3+1],arc[i*3+2]);way.Add(front>0||x*x+y*y>1?new PointF(x*r,y*r):null);}
                Route(board,ink,march,cx,cy,w,h);
                var (px,py,near)=now.Place((float)place[0],(float)place[1],(float)place[2]);float there=Math.Clamp(near*6,0,1);
                if(there>0){Beside(px*r,py*r,sx,sy,cx,cy,w,h);Computer(board,px*r,py*r,there);Own=true;}
            }
            if(shown>0){Corner(sx,sy,cx,cy,w,h);Server(board,ink,sx,sy,shown,wave);}
        }
        g.Restore(all);
    }
    Bitmap? ground;(int,int) drawn;
    /// <summary>What does not turn: the light behind the globe, the table, its beam and the sea.</summary>
    static Bitmap Ground(int width,int height,float w,float h,float z){
        float r=Radius(h),k=r/Ball,cx=w/2,cy=14+r*326/Ball,hair=1/k;Color edge=Color.FromArgb(20,44,40);
        var picture=Pixels.Shade(width,height,(x,y)=>{float a=(x/z-w/2)/(w*.72f),b=(y/z-h*.45f)/(h*.66f);return Pixels.Blend(MathF.Sqrt(a*a+b*b),(0,edge),(.46f,Look.Surface),(1,Look.Background));});
        using var g=Graphics.FromImage(picture);Look.Smooth(g);g.TranslateTransform(cx*z,cy*z);g.ScaleTransform(k*z,k*z);
        Pen Pen(Color color,float alpha)=>new(Look.Thin(color,alpha),hair);
        void Path(string code,Color color,float alpha){using var pen=Pen(color,alpha);g.DrawPath(pen,Look.Shape(code));}
        var table=g.Save();g.TranslateTransform(0,-14);
        using(var dark=new SolidBrush(Color.FromArgb(13,28,26)))g.FillPath(dark,Look.Shape("M-440 372L-240 292H240L440 372L262 452H-262Z"));
        Path("M-440 372L-240 292H240L440 372L262 452H-262Z",Look.Frame,1);Path("M-440 372V396L-262 476H262L440 396V372M-262 452V476M262 452V476",Look.Frame,1);
        using(var pale=new SolidBrush(Look.Thin(Look.Mint,.05f)))g.FillPath(pale,Look.Shape("M-392 372L-214 304H214L392 372L234 438H-234Z"));
        Path("M-392 372L-214 304H214L392 372L234 438H-234Z",Lines,.7f);
        foreach(var (a,b,alpha) in new[]{(250,42,.5f),(196,32,.7f),(96,15,.5f)}){using var pen=Pen(Lines,alpha);g.DrawEllipse(pen,-a,370-b,2*a,2*b);}
        Path("M-392 372H392M0 304V438",Lines,.25f);
        using(var beam=new GraphicsPath())using(var fade=new LinearGradientBrush(new RectangleF(-200,216,400,188),Look.Thin(Look.Mint,0),Look.Thin(Look.Mint,.13f),90f)){
            beam.AddArc(-196,338,392,64,180,-180);beam.AddLine(196,370,150,218);beam.AddLine(150,218,-150,218);beam.CloseFigure();g.FillPath(fade,beam);
        }
        g.Restore(table);
        foreach(var (a,b) in new[]{(228,20),(244,23)}){using var pen=Pen(Lines,.35f);g.DrawArc(pen,-a,160-b,2*a,2*b,180,180);}
        // The sea is a little lighter where the light falls on it; its edge is counted by the part of the pixel that lies inside.
        int side=(int)MathF.Ceiling(r*z)+1;
        using(var sea=Pixels.Shade(2*side,2*side,(x,y)=>{
            x-=side;y-=side;float gone=Math.Clamp(r*z-MathF.Sqrt(x*x+y*y)+.5f,0,1),a=x/(k*z)+42,b=y/(k*z)+85;
            return gone<=0?Color.Transparent:Look.Thin(Pixels.Blend(MathF.Sqrt(a*a+b*b)/413,(0,Look.Chosen),(.7f,Look.Surface),(1,edge)),gone);
        })){g.ResetTransform();g.TranslateTransform(cx*z,cy*z);g.DrawImageUnscaled(sea,-side,-side);}
        using(var pen=new Pen(Lines,z))g.DrawEllipse(pen,-r*z,-r*z,2*r*z,2*r*z);
        return picture;
    }
    /// <summary>The dots of the land on the side that is turned to the reader.</summary>
    static Bitmap Land(Earth.Turn now,float r,float alpha){
        int side=(int)MathF.Ceiling(r)+1,size=2*side;var cover=new float[size*size];var dots=Earth.Dots;float half=1.35f*.8862f*r/Ball;
        for(int i=0;i<dots.Length;i+=3){var (x,y,front)=now.Place(dots[i],dots[i+1],dots[i+2]);if(front>.09f)Pixels.Dot(cover,size,size,side+x*r,side+y*r,half);}
        return Pixels.Cover(cover,size,size,Look.Thin(Look.Mint,alpha));
    }
    void Route(Board board,Color ink,float march,float cx,float cy,float w,float h){
        if(sign is not (RouteSign.Connecting or RouteSign.Connected or RouteSign.Failed))return;
        float z=board.Zoom;using var pen=new Pen(ink,1.7f*z);
        if(sign!=RouteSign.Connected){pen.DashPattern=sign==RouteSign.Connecting?new[]{6/1.7f,4/1.7f}:new[]{2/1.7f,4/1.7f};pen.DashOffset=sign==RouteSign.Connecting?(10-march%10)/1.7f:0;}
        var line=new List<PointF>();using var path=new GraphicsPath();
        foreach(var point in way.Append(null)){if(point is PointF p)line.Add(new(p.X*z,p.Y*z));else{if(line.Count>1){path.StartFigure();path.AddLines(line.ToArray());}line.Clear();}}
        if(path.PointCount>1){board.Graphics.DrawPath(pen,path);Line=true;}
        if(sign!=RouteSign.Failed)return;
        // The cross stands on the part of the line that is seen, when the line is long enough for it.
        var seen=way.Where(p=>p is not null).Select(p=>p!.Value).ToList();while(seen.Count>1&&!(seen[0].X+cx>0&&seen[0].X+cx<w&&seen[0].Y+cy>0&&seen[0].Y+cy<h))seen.RemoveAt(0);
        if(seen.Count<2||Math.Sqrt(Math.Pow(seen[^1].X-seen[0].X,2)+Math.Pow(seen[^1].Y-seen[0].Y,2))<56)return;
        var at=seen[(int)MathF.Round((seen.Count-1)*.38f)];FlatMap.Cross(board,at.X,at.Y,9,3.5f,1.5f,Look.Background);
    }
    /// <summary>How many points of the line a box would hide; a box outside of the frame is the worst.</summary>
    float Points(RectangleF box){box.Inflate(1.5f,1.5f);return way.Count(p=>p is PointF q&&box.Contains(q));}
    float Hides(RectangleF box,float cx,float cy,float w,float h)=>Points(box)+(box.Left+cx<4||box.Right+cx>w-4||box.Top+cy<1||box.Bottom+cy>h-1?100:0);
    static float Plate(string name)=>Look.Width(name,Face.Regular,13)+13;
    const float PlateHigh=23,Rise=PlateHigh/2+18.5f;
    /// <summary>The corner beside the server where its name hides neither the line nor the computer. While the globe is being turned the name stays where it is until another corner is really better.</summary>
    void Corner(float x,float y,float cx,float cy,float w,float h){
        float wide=Plate(name),least=float.MaxValue;int best=0,now=turn is null?-1:corner;
        for(int i=0;i<4;i++){
            bool right=i<2,above=i%2==0;var box=new RectangleF(right?x+27:x-27-wide,y+(above?-Rise:Rise)-PlateHigh/2,wide,PlateHigh);float cost=(i==now?0:.1f+i*.1f)+Hides(box,cx,cy,w,h);
            cost+=.4f*Points(RectangleF.FromLTRB(right?x+7:x-27,above?y-Rise:y+9,right?x+27:x-7,above?y-9:y+Rise));
            if(phone.IntersectsWith(box))cost+=50;
            if(cost<least){least=cost;best=i;}
        }
        corner=best;
    }
    /// <summary>The word of the computer: 0 to the right of its mark, 1 to the left, 2 below, 3 above.</summary>
    void Beside(float x,float y,float serverX,float serverY,float cx,float cy,float w,float h){
        float wide=Look.Width(word,Face.Regular,12),least=float.MaxValue;int outer=x<serverX?1:0,best=0,now=turn is null?-1:beside,turnNumber=0;
        foreach(int at in new[]{2,outer,1-outer,3}){
            float left=x+(at==0?17:at==1?-17-wide:-wide/2),line=y+(at<2?4:at==2?25:-16);var box=RectangleF.FromLTRB(left,line-9,left+wide,line+4);float cost=(at==now?0:.1f+.1f*turnNumber++)+Hides(box,cx,cy,w,h);
            if(box.IntersectsWith(new(serverX-9,serverY-11,18,22)))cost+=50;
            if(cost<least){least=cost;best=at;phone=RectangleF.Union(new(x-12,y-12,24,24),box);}
        }
        beside=best;
    }
    void Computer(Board board,float x,float y,float shown){
        var g=board.Graphics;float z=board.Zoom;Color light=Look.Thin(Look.Text,shown);
        using(var pen=new Pen(Look.Thin(Look.Text,.7f*shown),z){DashPattern=new[]{2f,3f}})g.DrawEllipse(pen,(x-12)*z,(y-12)*z,24*z,24*z);
        using(var dark=new SolidBrush(Look.Thin(Look.Background,shown)))g.FillRectangle(dark,(x-6.5f)*z,(y-5.5f)*z,13*z,8.5f*z);
        board.Sign("M-6.5 -5.5H6.5V3H-6.5ZM-3.5 5.5H3.5M0 3V5.5",light,1,x,y,1,1);
        float wide=Look.Width(word,Face.Regular,12),left=x+(beside==0?17:beside==1?-17-wide:-wide/2),line=y+(beside<2?4:beside==2?25:-16);
        // A dark edge round the letters keeps the word apart from the lines of the globe.
        using(var path=new GraphicsPath())using(var edge=new Pen(Look.Thin(Look.Surface,shown),5*z){LineJoin=LineJoin.Round}){
            var font=Look.Font(Face.Regular,12*z);path.AddString(word,font.FontFamily,0,12*z,new PointF(left*z,(line-12*.950195f)*z),StringFormat.GenericTypographic);g.DrawPath(edge,path);
        }
        Look.Put(g,word,Face.Regular,12*z,light,left*z,line*z);
    }
    void Server(Board board,Color ink,float x,float y,float shown,float wave){
        var g=board.Graphics;float z=board.Zoom;ink=Look.Thin(ink,shown);
        if(wave>=0){float gone=1-(1-wave)*(1-wave);board.Ring(Look.Thin(ink,.9f*(1-gone)*shown),1,x,y,12*(1+1.6f*gone));}
        const string Six="M0 -11.5L10 -5.75V5.75L0 11.5L-10 5.75V-5.75Z";board.Solid(Six,Look.Thin(sign==RouteSign.Connected?Look.Mint:Look.Background,.92f*shown),x,y,1,1);board.Sign(Six,ink,1.2f,x,y,1,1);
        string mark=sign switch{RouteSign.Connected=>"M-4.5 0L-1.5 3.5L5 -3.5",RouteSign.Connecting=>"M-5.1 0H-3.9M-.6 0H.6M3.9 0H5.1",RouteSign.Failed=>"M-3.5 -3.5L3.5 3.5M3.5 -3.5L-3.5 3.5",RouteSign.Offline=>"M-4 0H4",_=>"M-2.5 0A2.5 2.5 0 1 1 2.5 0A2.5 2.5 0 1 1 -2.5 0"};
        board.Sign(mark,sign==RouteSign.Connected?Look.Thin(Look.Background,shown):ink,1.6f,x,y,1,1);
        int side=corner<2?1:-1;float rise=corner%2==0?Rise:-Rise,wide=Plate(name),left=side>0?x+27:x-27-wide,top=y-rise-PlateHigh/2;
        using(var pen=new Pen(ink,z))g.DrawLines(pen,new[]{new PointF((x+side*7)*z,(y+(rise>0?-9:9))*z),new((x+side*18)*z,(y-rise)*z),new((x+side*27)*z,(y-rise)*z)});
        var plate=new RectangleF(left*z,top*z,wide*z,PlateHigh*z);using(var dark=new SolidBrush(Look.Thin(Look.Background,shown)))g.FillRectangle(dark,plate);using(var pen=new Pen(ink,z))g.DrawRectangle(pen,plate.X,plate.Y,plate.Width,plate.Height);
        board.Text(name,Face.Regular,13,sign==RouteSign.Offline?Look.Thin(Look.Text,shown):ink,left+wide/2,top+PlateHigh/2,1);
    }
}
