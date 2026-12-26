using System.Drawing.Drawing2D;
using System.Drawing.Text;
using System.Globalization;
using System.Runtime.InteropServices;
namespace FamilyConnect;

/// <summary>Letters of the window: Roboto for the text, the dotted face for titles and states, the solid one for small dotted words.</summary>
internal enum Face{Regular,Medium,Light,Dots,Solid}

/// <summary>The approved look: the colours, the letters and the small signs, the same as in the Android application (TerminalUi.java).</summary>
internal static class Look
{
    internal static readonly Color Background=Rgb(0x071211),Surface=Rgb(0x102321),Frame=Rgb(0x416861),Line=Rgb(0x2b4944),Text=Rgb(0xe2eee8),Muted=Rgb(0xa4bab2),
        Mint=Rgb(0xa8dfce),Amber=Rgb(0xdbb674),Coral=Rgb(0xe78c80),Load=Rgb(0x59d69d),Hot=Rgb(0xffa34d),Chosen=Rgb(0x183b33),Fill=Rgb(0x102e24),Faint=Rgb(0x66867a),
        Rim=Rgb(0x29453f),Bar=Rgb(0x2f514b),LogoMint=Rgb(0x98f5d9),LogoLetter=Rgb(0xddb678);
    static Color Rgb(int value)=>Color.FromArgb(value|unchecked((int)0xff000000));
    /// <summary>The same colour, partly transparent.</summary>
    internal static Color Thin(Color ink,float alpha)=>Color.FromArgb((int)MathF.Round(255*alpha),ink.R,ink.G,ink.B);
    /// <summary>What is seen when a partly transparent colour lies over another one.</summary>
    internal static Color Over(Color ink,float alpha,Color under)=>Color.FromArgb(Mix(ink.R,under.R,alpha),Mix(ink.G,under.G,alpha),Mix(ink.B,under.B,alpha));
    static int Mix(byte a,byte b,float part)=>(int)MathF.Round(a*part+b*(1-part));

    // ---------- letters ----------

