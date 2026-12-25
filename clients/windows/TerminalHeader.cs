using System.Drawing.Drawing2D;
namespace FamilyConnect;

internal sealed class TerminalHeader : Control
{
    internal TerminalHeader() { DoubleBuffered=true;ResizeRedraw=true;Height=78;MinimumSize=new(240,78);BackColor=Color.FromArgb(3,17,14); }
    internal static void CheckResizeInvalidation(){
        using var host=new Form{ClientSize=new(500,100)};
        using var header=new TerminalHeader{Dock=DockStyle.Fill};host.Controls.Add(header);
        host.Show();Application.DoEvents();bool full=false;
        header.Invalidated+=(_,e)=>{if(e.InvalidRect.Contains(header.ClientRectangle))full=true;};
        foreach(int width in new[]{360,720,500,720,360}){
            full=false;host.ClientSize=new(width,100);Application.DoEvents();
            if(!full)throw new InvalidOperationException("Header resize left stale painted regions");
        }
        host.Close();
    }
    protected override void OnPaint(PaintEventArgs e)
    {
        var g=e.Graphics;g.Clear(BackColor);g.SmoothingMode=SmoothingMode.AntiAlias;
        float scale=DeviceDpi/96f;
        using var border=new Pen(Color.FromArgb(67,142,121),scale);
        using var frame=ModernButton.Cut(new RectangleF(1,1,Width-3,Height-3),12*scale);g.DrawPath(border,frame);
        var saved=g.Save();g.TranslateTransform(17*scale,15*scale);g.ScaleTransform(.48f*scale,.48f*scale);
        void Polygon(Color color,PointF[] points){using var brush=new SolidBrush(color);g.FillPolygon(brush,points);}
        // Six beats of the dial, the current one is amber, and the letter T: res/drawable/ic_brand.xml.
        var mark=Color.FromArgb(152,245,217);
        Polygon(mark,new PointF[]{new(91.569f,28.133f),new(91.569f,71.867f),new(82.331f,66.533f),new(82.332f,33.467f)});
        Polygon(mark,new PointF[]{new(89.722f,75.067f),new(51.847f,96.933f),new(51.847f,86.267f),new(80.484f,69.733f)});
        Polygon(mark,new PointF[]{new(48.152f,96.933f),new(10.278f,75.066f),new(19.516f,69.733f),new(48.152f,86.267f)});
        Polygon(mark,new PointF[]{new(8.431f,71.867f),new(8.431f,28.133f),new(17.669f,33.467f),new(17.668f,66.533f)});
        Polygon(mark,new PointF[]{new(10.278f,24.933f),new(48.153f,3.067f),new(48.153f,13.733f),new(19.516f,30.267f)});
        Polygon(mark,new PointF[]{new(31.525f,31.525f),new(68.475f,31.525f),new(68.475f,40.762f),new(54.619f,40.762f),new(54.619f,68.475f),new(45.381f,68.475f),new(45.381f,40.762f),new(31.525f,40.762f)});
        Polygon(Color.FromArgb(219,182,116),new PointF[]{new(51.848f,3.067f),new(89.722f,24.934f),new(80.484f,30.267f),new(51.848f,13.733f)});g.Restore(saved);
        using var font=new Font("Consolas",(Width/scale>=350?19:16)*scale,FontStyle.Regular,GraphicsUnit.Pixel);
        using var small=new Font("Consolas",9*scale,FontStyle.Regular,GraphicsUnit.Pixel);
        using var text=new SolidBrush(Color.FromArgb(218,255,242));using var mint=new SolidBrush(Color.FromArgb(152,247,216));
        g.DrawString("Tact VPN",font,text,77*scale,17*scale);
        g.DrawString("SECURE NETWORK TERMINAL",small,mint,78*scale,44*scale);
        using var faint=new Pen(Color.FromArgb(55,67,142,121),scale);
        g.DrawLine(faint,78*scale,40*scale,205*scale,40*scale);g.DrawLine(faint,78*scale,60*scale,205*scale,60*scale);
        using var amber=new Pen(Color.FromArgb(255,173,70),3*scale);
        for(int y=28;y<=46;y+=9)g.DrawLine(amber,8*scale,y*scale,8*scale,(y+5)*scale);
    }
}
