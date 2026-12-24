using System;
using System.Drawing;
using System.Drawing.Imaging;
using System.Drawing.Drawing2D;
using System.IO;
class RestoreHead {
 static int[] edge={963,318,989,341,1025,357,1060,377,1109,383,1120,397,1151,414,1175,422,1200,413,1220,401,1253,388,1305,364,1368,340};
 static double blend(int x,int y){
 int i=2;while(i<edge.Length-2&&x>edge[i])i+=2;
 double bottom=edge[i-1]+(edge[i+1]-edge[i-1])*(x-edge[i-2])/(double)(edge[i]-edge[i-2]);
 double depth=Math.Min(Math.Min(x-961,1370-x),Math.Min(y-26, bottom-y));
 double z=Math.Max(0,Math.Min(1,(depth+6)/12));
 return z*z*(3-2*z);
 }
 static int C(byte a,byte b,double t){return (int)Math.Round(a*t+b*(1-t));}
 static void Main(string[] args){
 string root=args[0]+"/", dst=root+"V20-AA-original-head";
 if(File.Exists(dst+".png")||File.Exists(dst+"-960.png"))throw new Exception("Exists");
 using(var src=new Bitmap(root+"20.png"))using(var aa=new Bitmap(root+"V20-AA.png"))using(var o=new Bitmap(aa)){
 if(src.Size!=aa.Size||src.Width!=1672||src.Height!=941)throw new Exception();
 for(int y=20;y<429;y++)for(int x=955;x<1377;x++){
 double t=blend(x,y);if(t==0)continue;
 Color a=src.GetPixel(x,y),b=aa.GetPixel(x,y);
 o.SetPixel(x,y,Color.FromArgb(C(a.R,b.R,t),C(a.G,b.G,t),C(a.B,b.B,t)));}
 o.Save(dst+".png",ImageFormat.Png);
 using(var s=new Bitmap(960,540))using(var g=Graphics.FromImage(s))using(var attr=new ImageAttributes()){
 g.InterpolationMode=InterpolationMode.HighQualityBicubic;g.PixelOffsetMode=PixelOffsetMode.Half;
 attr.SetWrapMode(WrapMode.TileFlipXY);
 g.DrawImage(o,new Rectangle(0,0,960,540),0,0,o.Width,o.Height,GraphicsUnit.Pixel,attr);
 s.Save(dst+"-960.png",ImageFormat.Png);}
 using(var check=new Bitmap(dst+".png")){
 int count=0;
 for(int y=0;y<941;y++)for(int x=0;x<1672;x++){
 double t=blend(x,y);int v=check.GetPixel(x,y).ToArgb();
 if(t==1&&v!=src.GetPixel(x,y).ToArgb())throw new Exception("Head mismatch");
 if(v!=aa.GetPixel(x,y).ToArgb()){if(t==0)throw new Exception("Outside mask");count++;}}
 Console.WriteLine(count+" changed pixels, all inside mask");}
 }}
}
