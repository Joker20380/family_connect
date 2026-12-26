using System.Drawing.Drawing2D;
namespace FamilyConnect;

/// <summary>What the map and the globe say about the VPN. Every state has its own sign and its own line, not only a colour.</summary>
internal enum RouteSign{Off,Connecting,Connected,Failed,Offline,Closed}

/// <summary>
/// The Earth of the route, the same as in the Android application (Globe.java): places, the land and turning. A place is a point of a ball of
/// radius 1: x points to 90 degrees east, y to the North Pole, z to Greenwich on the equator.
/// </summary>
internal static class Earth
{
    const double D=Math.PI/180;
    /// <summary>The centre of the city. All servers of Amsterdam share this mark and differ by the name beside it.</summary>
    internal static readonly double[] Amsterdam=At(4.9,52.37);
    static float[]? dots;static double[][]? shores;static float[][]? net;
    internal static float[] Dots=>dots??=Land(Read("land-dots.bin"));
    internal static double[][] Shores=>shores??=Outline(Read("coast.bin"));
    internal static float[][] Net=>net??=Grid(20,8);
    static byte[] Read(string name){using var stream=typeof(Earth).Assembly.GetManifestResourceStream("FamilyConnect.Maps."+name)!;var data=new byte[stream.Length];stream.ReadExactly(data);return data;}

    internal static double[] At(double lon,double lat)=>new[]{Math.Cos(lat*D)*Math.Sin(lon*D),Math.Sin(lat*D),Math.Cos(lat*D)*Math.Cos(lon*D)};
    internal static double Longitude(double[] place)=>Math.Atan2(place[0],place[2])/D;
    internal static double Latitude(double[] place)=>Math.Asin(Math.Clamp(place[1],-1,1))/D;
    static double Dot(double[] a,double[] b)=>a[0]*b[0]+a[1]*b[1]+a[2]*b[2];
    /// <summary>Where a server stands: the two built-in servers in Amsterdam, a server of the signed list where the list says; null when nobody has confirmed its city: the window does not guess.</summary>
    internal static double[]? Server(string? target)=>target is "nl" or "nl-amsterdam-1" or "nl-amsterdam-2"?Amsterdam:ServerList.Current.Find(target) is {} listed?At(listed.Longitude,listed.Latitude):null;

    /// <summary>Dots of the land: rows 1.35 degrees apart from south to north, one bit for each dot.</summary>
    static float[] Land(byte[] bits){
        var found=new List<float>();int index=0;
        for(int row=-66;row<=66;row++){
            double lat=row*1.35;int count=Math.Max(1,(int)Math.Floor(360*Math.Cos(lat*D)/1.35+.5));
            for(int k=0;k<count;k++,index++)if((bits[index>>3]>>(index&7)&1)!=0)foreach(double v in At(-180+(k+Math.Abs(row%2)/2.0)*360/count,lat))found.Add((float)v);
        }
        return found.ToArray();
    }
    /// <summary>Shores of the whole Earth: closed rings of longitude and latitude. A land on the 180th meridian goes on past it.</summary>
    static double[][] Outline(byte[] data){
        var rings=new List<double[]>();int next=0;
        int Number(){int value=0,shift=0;byte part;do{part=data[next++];value|=(part&127)<<shift;shift+=7;}while(part>127);return value;}
        int Signed(){int value=Number();return (int)((uint)value>>1)^-(value&1);}
        while(next<data.Length){
            var ring=new double[Number()*2];int x=0,y=0;
            for(int i=0;i<ring.Length;i+=2){x+=Signed();y+=Signed();ring[i]=x/20.0;ring[i+1]=y/20.0;}
            rings.Add(ring);
        }
        return rings.ToArray();
    }
    static float[][] Grid(int apart,int step){
        var rows=new List<float[]>();
        for(int lon=-180;lon<180;lon+=apart)rows.Add(Enumerable.Range(0,160/step+1).SelectMany(i=>At(lon,-80+i*step)).Select(v=>(float)v).ToArray());
        for(int lat=-60;lat<=80;lat+=apart)rows.Add(Enumerable.Range(0,360/step+1).SelectMany(i=>At(-180+i*step,lat)).Select(v=>(float)v).ToArray());
        return rows.ToArray();
    }
    /// <summary>The arc of the great circle between two places. It rises above the ground in the middle; a short one is lower.</summary>
    internal static float[] Way(double[] from,double[] to,int parts,double lift){
        double turn=Math.Acos(Math.Clamp(Dot(from,to),-1,1)),full=Math.Sin(turn);var line=new float[(parts+1)*3];lift*=Math.Min(1.2,turn/D/44);
        for(int i=0;i<=parts;i++){
            double t=i/(double)parts,a=full<1e-6?1-t:Math.Sin((1-t)*turn)/full,b=full<1e-6?t:Math.Sin(t*turn)/full,up=1+lift*Math.Sin(Math.PI*t);
            for(int j=0;j<3;j++)line[i*3+j]=(float)((from[j]*a+to[j]*b)*up);
        }
        return line;
    }

