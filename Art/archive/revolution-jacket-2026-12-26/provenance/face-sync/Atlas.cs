using System;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Drawing.Imaging;
class Atlas {
  static void Main(){
    string[] bases={"../../Textures/Items/er_event_revolution_jacket_cg.png","../revolution-jacket-mat-continuity/CG02-960.png","../revolution-jacket-mat-continuity/CG03-960.png"};
    int[] x={379,118,560}, y={17,17,27};
    // Soft-edged sprite boundaries in the 384x432 source cells. Kept inside the hair and above the collar.
    string[] outline={
      "38,159 86,87 190,86 281,122 309,171 306,271 282,330 254,356 244,387 172,384 97,350 49,306 27,216",
      "62,206 132,141 209,115 302,129 336,191 365,273 355,335 319,385 205,379 156,368 108,330 71,290",
      "39,195 96,99 195,86 325,137 355,202 344,281 320,329 306,391 241,408 168,388 98,360 47,307 27,245"
    };
    using(var atlas=new Bitmap("faces.png")){
      for(int n=0;n<3;n++){
        using(var scene=new Bitmap(bases[n]))
        using(var card=new Bitmap(160,180))
        using(var matte=new Bitmap(160,180)){
          using(var g=Graphics.FromImage(card)){
            g.InterpolationMode=InterpolationMode.HighQualityBicubic;g.PixelOffsetMode=PixelOffsetMode.Half;
            g.DrawImage(atlas,new RectangleF(0,0,160,180),new RectangleF(n*atlas.Width/3f,0,atlas.Width/3f,atlas.Height),GraphicsUnit.Pixel);
          }
          using(var g=Graphics.FromImage(matte)){
            g.ScaleTransform(1/2.4f,1/2.4f);
            g.FillPolygon(Brushes.White,Array.ConvertAll(outline[n].Split(' '),pair=>{var v=pair.Split(',');return new Point(int.Parse(v[0]),int.Parse(v[1]));}));
          }
          for(int i=4;i<156;i++)for(int j=4;j<176;j++){
            double a=0;
            for(int u=-4;u<=4;u++)for(int v=-4;v<=4;v++)a+=matte.GetPixel(i+u,j+v).A*(5-Math.Abs(u))*(5-Math.Abs(v));
            if(a==0)continue;
            a/=625*255;
            Color b=scene.GetPixel(i+x[n],j+y[n]),p=card.GetPixel(i,j);
            scene.SetPixel(i+x[n],j+y[n],Color.FromArgb((int)Math.Round(p.R*a+b.R*(1-a)),(int)Math.Round(p.G*a+b.G*(1-a)),(int)Math.Round(p.B*a+b.B*(1-a))));
          }
          scene.Save("CG0"+(n+1)+"/scene.png",ImageFormat.Png);
        }
      }
    }
  }
}
