"""Two-camera review render. CPU raster, real triangles, original PBR maps. No pre-rendered sprites."""
import os
os.environ['OPENBLAS_NUM_THREADS']='1'
os.environ['NUMBA_NUM_THREADS']='5'
from playback import *
from numba import prange
from PIL import Image,ImageDraw,ImageFont
from math import sqrt,sin,cos,exp,pi
import imageio_ffmpeg as video
from concurrent.futures import ThreadPoolExecutor

cv2.setNumThreads(2)
DIRS=np.array([[cos(i*2.39996),sin(i*2.39996)] for i in range(28)])
@njit(parallel=True,cache=True)
def shade(dep,rgb,n,mask,cam,scale,ctr,feet,speed,detail,ao):
    h,w=dep.shape
    out=np.empty((h,w,3),'B')
    for y in prange(h):
        for x in range(w):
            u=x/w-.5;v=y/h-.5
            z=dep[y,x]
            if mask[y,x]==0:
                val=35+40*exp(-3.8*(u*u+(v+.04)**2))
                # Ground plane and foot shadows. Weight and radius follow the animated soles.
                cy=cam[1,2]
                if not detail and cy>.001:
                    depth=(-100-ctr[1]-(y-.5*h)/scale*cam[1,1])/cy
                    gx=ctr[0]+(cam[0,0]*(x-.5*w)+cam[0,1]*(y-.5*h))/scale+cam[0,2]*depth
                    gz=ctr[2]+(cam[2,0]*(x-.5*w)+cam[2,1]*(y-.5*h))/scale+cam[2,2]*depth
                    fade=exp(-.000017*(gx*gx+gz*gz))
                    if fade>.005:
                        val+=fade*21.
                        line=min(abs((gx+25)%50.-25.),abs((gz+25+speed)%50.-25.))
                        if line<.55:val+=6.5*fade*(1-line/.55)
                        sh=.36*exp(-.00021*(gx*gx+1.5*(gz-4)**2))
                        for j in range(2):
                            for k in range(3):
                                a,b,c=feet[j*3+k]
                                e=max(0.,b+100.)
                                d=(gx-a)**2+(gz-c)**2
                                sh+=.48*exp(-.007*d/(1+.1*e)-.19*e)+.11*exp(-.001*d-.08*e)
                        val*=exp(-sh*1.48)
                out[y,x,0]=val*.85
                out[y,x,1]=val*.98
                out[y,x,2]=val*1.09
                continue
            nx,ny,nz,rough,metal=n[y,x]
            key=max(0.,-.59*nx-.65*ny+.48*nz)
            fill=max(0.,.85*nx-.3*ny+.42*nz)
            rim=max(0.,.8*nx-.46*ny-.38*nz)
            edge=max(0.,-.93*nx-.29*ny-.24*nz)
            glint=max(0.,-.35*nx-.36*ny+.86*nz)**(7.+38.*(1.-rough))
            spec=(8.+metal*43.+17.*(1-rough))*glint+max(0.,-.84*nx-.42*ny+.35*nz)**12*32
            occ=0.
            for i in range(28):
                r=(.56+i*.39)*scale
                xx=int(x+DIRS[i,0]*r+.5);yy=int(y+DIRS[i,1]*r+.5)
                if xx<0 or yy<0 or xx>=w or yy>=h:continue
                dz=dep[yy,xx]-z
                if abs(dz)<18*scale:
                    cosine=(nx*(xx-x)+ny*(yy-y)+nz*dz)/sqrt(r*r+dz*dz)
                    occ+=max(0.,cosine-.09)*(1.-abs(dz)/(18*scale))
            atten=max(.35,1.-occ/22.)**1.4
            for k in range(3):
                light=.70+(.82-.10*k)*key+(.17+.079*k)*fill
                col=rgb[y,x,k]*light+spec+(88-18*k)*rim**1.9+(20+13*k)*edge**2.6
                col=col*atten
                col=col if col<204. else 204.+49*(1-exp(-(col-204)/49))
                out[y,x,k]=min(255.,max(0.,col))
    return out

def view(models,center,dr,extent,feet,travel,side=800,detail=False,up=(0,1,0),superpx=1.35):
    size=int(side*superpx)
    scale=size/extent
    dep,rgb,n,mask,cam=render(models,center,dr,size,size,scale,up)
    im=shade(dep,rgb,n,mask,cam,scale,np.array(center,float),feet,travel,detail,1.)
    return cv2.resize(im,(side,side),interpolation=cv2.INTER_AREA)