    /// <summary>How the globe is turned: the longitude in the middle and the tilt of the North Pole towards the reader.</summary>
    internal readonly struct Turn
    {
        internal readonly double Lon,Tilt;readonly float cl,sl,ct,st;
        internal Turn(double lon,double tilt){Lon=lon;Tilt=tilt;cl=(float)Math.Cos(lon*D);sl=(float)Math.Sin(lon*D);ct=(float)Math.Cos(tilt*D);st=(float)Math.Sin(tilt*D);}
        /// <summary>The server stands above the middle; when the place of the computer is known, the globe stops halfway between them.</summary>
        internal static Turn Start(double[]? server,double[]? here){
            var city=server??Amsterdam;double lon=Longitude(city),by=4;
            if(here is not null)by=Math.Clamp(Short(Longitude(here)-lon)/2,-65,65);
            double a=city[1],b=Math.Sqrt(city[0]*city[0]+city[2]*city[2])*Math.Cos(by*D),tilt=(Math.Acos(Math.Min(1,.45/Math.Sqrt(a*a+b*b)))-Math.Atan2(b,a))/D;
            return new(lon+by,Math.Clamp(tilt,-14,40));
        }
        static double Short(double by)=>((by%360+540)%360)-180;
        /// <summary>Part of the way to another turn, by the short side.</summary>
        internal Turn Towards(Turn to,double part)=>new(Lon+Short(to.Lon-Lon)*part,Tilt+(to.Tilt-Tilt)*part);
        internal double Way(Turn to)=>Math.Abs(Short(to.Lon-Lon));
        /// <summary>Turns the globe by hand; the poles never go over the edge.</summary>
        internal Turn By(double lon,double tilt)=>new(Lon+lon,Math.Clamp(Tilt+tilt,-60,80));
        /// <summary>Right, down and towards the reader.</summary>
        internal (float x,float y,float front) Place(float x,float y,float z){float f=z*cl+x*sl;return (x*cl-z*sl,st*f-ct*y,st*y+ct*f);}
    }
}