    [DllImport("gdi32.dll")]static extern IntPtr AddFontMemResourceEx(IntPtr data,uint size,IntPtr reserved,ref uint count);
    static readonly PrivateFontCollection letters=new();
    static readonly Dictionary<Face,FontFamily> families=Families();
    static readonly Dictionary<(Face,float),Font> fonts=new();
    static readonly StringFormat tight=Tight();
    static readonly Graphics ruler=Ruler();
    static Dictionary<Face,FontFamily> Families(){
        var names=new Dictionary<Face,string>{[Face.Regular]="Roboto",[Face.Medium]="Roboto Medium",[Face.Light]="Roboto Light",[Face.Dots]="FC Matrix",[Face.Solid]="FC Matrix Solid"};
        foreach(var file in new[]{"Roboto-Regular","Roboto-Medium","Roboto-Light","FCMatrix-Regular","FCMatrixSolid-Regular"}){
            using var stream=typeof(Look).Assembly.GetManifestResourceStream("FamilyConnect.Fonts."+file+".ttf")!;
            var data=new byte[stream.Length];stream.ReadExactly(data);
            // The memory belongs to the letters until the program ends. The second registration is for the text fields of Windows itself.
            IntPtr memory=Marshal.AllocCoTaskMem(data.Length);Marshal.Copy(data,0,memory,data.Length);
            letters.AddMemoryFont(memory,data.Length);uint count=0;AddFontMemResourceEx(memory,(uint)data.Length,IntPtr.Zero,ref count);
        }
        return names.ToDictionary(pair=>pair.Key,pair=>letters.Families.First(family=>family.Name==pair.Value));
    }
    static StringFormat Tight(){
        var format=(StringFormat)StringFormat.GenericTypographic.Clone();
        format.FormatFlags|=StringFormatFlags.MeasureTrailingSpaces|StringFormatFlags.NoWrap|StringFormatFlags.NoClip;return format;
    }
    static Graphics Ruler(){var graphics=Graphics.FromImage(new Bitmap(1,1));Smooth(graphics);return graphics;}
    /// <summary>Letters are not moved to whole pixels, so words keep their width on every screen.</summary>
    internal static void Smooth(Graphics graphics){
        graphics.SmoothingMode=SmoothingMode.AntiAlias;graphics.PixelOffsetMode=PixelOffsetMode.HighQuality;graphics.TextRenderingHint=TextRenderingHint.AntiAlias;
    }
    internal static Font Font(Face face,float size){
        if(!fonts.TryGetValue((face,size),out var font))fonts[(face,size)]=font=new Font(families[face],size,FontStyle.Regular,GraphicsUnit.Pixel);
        return font;
    }
    /// <summary>
    /// How wide a text is; apart is the room added after every letter, in parts of the size. Large letters are measured, because small ones may be
    /// moved to whole pixels: so a line breaks at the same word on every screen.
    /// </summary>
    internal static float Width(string text,Face face,float size,float apart=0)=>text.Length==0?0:ruler.MeasureString(text,Font(face,Measured),PointF.Empty,tight).Width*size/Measured+apart*size*text.Length;
    const float Measured=100;
    /// <summary>How far the line of the letters lies under the middle of their row, in parts of the size.</summary>
    internal static float Drop(Face face)=>face is Face.Dots or Face.Solid?.35f:.3418f;
    static float Ascent(Face face)=>face is Face.Dots or Face.Solid?.95f:1946/2048f;
    /// <summary>Puts a word on a line. align: 0 begins at x, 1 stands in the middle of it, 2 ends there.</summary>
    internal static void Put(Graphics graphics,string text,Face face,float size,Color ink,float x,float line,int align=0,float apart=0){
        if(text.Length==0)return;
        if(align>0)x-=(apart>0?Width(text,face,size,apart):graphics.MeasureString(text,Font(face,size),PointF.Empty,tight).Width)*(align==1?.5f:1);
        using var brush=new SolidBrush(ink);line-=Ascent(face)*size;
        if(apart<=0){graphics.DrawString(text,Font(face,size),brush,x,line,tight);return;}
        foreach(char one in text){string letter=one.ToString();graphics.DrawString(letter,Font(face,size),brush,x,line,tight);x+=Width(letter,face,size)+apart*size;}
    }
    /// <summary>Lines of a text for this width. A word that is wider than the place is cut into parts, nothing is left out.</summary>
    internal static List<string> Wrap(string text,Face face,float size,float width){
        var lines=new List<string>();
        foreach(string part in text.Split('\n')){
            string line="";
            foreach(string word in part.Split(' ')){
                string next=line.Length==0?word:line+" "+word;
                if(Width(next,face,size)<=width){line=next;continue;}
                if(line.Length>0)lines.Add(line);
                line=word;
                while(line.Length>1&&Width(line,face,size)>width){
                    int count=line.Length-1;while(count>1&&Width(line[..count],face,size)>width)count--;
                    lines.Add(line[..count]);line=line[count..];
                }
            }
            lines.Add(line);
        }
        return lines;
    }

    // ---------- signs ----------