def shot(movie,name,i,detail=False,side=800,superpx=1.35):
    d=movie.data
    models=movie.pose(name,i)
    travel=i*{'Idle':0,'Walk':140/84,'Run':264/48}[name]
    def bone(n):
        ix=list(d['keys']).index(n)
        m=d[name][i,ix]
        return m[:,:3]@d['heads'][ix]+m[:,3],m[:,:3]
    feet=[]
    for s,k in ((1,'_l'),(-1,'_r')):
        a,r=bone('foot'+k)
        for b in ([-s*1.5,-16.7,-4],[s*2,-16.1,8],[s*4.5,-16.65,19]):feet.append(a+r@b)
    feet=np.array(feet)
    if detail:
        h,r=bone('shears')
        a=view(models,h-r[:,1]*1.,r[:,2],161,feet,0,side,True,r[:,1],superpx)
        grip=(bone('socket_l')[0]+bone('socket_r')[0])*.5
        b=view(models,grip+[0,2,0],[.49,.26,1],89,feet,0,side,True,superpx=superpx)
    else:
        c1=[0,-3,40] if name!='Run' else [10,-4,47]
        c2=[0,-3,53] if name!='Run' else [3,-6.5,40.4]
        a=view(models,c1,[-.65,.18,1],228 if name!='Run' else 221,feet,travel,side,False,superpx=superpx)
        b=view(models,c2,[1,.115,.18],228 if name!='Run' else 256,feet,travel,side,False,superpx=superpx)
    return a,b

LABELS={'Idle':'待机','Walk':'行走','Run':'奔跑','Grip':'开合与握持'}
FRAMES={'Idle':288,'Walk':84,'Run':48,'Grip':288}
def font(n,b=False):
    return ImageFont.truetype('C:/Windows/Fonts/msyh'+('bd' if b else '')+'.ttc',n)
def surround(name):
    im=Image.new('RGB',(1600,900),'#121a20');dr=ImageDraw.Draw(im)
    dr.text((24,13),'枯枝兜帽',font=font(28,True),fill='#f1e9dc')
    dr.text((170,15),'／   '+LABELS[name],font=font(25),fill='#e5b073')
    dr.text((1574,20),'BRIAR HOOD     /     R1       •       60 FPS',anchor='ra',font=font(17,True),fill='#a2b1ba')
    dr.text((25,860),'双刃正视' if name=='Grip' else '前侧视角',font=font(20),fill='#b4c3cb')
    dr.text((825,860),'手部近景' if name=='Grip' else '侧面视角',font=font(20),fill='#b4c3cb')
    info={'Idle':'4.80 s     /     呼吸 · 观察 · 合剪','Walk':'1.40 s     /     1.00 m/s','Run':'0.80 s     /     3.30 m/s','Grip':'4.80 s     /     同步近景'}
    dr.text((1570,860),info[name],anchor='ra',font=font(20),fill='#e1d3c0')
    return np.array(im)

def review(movie,out,name):
    base=surround(name)
    count=FRAMES[name]
    writer=video.write_frames(str(out/(name+'.mp4')),(1600,900),fps=60,codec='libx264',quality=None,pix_fmt_in='rgb24',pix_fmt_out='yuv420p',macro_block_size=1,output_params=['-threads','4','-preset','fast','-crf','15','-movflags','+faststart'])
    writer.send(None)
    gif=[]
    for i in range(count):
        a,b=shot(movie,'Idle' if name=='Grip' else name,i,name=='Grip')
        base[54:854,:800]=a;base[54:854,800:]=b
        base[54:854,799:801]=[33,43,51]
        base[850:854,:int(1600*(i+1)/count)]=[204,148,88]
        writer.send(base)
        if i%4==0:
            pane=b if name in ('Run','Walk') else a
            gif.append(Image.fromarray(cv2.resize(pane,(432,432),interpolation=cv2.INTER_AREA)))
        if i=={'Idle':24,'Run':17,'Walk':43,'Grip':148}[name]:
            Image.fromarray(base).save(out/(name+'.jpg'),quality=97,subsampling=0)
    writer.close()
    dt=[int(round((i+1)*100/15)-round(i*100/15))*10 for i in range(len(gif))]
    gif[0].save(out/(name+'.gif'),append_images=gif[1:],save_all=True,duration=dt,loop=0,optimize=False)
    print('Saved',name,flush=True)
if __name__=='__main__':
    src,output=map(Path,sys.argv[1:3])
    movie=Movie(src/'Master/BriarHood.npz',src)
    for name in sys.argv[3:]:review(movie,output,name)
