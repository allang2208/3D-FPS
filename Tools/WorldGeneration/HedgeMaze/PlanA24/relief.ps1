# Generate the V3.2 four-channel height buffer. Red, blue and alpha keep their
# clean, moss and gravel depth. A split in green only affects selected V1 slabs.
$ErrorActionPreference='Stop'
$root=if($env:HM_SOURCE){$env:HM_SOURCE}else{'F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze'}
Add-Type -AssemblyName System.Drawing
$source=@'
using System;
using System.Drawing;
using System.Drawing.Imaging;
using System.Runtime.InteropServices;
public static class HM24CourtDepth
{
    static Random rng=new Random(240153);
    static double R(double a,double b){return a+(b-a)*rng.NextDouble();}
    static double Sat(double a){return Math.Max(0.,Math.Min(1.,a));}
    static double[] field;
    static int N;
    // Midpoint displacement with a taper and a calcite lip. Subdivide in slab space.
    static void Cut(double x,double y,double u,double v,double w,double e,int depth)
    {
        double dx=u-x,dy=v-y;
        if(depth>0){
            double t=R(.37,.63),k=R(-.135,.135);
            double a=x+dx*t-dy*k,b=y+dy*t+dx*k,h=(w+e)*R(.41,.59);
            Cut(x,y,a,b,w,h,depth-1);Cut(a,b,u,v,h,e,depth-1);
            return;
        }
        double pad=3.*Math.Max(w,e)+2.;
        for(int j=Math.Max(0,(int)(Math.Min(y,v)-pad));j<=Math.Min(N-1,Math.Max(y,v)+pad);j++)
        for(int i=Math.Max(0,(int)(Math.Min(x,u)-pad));i<=Math.Min(N-1,Math.Max(x,u)+pad);i++){
            double a=i-x,b=j-y;
            double t=Sat((a*dx+b*dy)/Math.Max(.0001,dx*dx+dy*dy));
            double d=Math.Sqrt((a-t*dx)*(a-t*dx)+(b-t*dy)*(b-t*dy));
            double radius=Math.Max(.45,w+t*(e-w));
            double h=.35*Sat(1.-d/(radius*1.09))+.116*Sat(1.-d/(radius*2.46));
            field[j*N+i]=Math.Max(field[j*N+i],h*Sat(radius/1.34));
        }
    }
    public static void Build(string input,string dest){
        using(var atlas=new Bitmap(input)){
            N=atlas.Width/4;
            var rect=new Rectangle(0,0,atlas.Width,atlas.Height);
            var bits=atlas.LockBits(rect,ImageLockMode.ReadOnly,PixelFormat.Format32bppArgb);
            var channels=new byte[bits.Stride*atlas.Height];int stride=bits.Stride;
            Marshal.Copy(bits.Scan0,channels,0,channels.Length);atlas.UnlockBits(bits);
            for(int cell=0;cell<16;cell++){
                field=new double[N*N];
                int kind=cell%5;
                // Displaced corner fractures, major slab breaks and partial edge fissures.
                double ax=R(.14,.74)*N,bx=R(.20,.85)*N,far=kind==1?R(.46,.81):1.;
                if(kind==2 || kind==4)Cut(0,N*R(.26,.64),N*R(.21,.63),0,N*.011,N*.007,6);
                if(kind<=2){
                    double ix=(ax+bx)*.5+R(-.13,.13)*N,iy=R(.28,.54)*N;
                    Cut(ax,-2,ix,iy,N*.009,N*.006,5);
                    Cut(ix,iy,bx,N*far,N*.006,N*(far<1?.001:.008),5);
                    Cut(ix,iy,(ix<N*.5?R(.57,.87):R(.1,.36))*N,R(.45,.87)*N,N*.0045,N*.0006,5);
                }
                int count=kind==3?6:3;
                for(int chip=0;chip<count;chip++){
                    double depth=R(.046,.154)*N,half=R(.042,.173)*N,s=R(.08,.95)*N;
                    bool along=chip%2==1;
                    for(int j=0;j<Math.Min(N,depth*1.4);j++)
                    for(int i=Math.Max(0,(int)(s-half*1.5));i<Math.Min(N,s+half*1.5);i++){
                        double a=Math.Abs((i-s)/half),b=j/depth;
                        double d=a+b+.125*Math.Sin(i*.22+j*.08)+.062*Math.Sin(i*.63-j*.24)+R(-.038,.038);
                        int y=chip%3==1?N-1-j:j,idx=along?i*N+y:y*N+i;
                        field[idx]=Math.Max(field[idx],.32*Sat((1.-d)*5.)*(1.-.57*b));
                    }
                }
                for(int y=0;y<N;y++)for(int x=0;x<N;x++){
                    int i=cell%2==1?y:x,j=cell%2==1?x:y;
                    if((cell&4)!=0)i=N-1-i;
                    if((cell&8)!=0)j=N-1-j;
                    int at=(cell/4*N+y)*stride+4*(cell%4*N+x)+1;
                    double old=channels[at]/255.,damage=field[j*N+i];
                    double margin=Sat(Math.Min(Math.Min(x,y),Math.Min(N-1-x,N-1-y))/5.);
                    channels[at]=(byte)Math.Round(255.*Math.Min(old,Math.Max(.055,old-damage*margin)));
                }
            }
            using(var target=new Bitmap(rect.Width,rect.Height,PixelFormat.Format32bppArgb)){
                var targetBits=target.LockBits(rect,ImageLockMode.WriteOnly,PixelFormat.Format32bppArgb);
                Marshal.Copy(channels,0,targetBits.Scan0,channels.Length);
                target.UnlockBits(targetBits);
                target.Save(dest,ImageFormat.Png);
                Console.WriteLine("V3.2 terrain depth buffer: {0} x {1}, 16 fracture fields",rect.Width,rect.Height);
            }
        }
    }
}
'@
$source=$source -replace '(\d)\.(?![0-9A-Za-z_])','$1.0'
Add-Type -TypeDefinition $source -ReferencedAssemblies @('System.Console','System.Drawing.Common','System.Drawing.Primitives','System.Runtime.InteropServices','System.Private.Windows.Core','System.Private.Windows.GdiPlus')
[HM24CourtDepth]::Build((Join-Path $root 'V6_AIRelief/03_BakedPBR/UE5_Ready/T_HM_Flagstone_Height4_RGBA.png'),(Join-Path $root 'PlanA24/T_HM_A24_Height4.png'))