    static readonly Dictionary<string,GraphicsPath> shapes=new();
    /// <summary>A sign written like the d of an SVG path: M L H V C A Z and the same in small letters. Arcs are parts of a circle.</summary>
    internal static GraphicsPath Shape(string code){
        if(shapes.TryGetValue(code,out var known))return known;
        var path=new GraphicsPath(FillMode.Alternate);var at=PointF.Empty;var start=PointF.Empty;int next=0;char kind=' ';
        void Skip(){while(next<code.Length&&(code[next]==' '||code[next]==','))next++;}
        float Number(){
            Skip();int from=next;if(code[next] is '-' or '+')next++;
            bool point=false;while(next<code.Length&&(char.IsAsciiDigit(code[next])||(code[next]=='.'&&!point))){point|=code[next]=='.';next++;}
            return float.Parse(code.AsSpan(from,next-from),NumberStyles.Float,CultureInfo.InvariantCulture);
        }
        while(true){
            Skip();if(next>=code.Length)break;
            if(char.IsAsciiLetter(code[next]))kind=code[next++];
            bool small=char.IsAsciiLetterLower(kind);float dx=small?at.X:0,dy=small?at.Y:0;
            switch(char.ToUpperInvariant(kind)){
                case 'M':at=start=new(dx+Number(),dy+Number());path.StartFigure();kind=small?'l':'L';break;
                case 'L':{var to=new PointF(dx+Number(),dy+Number());path.AddLine(at,to);at=to;break;}
                case 'H':{var to=new PointF(dx+Number(),at.Y);path.AddLine(at,to);at=to;break;}
                case 'V':{var to=new PointF(at.X,dy+Number());path.AddLine(at,to);at=to;break;}
                case 'C':{PointF a=new(dx+Number(),dy+Number()),b=new(dx+Number(),dy+Number()),to=new(dx+Number(),dy+Number());path.AddBezier(at,a,b,to);at=to;break;}
                case 'A':{float r=Number();Number();Number();bool large=Number()>0,sweep=Number()>0;var to=new PointF(dx+Number(),dy+Number());Arc(path,at,to,r,large,sweep);at=to;break;}
                case 'Z':path.CloseFigure();at=start;break;
                default:throw new FormatException(code);
            }
        }
        return shapes[code]=path;
    }
    static void Arc(GraphicsPath path,PointF from,PointF to,float r,bool large,bool sweep){
        double dx=(to.X-from.X)/2.0,dy=(to.Y-from.Y)/2.0,half=Math.Sqrt(dx*dx+dy*dy),reach=Math.Max(r,half),rise=Math.Sqrt(Math.Max(0,reach*reach-half*half));
        double side=large==sweep?-1:1,x=(from.X+to.X)/2.0-side*rise*dy/half,y=(from.Y+to.Y)/2.0+side*rise*dx/half;
        double a=Math.Atan2(from.Y-y,from.X-x)*180/Math.PI,b=Math.Atan2(to.Y-y,to.X-x)*180/Math.PI,turn=b-a;
        if(sweep&&turn<=0)turn+=360;if(!sweep&&turn>=0)turn-=360;
        path.AddArc((float)(x-reach),(float)(y-reach),(float)(2*reach),(float)(2*reach),(float)a,(float)turn);
    }
    internal const string Down="M5 9L12 16L19 9",Up="M5 15L12 8L19 15",Next="M9 5L16 12L9 19",Back="M21 12H4M11 5L4 12L11 19",Close="M5 5L19 19M19 5L5 19",
        Home="M3 11.5L12 3.5L21 11.5M5.5 9.5V20.5H18.5V9.5M10 20.5V14H14V20.5",Chats="M3 4.5H21V17H11L6.5 21V17H3ZM7.5 9H16.5M7.5 12.5H13",
        Route="M12 3a9 9 0 1 0 0 18a9 9 0 1 0 0-18ZM3 12H21M12 3C7.5 7.5 7.5 16.5 12 21M12 3C16.5 7.5 16.5 16.5 12 21",Settings="M3 7H13M19 7H21M3 17H5M11 17H21M13 4H19V10H13ZM5 14H11V20H5Z",
        Access="M3 5H21V20H3ZM3 10H21M8 3V7M16 3V7M8.5 15L11 17.5L15.5 13",Connection="M4 4H10V10H4ZM14 4H20V10H14ZM4 14H10V20H4ZM14 17H20M17 14V20",View="M2 12C6 5.5 18 5.5 22 12C18 18.5 6 18.5 2 12ZM12 9a3 3 0 1 0 0 6a3 3 0 1 0 0-6Z",
        Help="M12 3a9 9 0 1 0 0 18a9 9 0 1 0 0-18ZM9 9.8C9 6.3 15 6.3 15 9.8C15 12 12 11.8 12 14.3M12 16.8V17.8",About="M12 3a9 9 0 1 0 0 18a9 9 0 1 0 0-18ZM12 10.5V17M12 7V8",
        Place="M12 5a7 7 0 1 0 0 14a7 7 0 1 0 0-14ZM12 1V6M12 18V23M1 12H6M18 12H23";
}

