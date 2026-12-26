using System.Drawing.Drawing2D;
namespace FamilyConnect;

/// <summary>Signs above the words of the round button.</summary>
internal enum WheelSign{Open,Closed,Cross,NoNetwork}

/// <summary>
/// The round button of the approved look, the same as in the Android application (Wheel.java, WheelArt.java): thin rings, ticks and 64 sections
/// that show the load of the server. Every size follows from one radius, that of the ring of sections; the lines stay thin.
/// </summary>
internal static class Wheel
{
    internal const int Sections=64,Runner=19;
    internal const float Step=360f/Sections,Wide=4.3f,Rest=202.5f,Reach=1.25f;
    /// <summary>How many sections a load takes; the whole circle is 100 %.</summary>
    internal static int Lit(double? percent)=>percent is double value?Math.Min(Sections,(int)Math.Ceiling(Math.Max(0,value)/100*Sections-1e-6)):0;

    /// <summary>Sizes and lines of the words, in radii. simple: the simple mode with one word; phrase: both words are one action.</summary>
    internal static (float half,float top,float first,float firstLine,float second,float secondLine) Places(float r,bool simple,bool phrase){
        float half=simple&&!phrase?.23f:.19f,top=phrase&&simple?-.36f:-.30f;
        if(phrase)return simple?(half,top,.2f,.1f,.2f,.34f):(half,top,.15f,.15f,.15f,.34f);
        return simple?(half,top,1.18f/6,.245f,0,0):(half,top,.29f,.2f,Math.Max(.13f,Math.Min(14/r,1.06f/6)),.405f);
    }
    /// <summary>A long word gets smaller instead of leaving the innermost ring.</summary>
    internal static float Fit(string word,float size,float line,float r){
        float edge=.67f*r,high=Math.Max(Math.Abs(line),Math.Abs(line-size*.7f)),room=(edge<=high?0:2*MathF.Sqrt(edge*edge-high*high))-.05f*r,width=Look.Width(word,Face.Solid,size);
        return width>room&&room>0?size*room/width:size;
    }

