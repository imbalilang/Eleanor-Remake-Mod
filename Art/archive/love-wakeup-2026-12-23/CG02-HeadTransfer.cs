using System;
using System.Drawing;
using System.Drawing.Imaging;
using System.Drawing.Drawing2D;
public class HeadTransfer {
 static bool Inside(double x,double y,int[] p){
 bool a=false; for(int i=0,j=p.Length-2;i<p.Length;j=i,i+=2)
 if((p[i+1]>y)!=(p[j+1]>y) && x<(p[j]-p[i])*(y-p[i+1])/(p[j+1]-p[i+1])+p[i])a=!a;
 return a;}
 static int Clip(double v){return (int)Math.Round(Math.Max(0,Math.Min(255,v)));}
 static int[] hand={229,286,253,290,264,290,273,305,301,333,346,380,201,380,206,335,214,319,207,315,194,319,184,317,177,312,181,310,193,308,206,301,217,302,226,306,232,304,236,296,229,290};
 static int[] shape={8,274,5,220,36,181,38,135,86,70,149,23,214,20,279,46,349,122,356,187,379,253,379,335,322,328,268,334,209,326,207,336,178,344,143,340,140,327,104,333,60,331,11,345,3,320,32,286};
 public static void Run(string folder){
 using(var b=new Bitmap(folder+"/09.png"))
 using(var s=new Bitmap(folder+"/15-head.png"))
 using(var a=new Bitmap(380,390))
 using(var o=new Bitmap(b)){
 using(var g=Graphics.FromImage(a)){g.InterpolationMode=InterpolationMode.HighQualityBicubic;g.PixelOffsetMode=PixelOffsetMode.Half;g.DrawImage(s,new Rectangle(0,0,380,388));}
 int n=0;
 for(int y=0;y<380;y++)for(int x=0;x<380;x++){
 if(!Inside(x,y,shape)||Inside(x,y,hand))continue;
 double d=100;
 for(int i=0,j=shape.Length-2;i<shape.Length;j=i,i+=2){
 double dx=shape[i]-shape[j],dy=shape[i+1]-shape[j+1],px=x-shape[j],py=y-shape[j+1];
 double u=Math.Max(0,Math.Min(1,(px*dx+py*dy)/(dx*dx+dy*dy)));
 d=Math.Min(d,Math.Sqrt(Math.Pow(px-u*dx,2)+Math.Pow(py-u*dy,2)));}
 double t=Math.Min(1,d/((x>140&&x<210&&y>304)?4:16));t=t*t*(3-2*t);
 Color c=a.GetPixel(x,y),p=b.GetPixel(x+450,y);
 o.SetPixel(x+450,y,Color.FromArgb(Clip(t*c.R+(1-t)*p.R),Clip(t*c.G+(1-t)*p.G),Clip(t*c.B+(1-t)*p.B)));n++;
 }
 o.Save(folder+"/15.png",ImageFormat.Png);
 using(var q=new Bitmap(folder+"/15.png"))for(int y=0;y<720;y++)for(int x=0;x<1280;x++)if(q.GetPixel(x,y).ToArgb()!=b.GetPixel(x,y).ToArgb()&&(!Inside(x-450,y,shape)||Inside(x-450,y,hand)))throw new Exception("outside mask");
 }}}