/// <summary>Paints in units of 1/96 inch; frames and straight lines fall on whole pixels.</summary>
internal sealed class Board
{
    internal readonly Graphics Graphics;internal readonly float Zoom;
    internal Board(Graphics graphics,float zoom){Graphics=graphics;Zoom=zoom;Look.Smooth(graphics);}
    /// <summary>The thickness of one line in pixels.</summary>
    internal static int Hair(float zoom)=>Math.Max(1,(int)zoom);
    internal int At(float value)=>(int)MathF.Floor(value*Zoom+.5f);
    internal Rectangle Box(RectangleF box)=>Rectangle.FromLTRB(At(box.Left),At(box.Top),At(box.Right),At(box.Bottom));
    // Whole pixels are filled without smoothing, so an edge is never blurred.
    void Pixels(Color ink,Rectangle box){
        if(box.Width<=0||box.Height<=0)return;
        var mode=Graphics.SmoothingMode;var offset=Graphics.PixelOffsetMode;Graphics.SmoothingMode=SmoothingMode.None;Graphics.PixelOffsetMode=PixelOffsetMode.Default;
        using var brush=new SolidBrush(ink);Graphics.FillRectangle(brush,box);Graphics.SmoothingMode=mode;Graphics.PixelOffsetMode=offset;
    }
    internal void Fill(Color ink,RectangleF box)=>Pixels(ink,Box(box));
    internal void Edge(Color ink,RectangleF box,bool top=true){
        var all=Box(box);int line=Hair(Zoom);
        if(top)Pixels(ink,new(all.Left,all.Top,all.Width,line));
        Pixels(ink,new(all.Left,all.Bottom-line,all.Width,line));Pixels(ink,new(all.Left,all.Top,line,all.Height));Pixels(ink,new(all.Right-line,all.Top,line,all.Height));
    }
    internal void Across(Color ink,float x,float y,float width)=>Pixels(ink,Rectangle.FromLTRB(At(x),At(y),At(x+width),At(y)+Hair(Zoom)));
    internal void Upright(Color ink,float x,float y,float height)=>Pixels(ink,Rectangle.FromLTRB(At(x),At(y),At(x)+Hair(Zoom),At(y+height)));
    /// <summary>One row of text whose middle is at this height.</summary>
    internal void Text(string text,Face face,float size,Color ink,float x,float middle,int align=0,float apart=0)=>Look.Put(Graphics,text,face,size*Zoom,ink,x*Zoom,(middle+Look.Drop(face)*size)*Zoom,align,apart);
    internal void Lines(IReadOnlyList<string> lines,Face face,float size,float step,Color ink,float x,float top,int align=0){
        for(int index=0;index<lines.Count;index++)Text(lines[index],face,size,ink,x,top+step*(index+.5f),align);
    }
    /// <summary>A sign of this size; the thickness of its lines does not follow the size.</summary>
    internal void Sign(string code,Color ink,float width,float x,float y,float size,float view=24,bool round=false){
        using var path=Placed(code,x,y,size/view);using var pen=new Pen(ink,width*Zoom);
        if(round){pen.StartCap=pen.EndCap=LineCap.Round;pen.LineJoin=LineJoin.Round;}
        Graphics.DrawPath(pen,path);
    }
    internal void Solid(string code,Color ink,float x,float y,float size,float view=24){using var path=Placed(code,x,y,size/view);using var brush=new SolidBrush(ink);Graphics.FillPath(brush,path);}
    GraphicsPath Placed(string code,float x,float y,float scale){
        var path=(GraphicsPath)Look.Shape(code).Clone();using var place=new Matrix(scale*Zoom,0,0,scale*Zoom,x*Zoom,y*Zoom);path.Transform(place);return path;
    }
    internal void Disc(Color ink,float x,float y,float r){using var brush=new SolidBrush(ink);Graphics.FillEllipse(brush,(x-r)*Zoom,(y-r)*Zoom,2*r*Zoom,2*r*Zoom);}
    internal void Ring(Color ink,float width,float x,float y,float r){using var pen=new Pen(ink,width*Zoom);Graphics.DrawEllipse(pen,(x-r)*Zoom,(y-r)*Zoom,2*r*Zoom,2*r*Zoom);}

    // ---------- parts that are the same on every screen ----------