    /// <summary>glow: 0 none, .383 at rest, more under the mouse or while pressed; held: the ring of the keyboard and of a press.</summary>
    internal static void Paint(Board board,WheelMotion motion,float x,float y,float r,bool simple,Color ink,bool on,bool busy,int lit,Color load,float glow,bool held,WheelSign sign,string first,string second,bool phrase){
        var g=board.Graphics;float z=board.Zoom;var all=g.Save();g.TranslateTransform(x*z,y*z);
        void Circle(float radius,float alpha,float width){using var pen=new Pen(Look.Thin(ink,alpha),width*z);float R=radius*r*z;g.DrawEllipse(pen,-R,-R,2*R,2*R);}
        void Arcs(int count,float turned,Color color,float alpha,float width){
            using var pen=new Pen(Look.Thin(color,alpha),width*r*z);float R=r*z;for(int index=0;index<count;index++)g.DrawArc(pen,-R,-R,2*R,2*R,-90+turned+index*Step,Wide);
        }
        void Rays(int count,int skip,float from,float to,float alpha,float width=.6f){
            using var pen=new Pen(Look.Thin(ink,alpha),width*z);
            for(int index=0;index<count;index++){
                if(skip>0&&index%skip==0)continue;
                float a=index*MathF.Tau/count,c=MathF.Cos(a)*r*z,s=MathF.Sin(a)*r*z;g.DrawLine(pen,c*from,s*from,c*to,s*to);
            }
        }
        if(glow>0){
            float R=1.23f*r*z;using var path=new GraphicsPath();path.AddEllipse(-R,-R,2*R,2*R);
            using var brush=new PathGradientBrush(path){CenterPoint=PointF.Empty,CenterColor=Look.Thin(ink,.188f*glow),SurroundColors=new[]{Look.Thin(ink,0)}};g.FillPath(brush,path);
        }
        Circle(1.18f,.333f,.6f);Circle(1.08f,.431f,.5f);Circle(.72f,.667f,.65f);Circle(.67f,.216f,.4f);
        // Every fifth tick is longer: it takes the place of a short one.
        Rays(120,5,.78f,.825f,.333f);Rays(24,0,.78f,.86f,.686f);Rays(4,0,1.02f,Reach,.627f);Rays(4,0,.64f,.76f,.627f);
        Arcs(Sections,0,ink,on?.275f:busy?.157f:.235f,.105f);
        if(lit>0){if(on)Arcs(lit,0,load,.09f,.15f);Arcs(lit,0,load,busy?.5f:.85f,.105f);}
        if(busy){Arcs(Runner,Rest+motion.Runner,ink,.078f,.15f);Arcs(Runner,Rest+motion.Runner,ink,.902f,.105f);}
        using(var pen=new Pen(Look.Thin(ink,on||busy?.941f:.392f),2*z)){float R=1.18f*r*z;foreach(int angle in new[]{14,133,252})g.DrawArc(pen,-R,-R,2*R,2*R,angle+motion.Marks,1.8f);}
        using(var pen=new Pen(Look.Thin(ink,.627f),.85f*z)){float R=.72f*r*z;g.DrawArc(pen,-R,-R,2*R,2*R,-90+motion.Arc,94);}
        if(held)Circle(1.11f,.941f,1.4f);
        var (half,top,size,line,size2,line2)=Places(r,simple,phrase);
        Sign(g,z,sign,ink,half*r,top*r,r);
        foreach(var (word,letters,at) in new[]{(first,size*r,line*r),(second,size2*r,line2*r)})
            if(word.Length>0&&letters>0)Look.Put(g,word,Face.Solid,Fit(word,letters,at,r)*z,ink,0,at*z,1);
        g.Restore(all);
    }
    static void Sign(Graphics g,float z,WheelSign kind,Color ink,float w,float y,float r){
        if(kind is WheelSign.Open or WheelSign.Closed){
            float leg=.63f*w,middle=y-.475f*w,high=.675f*w;
            using(var pen=new Pen(ink,Math.Max(1,.026f*r)*z))using(var path=new GraphicsPath()){
                path.AddLine(-leg*z,(kind==WheelSign.Open?y-.25f*w:y+.08f*w)*z,-leg*z,middle*z);path.AddArc(-leg*z,(middle-high)*z,2*leg*z,2*high*z,180,180);path.AddLine(leg*z,middle*z,leg*z,(y+.08f*w)*z);g.DrawPath(pen,path);
            }
            using var body=new SolidBrush(ink);using var dark=new SolidBrush(Look.Background);using var box=new GraphicsPath();
            float d=.05f*r*z,left=-w*z,up=y*z,wide=2*w*z,tall=1.15f*w*z;
            box.AddArc(left,up,d,d,180,90);box.AddArc(left+wide-d,up,d,d,270,90);box.AddArc(left+wide-d,up+tall-d,d,d,0,90);box.AddArc(left,up+tall-d,d,d,90,90);box.CloseFigure();g.FillPath(body,box);
            float hole=.033f*r*z,at=(y+.43f*w)*z;g.FillEllipse(dark,-hole,at-hole,2*hole,2*hole);g.FillRectangle(dark,-.016f*r*z,at,.032f*r*z,.41f*w*z);return;
        }
        using var round=new Pen(ink,Math.Max(1.4f,.03f*r)*z){StartCap=LineCap.Round,EndCap=LineCap.Round,LineJoin=LineJoin.Round};
        if(kind==WheelSign.Cross){float arm=7.5f*w/8.4f*z,at=y*z;g.DrawLine(round,-arm,at-arm,arm,at+arm);g.DrawLine(round,arm,at-arm,-arm,at+arm);return;}
        // Two waves of Wi-Fi and its point, crossed out.
        float k=w/11.5f*z;using var shape=(GraphicsPath)Look.Shape("M-12.5 -2.5A18 18 0 0 1 12.5 -2.5M-7 3A10.5 10.5 0 0 1 7 3M-.5 8.5H.5M-12 -10.5L12 11").Clone();
        using var place=new Matrix(k,0,0,k,0,(y-.02f*r)*z);shape.Transform(place);g.DrawPath(round,shape);
    }
}

/// <summary>
/// The clock of the round button. It starts from a press only and stops by itself: three rounds after a press that connects, the end of the round
/// that goes on after a press that disconnects. Then the wheel stands until the next press.
/// </summary>
internal sealed class WheelMotion
{
    internal const float Round=9;const int Rounds=3;
    float time;int stop;
    internal bool Moving=>time<stop*Round;
    internal float Time=>time;
    /// <summary>Three rounds. When the wheel is already moving, the one that goes on is the first of them, so presses do not add up.</summary>
    internal void Start()=>stop=(int)MathF.Floor(time/Round+1e-4f)+Rounds;
    /// <summary>The marks go on to their places and stay there. At rest nothing begins.</summary>
    internal void Finish(){if(Moving)stop=(int)MathF.Ceiling(time/Round-1e-4f);}
    internal void End()=>time=stop*Round;
    internal void Advance(float seconds)=>time=Math.Min(stop*Round,time+Math.Max(0,seconds));
    internal float Marks=>time%Round/Round*360;
    /// <summary>The runner goes from section to section and never stands between two of them.</summary>
    internal float Runner=>(int)(time%Round/Round*Wheel.Sections+1e-3f)*Wheel.Step;
    /// <summary>The arc turns the other way, three times slower.</summary>
    internal float Arc=>-(time%(Rounds*Round))/(Rounds*Round)*360;
}
