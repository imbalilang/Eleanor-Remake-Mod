// Native-resolution scene layer export. One generated mat, two foreground holdouts.
using System;
using System.IO;
using System.Windows;
using System.Windows.Media;
using System.Windows.Media.Imaging;
class Layers {
 const int W=1672,H=941;
 static byte[] Pixels(BitmapSource s) {
  byte[] buf=new byte[W*H*4];
  var img=new FormatConvertedBitmap(s,PixelFormats.Bgra32,null,0);
  img.CopyPixels(buf,W*4,0);
  return buf;
 }
 static byte[] Load(string path, bool close) {
  var src=new BitmapImage(new Uri(Path.GetFullPath(path)));
  if(src.PixelWidth!=W || src.PixelHeight!=H) throw new Exception("native size");
  if(!close) return Pixels(src);
  var v=new DrawingVisual();
  using(var g=v.RenderOpen()) g.DrawImage(src,new Rect(-224,0,W*1.26,H*1.26));
  RenderOptions.SetBitmapScalingMode(v,BitmapScalingMode.HighQuality);
  var r=new RenderTargetBitmap(W,H,96,96,PixelFormats.Pbgra32);
  r.Render(v);return Pixels(r);
 }
 static double[] Mask(string path) {
  var v=new DrawingVisual();
  using(var g=v.RenderOpen()) g.DrawGeometry(Brushes.White,null,Geometry.Parse(path));
  var r=new RenderTargetBitmap(W,H,96,96,PixelFormats.Pbgra32);
  r.Render(v);
  byte[] b=new byte[W*H*4];
  r.CopyPixels(b,W*4,0);
  double[] a=new double[W*H];
  for(int j=0;j<a.Length;j++) a[j]=b[j*4+3]/255.0;
  return a;
 }
 static double[] Blur(double[] input,int radius) {
  double[] a=(double[])input.Clone(), b=new double[a.Length];
  for(int n=0;n<3;n++){
   for(int k=-radius;k<=radius;k++){
    for(int j=0;j<a.Length;j++){
     int x=j%W;
     if(x+k>=0 && x+k<W) b[j]+=a[j+k]/(2*radius+1);
    }
   }
   Array.Clear(a,0,a.Length);
   for(int k=-radius;k<=radius;k++){
    for(int j=Math.Max(0,-k*W);j<a.Length && j+k*W<a.Length;j++) a[j]+=b[j+k*W]/(2*radius+1);
   }
   Array.Clear(b,0,b.Length);
  }
  return a;
 }
 [STAThread] static void Main(string[] args) {
  string dir=args[0];bool close=dir=="CG03";
  var plate=Load("mat.png",close);
  var fg=Load(close?"../revolution-jacket-cg03-continuity-2026-12-26/cg-gate/a.png":"../archive/revolution-jacket-2026-12-22/CG02-master.png",false);
  var mask=Mask(File.ReadAllText(dir+"/matte.txt"));
  var floor=Mask(close?"M1100,-50 L1740,-50 1740,332 1150,260Z":"M0,0 L0,0 Z");
  var floorSoft=Blur(floor,5);
  var edge=Blur(mask,2);
  var soft=Blur(mask,12);
  var ambient=Blur(mask,26);
  byte[] dest=new byte[fg.Length];int kept=0;
  for(int j=0;j<mask.Length;j++){
   int y=j/W, x=j%W;
   int off=(y>=9 && x>=2)?j-9*W-2:j;
   double a=Math.Max(mask[j],Math.Max(Math.Max(floor[j],floorSoft[j]),Math.Min(1,edge[j]*1.18)));
   if(a==1)kept++;
   double shadow=1-0.20*soft[j]-0.21*soft[off]-0.17*ambient[off];
   for(int k=0;k<3;k++){
    int i=j*4+k;
    dest[i]=(byte)Math.Round(fg[i]*a+plate[i]*(1-a)*shadow);
   }
   dest[4*j+3]=255;
  }
  var enc=new PngBitmapEncoder();
  enc.Frames.Add(BitmapFrame.Create(BitmapSource.Create(W,H,96,96,PixelFormats.Bgra32,null,dest,W*4)));
  using(var file=File.Create(dir+"/layers.png"))enc.Save(file);
  Console.WriteLine(dir+" held pixels "+kept);
 }
}