/// <summary>The flat map of the main screen: the world, its land in small dots on a sea as dark as the window, and the round dots of the route.</summary>
internal sealed class FlatMap
{
    const float Step=2.3f,Row=Step*.8660254f;
    Bitmap? ground;(int width,int height,bool dark) drawn;
    /// <summary>What the last picture showed besides the server: the dots of the route, and the place of the computer.</summary>
    internal bool Line{get;private set;}internal bool Own{get;private set;}
    /// <summary>x and y of the first dot of the land, of the second one and so on, for a map of this width; rows below the height are left out.</summary>
    internal static List<float> Land(double[][] rings,float width,float height,float shown){
        int rows=(int)Math.Ceiling(Math.Min(height,shown)/Row);double turn=width/Step;var cuts=new List<double>[rows];for(int i=0;i<rows;i++)cuts[i]=new();
        foreach(var ring in rings)for(int i=0,before=ring.Length-2;i<ring.Length;before=i,i+=2){
            double from=(85-ring[before+1])/145*height/Row,to=(85-ring[i+1])/145*height/Row;
            // This piece of the shore crosses the rows between its two ends.
            for(int at=(int)Math.Max(0,Math.Ceiling(Math.Min(from,to)));at<rows&&at<Math.Max(from,to);at++){
                double x=(ring[before]+(at-from)/(to-from)*(ring[i]-ring[before])+180)/360*turn-(at&1)/2.0;
                // What goes on past one edge of the map comes in at the other.
                cuts[at].Add(x);cuts[at].Add(x+turn);
            }
        }
        var dots=new List<float>();
        for(int at=0;at<rows;at++){
            cuts[at].Sort();double shift=(at&1)/2.0;int last=(int)Math.Ceiling(turn-shift)-1;
            for(int k=0;k+1<cuts[at].Count;k+=2)for(int dot=(int)Math.Max(0,Math.Ceiling(cuts[at][k]));dot<=Math.Min(last,Math.Floor(cuts[at][k+1]));dot++){dots.Add((float)((dot+shift)*Step));dots.Add(at*Row);}
        }
        return dots;
    }
    static float MapWidth(RectangleF box)=>box.Width-10;
    static float MapHeight(RectangleF box)=>MapWidth(box)*145/360;
    /// <summary>The whole world stands in the middle of its frame. A lower frame shows a strip of it, from 80 degrees north.</summary>
    static float Top(RectangleF box){float high=MapHeight(box);return high<=box.Height?(box.Height-high)/2:5-5f/145*high;}
    internal static PointF Spot(RectangleF box,double[] place)=>new(box.X+5+(float)((Earth.Longitude(place)+180)/360*MapWidth(box)),box.Y+Top(box)+(float)((85-Earth.Latitude(place))/145*MapHeight(box)));

