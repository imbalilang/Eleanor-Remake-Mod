using System;
using System.Drawing;
using System.Drawing.Imaging;
using System.Drawing.Drawing2D;
using System.Runtime.InteropServices;
class EdgeAA {
 static int W,H;
 static byte[] src;
 static double Clip(double v){return Math.Max(0,Math.Min(1,v));}
 static double Sample(double x,double y,int c){
 int i=(int)x,j=(int)y,k=(j*W+i)*4+c; double u=x-i,v=y-j;
 return (1-v)*((1-u)*src[k]+u*src[k+4])+v*((1-u)*src[k+4*W]+u*src[k+4*W+4]);}
 static void Preview(Bitmap b,string file){
 using(var s=new Bitmap(960,540))using(var g=Graphics.FromImage(s))using(var a=new ImageAttributes()){
 g.InterpolationMode=InterpolationMode.HighQualityBicubic;g.PixelOffsetMode=PixelOffsetMode.Half;
 a.SetWrapMode(WrapMode.TileFlipXY);
 g.DrawImage(b,new Rectangle(0,0,960,540),0,0,W,H,GraphicsUnit.Pixel,a);
 s.Save(file,ImageFormat.Png);}}
 static void Main(string[] args){
 using(var b=new Bitmap(args[0])){
 W=b.Width;H=b.Height; Preview(b,"before.png");
 var data=b.LockBits(new Rectangle(0,0,W,H),ImageLockMode.ReadWrite,PixelFormat.Format32bppArgb);
 src=new byte[W*H*4];Marshal.Copy(data.Scan0,src,0,src.Length);var dst=(byte[])src.Clone();
 var lum=new double[W*H];for(int i=0;i<W*H;i++)lum[i]=src[i*4]*.114+src[i*4+1]*.587+src[i*4+2]*.299;
 int changed=0;double[] weight={1,.88,.61,.33,.14};
 for(int y=5;y<H-5;y++)for(int x=5;x<W-5;x++){
 int i=y*W+x; double range=0;
 for(int a=-1;a<=1;a++)for(int d=-1;d<=1;d++)range=Math.Max(range,Math.Abs(lum[i]-lum[i+a*W+d]));
 if(range<16)continue;
 double xx=0,xy=0,yy=0;
 for(int a=-4;a<=4;a++)for(int d=-4;d<=4;d++){
 int j=i+a*W+d; double gx=lum[j+1]-lum[j-1],gy=lum[j+W]-lum[j-W],w=weight[Math.Abs(a)]*weight[Math.Abs(d)];
 xx+=gx*gx*w;xy+=gx*gy*w;yy+=gy*gy*w;}
 double theta=.5*Math.Atan2(2*xy,xx-yy),tx=-Math.Sin(theta),ty=Math.Cos(theta);
 double coh=Math.Sqrt((xx-yy)*(xx-yy)+4*xy*xy)/(xx+yy+1);
 double mix=Clip((range-16)/46)*(.35+.65*Clip((coh-.1)/.53));
 if(x>1060&&x<1280&&y>245&&y<340)mix*=.64;
 if((x>770&&x<905&&y<340)||(x>1325&&x<1485&&y<560))mix*=.78;
 for(int c=0;c<3;c++){
 int k=i*4+c; double val=src[k],sum=val,total=1;
 for(int t=-3;t<=3;t++)if(t!=0){
 double z=weight[Math.Abs(t)];
 sum+=z*Sample(x+t*tx,y+t*ty,c);total+=z;}
 double near=(src[k-4]+src[k+4]+src[k-W*4]+src[k+W*4])*.25;
 dst[k]=(byte)Math.Round(val+mix*(.80*(sum/total-val)+.20*(near-val)));}
 if(dst[i*4]!=src[i*4]||dst[i*4+1]!=src[i*4+1]||dst[i*4+2]!=src[i*4+2])changed++;}
 Marshal.Copy(dst,0,data.Scan0,dst.Length); b.UnlockBits(data);
 b.Save("aa.png",ImageFormat.Png); Preview(b,"after.png"); Console.WriteLine(changed+" / "+W*H);
 }}
}