    /// <summary>A lamp of a choice: six corners, filled when chosen.</summary>
    internal void Lamp(float x,float middle,float size,bool on){
        float high=size*32/30,top=middle-high/2;Sign("M15 1L28 8.5V23.5L15 31L2 23.5V8.5Z",on?Look.Mint:Look.Frame,1,x,top,size,30);
        if(on)Solid("M15 9L21 12.5V19.5L15 23L9 19.5V12.5Z",Look.Mint,x,top,size,30);
    }
    /// <summary>A switch: a capsule with a knob that carries O or I. part: how far the knob has gone.</summary>
    internal void Switch(float x,float middle,float width,float part,bool enabled=true){
        float k=width/46,high=24*k,top=middle-high/2,r=11.5f*k;Color ink=Look.Over(Look.Mint,part,Look.Frame),knob=Look.Over(Look.Mint,part,Look.Faint);
        if(!enabled){ink=Look.Thin(ink,.45f);knob=Look.Thin(knob,.45f);}
        using(var path=new GraphicsPath()){
            float l=(x+.5f*k)*Zoom,t=(top+.5f*k)*Zoom,w=45*k*Zoom,h=23*k*Zoom,d=2*r*Zoom;path.AddArc(l,t,d,h,90,180);path.AddArc(l+w-d,t,d,h,270,180);path.CloseFigure();
            using var pen=new Pen(ink,Zoom);Graphics.DrawPath(pen,path);
        }
        float at=x+(12+22*part)*k;Disc(knob,at,middle,7.5f*k);
        if(part<.5f)Ring(Look.Background,1,at,middle,2.5f*k);
        else{using var pen=new Pen(Look.Background,Zoom);Graphics.DrawLine(pen,at*Zoom,(middle-3*k)*Zoom,at*Zoom,(middle+3*k)*Zoom);}
    }
    /// <summary>A scale of thin upright strokes, the first of them lit.</summary>
    internal void Strokes(float x,float top,float width,float height,int count,double part,Color ink,float thick=1){
        int lit=(int)Math.Ceiling(Math.Clamp(part,0,1)*count-1e-6);using var on=new Pen(ink,thick*Zoom);using var off=new Pen(Look.Thin(Look.Frame,.75f),thick*Zoom);
        for(int index=0;index<count;index++){float at=(x+index*width/count+.5f)*Zoom;Graphics.DrawLine(index<lit?on:off,at,top*Zoom,at,(top+height)*Zoom);}
    }
    /// <summary>The sign of a state before its word: a round lamp, a turned square, a cross or an empty square; the shape says the same as the colour.</summary>
    internal void Tag(char kind,Color ink,float x,float middle){
        if(kind=='o')Disc(ink,x+3.5f,middle,3.5f);
        else if(kind=='x')Sign("M1 1L8 8M8 1L1 8",ink,1.8f,x-1,middle-4.5f,9,9);
        else if(kind=='d')Solid("M4.95 0L9.9 4.95L4.95 9.9L0 4.95Z",ink,x-1.45f,middle-4.95f,9.9f,9.9f);
        else Edge(ink,new(x,middle-3.5f,7,7));
    }
}

/// <summary>
/// Soft light and thousands of small dots, counted pixel by pixel: they look the same on every computer and do not slow the window down.
/// </summary>
internal static class Pixels
{
    /// <summary>A picture whose every pixel is given by its middle.</summary>
    internal static Bitmap Shade(int width,int height,Func<float,float,Color> ink){
        var pixels=new int[width*height];
        for(int y=0,at=0;y<height;y++)for(int x=0;x<width;x++,at++)pixels[at]=Ready(ink(x+.5f,y+.5f),1);
        return Picture(pixels,width,height);
    }
    /// <summary>One colour as thick as the dots cover each pixel.</summary>
    internal static Bitmap Cover(float[] cover,int width,int height,Color ink){
        var pixels=new int[cover.Length];var table=new int[256];for(int i=0;i<256;i++)table[i]=Ready(ink,i/255f);
        for(int at=0;at<cover.Length;at++)if(cover[at]>0)pixels[at]=table[(int)(Math.Min(1,cover[at])*255+.5f)];
        return Picture(pixels,width,height);
    }
    /// <summary>Adds a square dot with its middle at x and y to the pixels under it.</summary>
    internal static void Dot(float[] cover,int width,int height,float x,float y,float half){
        int left=Math.Max(0,(int)MathF.Floor(x-half)),right=Math.Min(width-1,(int)MathF.Ceiling(x+half)-1),top=Math.Max(0,(int)MathF.Floor(y-half)),bottom=Math.Min(height-1,(int)MathF.Ceiling(y+half)-1);
        for(int py=top;py<=bottom;py++){
            float high=Math.Min(py+1,y+half)-Math.Max(py,y-half);
            for(int px=left;px<=right;px++)cover[py*width+px]+=high*(Math.Min(px+1,x+half)-Math.Max(px,x-half));
        }
    }
    internal static Color Blend(float t,params (float at,Color ink)[] stops){
        int next=1;while(next<stops.Length-1&&t>stops[next].at)next++;
        var (from,a)=stops[next-1];var (to,b)=stops[next];return Look.Over(b,Math.Clamp((t-from)/(to-from),0,1),a);
    }
    static int Ready(Color ink,float part){
        float alpha=ink.A*part/255;int Part(int value)=>(int)(value*alpha+.5f);
        return Part(255)<<24|Part(ink.R)<<16|Part(ink.G)<<8|Part(ink.B);
    }
    static Bitmap Picture(int[] pixels,int width,int height){
        var picture=new Bitmap(width,height,System.Drawing.Imaging.PixelFormat.Format32bppPArgb);
        var data=picture.LockBits(new(0,0,width,height),System.Drawing.Imaging.ImageLockMode.WriteOnly,picture.PixelFormat);
        Marshal.Copy(pixels,0,data.Scan0,pixels.Length);picture.UnlockBits(data);return picture;
    }
}
