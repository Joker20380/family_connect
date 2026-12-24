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
        var mark=Color.FromArgb(152,247,216);
        Polygon(mark,new PointF[]{new(92,28.6f),new(92,71.4f),new(82.8f,67.4f),new(82.8f,32.6f)});
        Polygon(mark,new PointF[]{new(89.7f,75.3f),new(52.3f,96.7f),new(51.1f,86.8f),new(81.6f,69.4f)});
        Polygon(mark,new PointF[]{new(47.7f,96.7f),new(10.3f,75.3f),new(18.4f,69.4f),new(48.9f,86.8f)});
        Polygon(mark,new PointF[]{new(8,71.4f),new(8,28.6f),new(17.2f,32.6f),new(17.2f,67.4f)});
        Polygon(mark,new PointF[]{new(10.3f,24.7f),new(47.7f,3.3f),new(48.9f,13.2f),new(18.4f,30.6f)});
        Polygon(mark,new PointF[]{new(29,32),new(71,32),new(71,44),new(56,44),new(56,73),new(44,73),new(44,44),new(29,44)});
        Polygon(Color.FromArgb(255,173,70),new PointF[]{new(52.3f,3.3f),new(89.7f,24.7f),new(81.6f,30.6f),new(51.1f,13.2f)});g.Restore(saved);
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
