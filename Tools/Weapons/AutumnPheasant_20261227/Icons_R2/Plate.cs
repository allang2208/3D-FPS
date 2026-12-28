using System;
using System.IO;
using System.Drawing;
using System.Drawing.Imaging;
using System.Drawing.Drawing2D;
using System.Runtime.InteropServices;
using System.Linq;

// The approved master has a slightly offset, foreshortened bezel. Use the
// measured aperture, not a second opaque disk at the centre of the square.
public static class AP725Plate {
    const int W=1254;
    const double CX=622, CY=603, RX=480, RY=468;
    static byte Byte(double v) => (byte)Math.Round(Math.Max(0,Math.Min(255,v)));
    static double Fade(double a) { a=Math.Min(1,Math.Max(0,a));return a*a*(3-2*a); }
    static byte[] Pixels(Bitmap bmp,byte[] src=null) {
        Rectangle r=new Rectangle(0,0,bmp.Width,bmp.Height);
        var bits=bmp.LockBits(r,src==null?ImageLockMode.ReadOnly:ImageLockMode.WriteOnly,PixelFormat.Format32bppArgb);
        try {
            if(src!=null){Marshal.Copy(src,0,bits.Scan0,src.Length); return src;}
            var px=new byte[bits.Stride*bmp.Height];Marshal.Copy(bits.Scan0,px,0,px.Length);return px;
        } finally {bmp.UnlockBits(bits);}
    }
    static void Save(string f,byte[] data,int size) {
        using(var im=new Bitmap(size,size,PixelFormat.Format32bppArgb)) {
            Pixels(im,data);im.Save(f,ImageFormat.Png);
        }
    }
    static int Gray(byte[] p,int i) => (p[i]*72+p[i+1]*715+p[i+2]*213+500)/1000;
    static byte[] Frame(string master,string dir){
        using(var original=new Bitmap(master)){
            if(original.Width!=W||original.Height!=W)throw new InvalidOperationException(master);
            var src=Pixels(original);var steel=new byte[src.Length];var plate=new byte[src.Length];
            var rand=new Random(725);
            for(int y=0;y<W;++y)for(int x=0;x<W;++x){
                int i=(y*W+x)*4;
                double u=(x+.5-CX)/RX,v=(y+.5-CY)/RY,r=Math.Sqrt(u*u+v*v);
                double edge=Fade((r-.9965)/.004);
                byte g=(byte)Gray(src,i);
                int a=src[i+3];
                if(y<6||y>=1230) a=0;
                steel[i]=steel[i+1]=steel[i+2]=g;
                steel[i+3]=Byte(a*edge);
                // Inset, neutral brushed slate. Leave the inner steel ring untouched.
                double light=23+24*(1-r*r)+6*(-v-.35*u);
                double grain=1.5*Math.Sin(.31*(x+y))+.9*Math.Sin(.134*(x-y))+.65*Math.Sin(.423*(x+y))+5*(rand.NextDouble()-.5);
                double well=(light+grain)*(.33+.67*Fade((1-r)/.085));
                plate[i]=plate[i+1]=plate[i+2]=Byte(g*edge+well*(1-edge));
                plate[i+3]=Byte(255+(a-255)*edge);
            }
            Save(Path.Combine(dir,"725_FrameOnly.png"),steel,W);
            Save(Path.Combine(dir,"725_EmptyFrame.png"),plate,W);
            return plate;
        }
    }
    static float[] Blur(float[] a,int k){
        float[] b=new float[a.Length],c=new float[a.Length];int n=k*2+1;
        for(int y=0;y<W;y++){
            double sum=0;
            for(int x=-k;x<W;x++){
                if(x+k<W)sum+=a[y*W+x+k];
                if(x>k)sum-=a[y*W+x-k-1];
                if(x>=0)b[y*W+x]=(float)(sum/n);
            }
        }
        for(int x=0;x<W;x++){
            double sum=0;
            for(int y=-k;y<W;y++){
                if(y+k<W)sum+=b[(y+k)*W+x];
                if(y>k)sum-=b[(y-k-1)*W+x];
                if(y>=0)c[y*W+x]=(float)(sum/n);
            }
        }
        return c;
    }
    static void RemovedStock(byte[] result) {
        // The stockless grip is a real model. Set the standard neutral removal
        // mark in the empty area beyond its rear cap, on the framed asset only.
        for(int y=336;y<507;y++)for(int x=749;x<920;x++){
            double u=x-834.0,v=y-421.0,r=Math.Sqrt(u*u+v*v);
            if(r>84)continue;
            int p=(y*W+x)*4;
            double shade=result[p]*(1-.50*Fade((84-r)/9));
            double light=(u*.4+v)/77;
            double rim=147-64*light+40*Math.Cos((r-69)*.81);
            double gray=shade+(rim-shade)*Fade((75-r)/1.8);
            double center=31-11*light;
            gray+=(center-gray)*Fade((66-r)/2);
            double ax=Math.Abs(u)-36,ay=Math.Abs(v)-6;
            double dist=Math.Sqrt(Math.Pow(Math.Max(0,ax),2)+Math.Pow(Math.Max(0,ay),2))+Math.Min(0,Math.Max(ax,ay))-6;
            gray+=(12-gray)*Fade((3-dist)/2);
            gray+=(207-26*v/10-52*Fade((dist+3)/3)-44*Math.Cos((u+3)*.043)-gray)*Fade((1-dist)/2);
            result[p]=result[p+1]=result[p+2]=Byte(gray);
        }
    }
    public static void Build(string master,string folder){
        var plate=Frame(master,folder);
        Compose(plate,folder,true);
    }
    public static void BuildFromEmptyFrame(string template,string folder) {
        using(var image=new Bitmap(template)) {
            if(image.Width!=W||image.Height!=W)throw new InvalidOperationException(template);
            Compose(Pixels(image),folder,false);
        }
    }
    static void Compose(byte[] plate,string folder,bool barrelCategory){
        var output=Path.Combine(folder,"FramedFirearms");
        Directory.CreateDirectory(output);
        foreach(var file in Directory.GetFiles(Path.Combine(folder,"Raw"),"ue_725_*.png")){
            using(var raw=new Bitmap(file))
            using(var layer=new Bitmap(W,W,PixelFormat.Format32bppArgb)){
                string key=Path.GetFileNameWithoutExtension(file);
                var src=Pixels(raw);double radius=1;
                for(int y=0;y<raw.Height;y++)for(int x=0;x<raw.Width;x++){
                    int i=4*(y*raw.Width+x);
                    if(src[i+3]<4)continue;
                    double dx=x+.5-raw.Width*.5,dy=y+.5-raw.Height*.5;
                    radius=Math.Max(radius,Math.Sqrt(dx*dx+dy*dy));
                }
                // Preserve the visual length difference of the two barrel options.
                double factor=key.Contains("_barrel_")?1.0:Math.Min(1.07,443/radius);
                int width=(int)Math.Round(raw.Width*factor);
                using(var g=Graphics.FromImage(layer)){
                    g.CompositingMode=CompositingMode.SourceCopy;
                    g.InterpolationMode=InterpolationMode.HighQualityBicubic;
                    g.PixelOffsetMode=PixelOffsetMode.HighQuality;
                    g.DrawImage(raw,new Rectangle((int)CX-width/2,(int)CY-width/2,width,width),0,0,raw.Width,raw.Height,GraphicsUnit.Pixel);
                }
                var fg=Pixels(layer);var result=(byte[])plate.Clone();var alpha=new float[W*W];
                for(int i=0;i<alpha.Length;i++)alpha[i]=fg[4*i+3]/255f;
                var shadow=Blur(Blur(Blur(alpha,13),13),13);
                for(int y=0;y<W;y++)for(int x=0;x<W;x++){
                    int j=y*W+x,i=j*4;
                    double r=Math.Sqrt(Math.Pow((x-CX)/RX,2)+Math.Pow((y-CY)/RY,2));
                    if(r>=1)continue;
                    double shade=x>=7&&y>=15?.83*shadow[j-15*W-7]*Fade((1-r)/.045):0;
                    int lum=Gray(fg,i);
                    double a=alpha[j];
                    result[i]=result[i+1]=result[i+2]=Byte(lum*a+(1-a)*(1-shade)*plate[i]);
                }
                if(key=="ue_725_stock_725_stockless")RemovedStock(result);
                Save(Path.Combine(output,key+".png"),result,W);
                Console.WriteLine(key+"  "+width+"  frame="+W);
            }
        }
        if(!barrelCategory)return;
        foreach(string location in new[]{output,Path.Combine(folder,"Raw")}){
            File.Copy(Path.Combine(location,"ue_725_barrel_false.png"),Path.Combine(location,"ue_725_category_barrel.png"),true);
        }
    }
}