    /// <summary>wave: 0 to 1 while a wave goes round a server that has just been chosen, otherwise below 0; march: how far the dots of a connection have gone.</summary>
    internal void Paint(Board board,RectangleF box,RouteSign sign,double[]? server,double[]? here,Color ink,float march,float wave,bool over){
        var g=board.Graphics;float z=board.Zoom;var area=board.Box(box);if(area.Width<=0||area.Height<=0)return;
        var want=(area.Width,area.Height,sign==RouteSign.Offline);
        if(ground is null||drawn!=want){ground?.Dispose();ground=Ground(box,z,want);drawn=want;}
        g.DrawImageUnscaled(ground,area.Location);Line=Own=false;
        if(over){using var light=new SolidBrush(Look.Thin(Look.Mint,.05f));g.FillRectangle(light,area);}
        if(server is null||sign==RouteSign.Closed)return;
        var state=g.Save();g.SetClip(area,CombineMode.Intersect);var to=Spot(box,server);
        if(here is not null){
            var from=Spot(box,here);var line=sign==RouteSign.Offline?Look.Amber:ink;
            if(sign is RouteSign.Connecting or RouteSign.Connected or RouteSign.Failed){Way(board,box,from,to,line,march,sign==RouteSign.Failed);Line=true;}
            board.Disc(line,from.X,from.Y,4);Own=true;
        }
        if(wave>=0){float gone=1-(1-wave)*(1-wave);board.Ring(Look.Thin(Look.Amber,.9f*(1-gone)),1,to.X,to.Y,6*(1+1.6f*gone));}
        board.Disc(Look.Amber,to.X,to.Y,4);g.Restore(state);
    }
    static Bitmap Ground(RectangleF box,float z,(int width,int height,bool dark) size){
        var picture=new Bitmap(size.width,size.height,System.Drawing.Imaging.PixelFormat.Format32bppPArgb);using var g=Graphics.FromImage(picture);Look.Smooth(g);g.Clear(Look.Background);
        float w=MapWidth(box),h=MapHeight(box),top=Top(box);
        using(var pen=new Pen(Look.Thin(Look.Frame,.18f),.5f*z)){
            for(float x=0;x<w;x+=16)g.DrawLine(pen,(5+x)*z,top*z,(5+x)*z,(top+h)*z);
            for(float y=0;y<h;y+=16)g.DrawLine(pen,5*z,(top+y)*z,(5+w)*z,(top+y)*z);
        }
        // The land is as bright as on the map of the earlier programs; a round dot covers so much of its square.
        var ink=Look.Thin(Look.LogoMint,(size.dark?.28f:.47f)*.785f*Dot(z).light);
        using var land=Pixels.Cover(Dots(Land(Earth.Shores,w,h,box.Height-top+2),5,top,z,size.width,size.height),size.width,size.height,ink);g.DrawImageUnscaled(land,0,0);
        return picture;
    }
    /// <summary>
    /// A dot of the land is one unit wide. side: how many whole pixels that is; light: how much brighter it is instead of what is rounded away, so that
    /// the land is the same on every screen.
    /// </summary>
    internal static (int side,float light) Dot(float z){int side=Math.Max(1,(int)MathF.Floor(z+.5f));return (side,z*z/(side*side));}
    /// <summary>How much of every pixel the land covers. A dot stands exactly on whole pixels, so all dots are equally bright and none is blurred.</summary>
    internal static float[] Dots(List<float> land,float left,float top,float z,int width,int height){
        var cover=new float[width*height];int side=Dot(z).side;float half=side/2f,shift=side%2==1?.5f:0;
        for(int i=0;i<land.Count;i+=2)Pixels.Dot(cover,width,height,MathF.Floor((left+land[i])*z)+shift,MathF.Floor((top+land[i+1])*z)+shift,half);
        return cover;
    }
    /// <summary>Round dots from the computer to the server; after a failure there is a cross in the middle.</summary>
    static void Way(Board board,RectangleF box,PointF from,PointF to,Color ink,float march,bool broken){
        float top=Math.Min(from.Y,to.Y)-(box.Height+2)*.16f;
        PointF On(float t){float u=1-t,a=u*u*u,b=3*u*u*t,c=3*u*t*t,d=t*t*t;return new(a*from.X+b*from.X+c*to.X+d*to.X,a*from.Y+b*top+c*top+d*to.Y);}
        // The curve is walked in small steps; every ten units there is a dot.
        float gone=0,next=march%10;var last=from;if(next<=0){board.Disc(ink,from.X,from.Y,1.6f);next=10;}
        for(int i=1;i<=240;i++){
            var at=On(i/240f);float step=MathF.Sqrt((at.X-last.X)*(at.X-last.X)+(at.Y-last.Y)*(at.Y-last.Y));
            while(gone+step>=next&&step>0){float part=(next-gone)/step;board.Disc(ink,last.X+(at.X-last.X)*part,last.Y+(at.Y-last.Y)*part,1.6f);next+=10;}
            gone+=step;last=at;
        }
        if(broken){var middle=On(.5f);Cross(board,middle.X,middle.Y,8,3,1.4f,Look.Background);}
    }
    internal static void Cross(Board board,float x,float y,float size,float arm,float width,Color under){
        board.Disc(under,x,y,size);board.Ring(Look.Coral,1,x,y,size);using var pen=new Pen(Look.Coral,width*board.Zoom);float z=board.Zoom;
        board.Graphics.DrawLine(pen,(x-arm)*z,(y-arm)*z,(x+arm)*z,(y+arm)*z);board.Graphics.DrawLine(pen,(x+arm)*z,(y-arm)*z,(x-arm)*z,(y+arm)*z);
    }
}
