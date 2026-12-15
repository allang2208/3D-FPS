"""Review original HY-Motion samples or an explicitly selected timing study."""
import argparse
import json
import math
from pathlib import Path
import subprocess
import numpy as np
from numba import njit
from PIL import Image, ImageDraw, ImageFont
import imageio_ffmpeg
from scipy.spatial.transform import Rotation

@njit
def draw_solid(im, zbuf, center, form, color, ext):
    cx,cy,cz=center
    h,w=zbuf.shape
    for y in range(max(0,int(cy-ext[1])-1),min(h,int(cy+ext[1])+2)):
        dy=y-cy
        for x in range(max(0,int(cx-ext[0])-1),min(w,int(cx+ext[0])+2)):
            dx=x-cx
            b=form[2,0]*dx+form[2,1]*dy
            c=form[0,0]*dx*dx+2*form[0,1]*dx*dy+form[1,1]*dy*dy-1
            det=b*b-form[2,2]*c
            if det<=0: continue
            dz=(-b+math.sqrt(det))/form[2,2]
            if zbuf[y,x] >= cz+dz: continue
            zbuf[y,x]=cz+dz
            nx=form[0,0]*dx+form[0,1]*dy+form[0,2]*dz
            ny=form[1,0]*dx+form[1,1]*dy+form[1,2]*dz
            nz=b+form[2,2]*dz
            mag=1/math.sqrt(nx*nx+ny*ny+nz*nz)
            nx*=mag
            ny*=mag
            nz*=mag
            key=max(0,-.54*nx-.72*ny+.435*nz)
            shade=.44+.54*key-.07*ny
            edge=max(0,.89*nx-.4*ny-.16*nz)**3
            shine=max(0,-.38*nx-.515*ny+.769*nz)**32
            for i in range(3):
                rgb=shade*color[i]+edge*(60+i*12)+shine*40+((1-nz)**4)*(13+i*5)
                im[y,x,i]=min(255,max(0,rgb))


def norm(x):
    return x / max(1e-8,np.linalg.norm(x))


def ortho(axis, side):
    up=norm(axis)
    front=norm(np.cross(side,up))
    return np.column_stack((np.cross(up,front),up,front))


def geom(p, staff, counter, study):
    # Unmodified world joint tracks. Rounded solid segments keep shoulders
    # and elbows readable from both sides without hiding a generated bend.
    white=(219,227,234)
    ink=(60,80,103)
    azure=(42,196,248)
    slate=(146,171,199)
    side=norm(p[16]-p[17])
    hip=norm(p[1]-p[2])
    trunk=ortho(p[12]-p[3],side)
    pelvis=ortho(p[3]-p[0],hip)
    neck=ortho(p[15]-p[12],side)
    front=neck[:,2]
    result=[]
    def ball(c,scale,color,base=trunk):
        result.append((c,base*np.array(scale),np.array(color,np.float64)))
    def bone(a,b,rx,rz,col,tangent=side,margin=.027):
        u=norm(b-a)
        if abs(u@tangent)>.96: tangent=trunk[:,2]
        ball((a+b)/2,(rx,np.linalg.norm(b-a)/2+margin,rz),col,ortho(u,tangent))

    ball(p[0]-.012*pelvis[:,1],(.149,.121,.103),ink,pelvis)
    ball(p[3],(.117,.146,.091),slate)
    top=(p[16]+p[17])/2
    ball(.45*p[6]+.55*top,(.169,.181,.114),white)
    bone(p[16],p[17],.077,.080,white,trunk[:,1],.02)
    bone(top,p[12],.062,.062,ink)
    head=p[15]+neck[:,1]*.052+front*.015
    ball(head,(.089,.125,.10),white,neck)
    ball(head+front*.064,(.083,.039,.053),ink,neck)
    ball(head+front*.112,(.040,.006,.007),azure,neck)
    for j in (0,1):
        h,k,a,toe=p[1+j],p[4+j],p[7+j],p[10+j]
        s,e,rw=p[16+j],p[18+j],p[20+j]
        bone(h,k,.083,.090,slate,hip,.049)
        ball(k,.063,ink)
        bone(k,a,.059,.066,white,hip,.032)
        ball(a,.048,ink)
        foot=ortho(np.array([0.,1.,0.]),np.cross(np.array([0.,1.,0.]),toe-a))
        ball(.61*a+.39*toe-np.array([0,.018,0]),(.055,.051,.128),slate,foot)
        base=azure if j else ((251,151,78) if counter else white)
        ball(s,.079,base)
        bone(s,e,.057,.060,base,margin=.033)
        ball(e,.046,ink)
        bone(e,rw,.049,.051,base,margin=.022)
        ball(rw,.036,ink)
        hand=rw+norm(rw-e)*.051
        if j and study:
            hand=rw+np.array([0,0,.046])
        bone(rw,hand,.047,.044,(105,234,255) if j else ((255,193,109) if counter else white),margin=.043)
        if j and staff:
            # The guide is rigid. In the original take no wrist correction is made.
            top=hand+np.array([.0,.405,.0])
            end=hand-np.array([.0,1.058 if study else 1.075,.0])
            brass=(255,190,97)
            bone(end,top,.017,.017,(210,153,93),margin=0.)
            ball(end,(.020,.032,.020),brass)
            ball(top,(.057,.087,.057),(87,218,255))
            for dist in (.094,.15,.366):
                ball(top-np.array([0,dist,0]),(.032,.021,.032),brass)
    return result


class Panel:
    def __init__(self,data,slot,width,height,font,staff,yaw,counter,study):
        self.slot=slot
        self.w=width
        self.h=height
        self.data=data
        self.font=font
        self.staff=staff
        self.counter=counter
        self.study=study
        self.scale=min(width/2.22,height/(2.96 if staff else 2.55))
        self.cam=Rotation.from_euler('yx',[-yaw,-7],degrees=True).as_matrix()
        # X image axis, down-screen axis, then depth towards the camera.
        self.cam[1]*=-1
        self.origin=np.array([width*.5,height*.902,0.])
        y,x=np.indices((height,width))
        u=(x-width*.5)/width
        v=(y-height*.45)/height
        f=np.clip(1-2.3*(u*u+v*v),0,1)
        raw=np.array([15,21,30])+f[...,None]*np.array([13,18,27])
        floor=np.clip((v-.245)*6.,0,1)
        raw+=floor[...,None]*np.array([14,18,23])
        self.stage=Image.fromarray(raw.astype('uint8'))
        d=ImageDraw.Draw(self.stage)
        for radius,col in ((.72,(45,59,76)),(.52,(43,58,74)),(.50,(56,73,91))):
            x0,y0=self.origin[:2]
            a=radius*self.scale
            d.ellipse((x0-a,y0-a*.1219,x0+a,y0+a*.1219),outline=col,width=2)
        d.line((width*.5-12,height*.902,width*.5+12,height*.902),fill=(72,85,104),width=2)
        label=chr(64+slot) if counter else f'{slot:02d}'
        d.text((width*.055,height*.044),label,font=font,fill=(92,211,252))
        self.stage=np.asarray(self.stage)
        self.xx=x
        self.yy=y

    def frame(self,frame):
        p=self.data[frame]
        base=self.stage.copy()
        zbuf=np.full((self.h,self.w),-1e8,dtype=np.float32)
        for a,b in [(7,10),(8,11)]:
            x,y,_=self.origin+self.cam@((p[a]+p[b])*.5*[1,0,1])*self.scale
            area=(slice(max(0,int(y-22)),int(y+23)),slice(max(0,int(x-100)),int(x+100)))
            dark=np.exp(-((self.xx[area]-x)/(.155*self.scale))**2-((self.yy[area]-y)/(.025*self.scale))**2)
            base[area]=(base[area]*(1-.7*dark[...,None])).astype('uint8')
        for pos,shape,color in geom(p,self.staff,self.counter,self.study):
            a=self.cam@shape*self.scale
            ell=a@a.T
            draw_solid(base,zbuf,self.origin+self.cam@pos*self.scale,np.linalg.inv(ell),color,np.sqrt(np.diag(ell)))
        return Image.fromarray(base).resize((self.w//2,self.h//2),Image.Resampling.LANCZOS)


def read_take(root, tag):
    rnd, variant=map(int,tag.split('.'))
    prefix=f'pavel_slam_r{rnd}'
    batch=root/f'R{rnd}'
    meta=json.loads((batch/'provenance.json').read_text(encoding='utf-8'))
    path=batch/'Candidates'/f'{prefix}_v{variant:02d}.npz'
    with np.load(path,allow_pickle=False) as npz:
        j=npz['joints3d'][:,:22,:].astype(float)
        tr=npz['trans'].astype(float)
        fps=float(npz['fps'])
        seed=int(npz['seed'])
    if np.ptp(j[:,0],axis=0).max()<1e-5:
        j+=tr[:,None,:]
    j[:,:,1]-=np.percentile(j[:,[7,8,10,11],1],1)-.031
    j[:,:,[0,2]]-=j[0,0,[0,2]]
    # Remove initial yaw only. Translation, turning, timing and leverage remain.
    x=j[0,1]-j[0,2]
    yaw=math.atan2(x[2],x[0])
    j=j@Rotation.from_euler('y',yaw).as_matrix().T
    return j,fps,dict(source=tag,seed=seed,file=path.name,engine=meta['engine'],job_id=meta['job_id'])


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--source',type=Path,required=True)
    ap.add_argument('--out',type=Path,required=True)
    ap.add_argument('--takes',nargs=4)
    ap.add_argument('--study',action='store_true',help='Combine selected lifts and strikes on the five-second game clock')
    ap.add_argument('--name',default='Pavel')
    ap.add_argument('--staff',action='store_true')
    ap.add_argument('--counter',action='store_true',help='Emphasize both arms and identify the new takes by letter')
    ap.add_argument('--strike',action='store_true',help='Compare half-speed excerpts aligned on peak downward wrist speed')
    ap.add_argument('--yaw',type=float,default=22)
    opts=ap.parse_args()
    if opts.study:
        from impact_audition import make
        captures=[make(opts.source,i) for i in range(4)]
    elif opts.takes:
        captures=[read_take(opts.source,tag) for tag in opts.takes]
    else:
        ap.error('Choose --takes or --study')
    if opts.strike:
        windows=[]
        for j,fps,info in captures:
            y=j[:,21,1]
            peak=int(np.argmin(y[3:]-y[:-3]))+2
            # Shift the start of each excerpt without warping individual poses.
            idx=np.arange(247,338) if opts.study else np.clip(np.arange(peak-24,peak+23),0,len(j)-1)
            windows.append((j[idx],15.,dict(info,peak_frame=peak)))
        captures=windows
    opts.out.mkdir(parents=True,exist_ok=True)
    w,h=396,352
    font=ImageFont.truetype('C:/Windows/Fonts/msyhbd.ttc',37)
    panels=[Panel(x[0],i+1,2*w,2*h,font,opts.staff,opts.yaw,opts.counter,opts.study) for i,x in enumerate(captures)]
    n=max(len(x[0]) for x in captures)
    fps=int(captures[0][1])
    stem=opts.out/opts.name
    args=[imageio_ffmpeg.get_ffmpeg_exe(),'-loglevel','error','-f','rawvideo','-vcodec','rawvideo','-pixel_format','rgb24','-s',f'{w*2+2}x{h*2+2}','-r',str(fps),'-i','-','-an','-c:v','libx264','-crf','14','-pix_fmt','yuv420p','-movflags','+faststart','-y',str(stem.with_suffix('.mp4'))]
    proc=subprocess.Popen(args,stdin=subprocess.PIPE)
    sheet=Image.new('RGB',(6*298,4*266),(45,58,71))
    snaps=([0,65,245,291,300,323] if opts.study and not opts.strike else list(np.rint(np.linspace(0,n-1,6)).astype(int)))
    for k in range(n):
        im=Image.new('RGB',(w*2+2,h*2+2),(56,71,88))
        for i,panel in enumerate(panels):
            view=panel.frame(min(k,len(panel.data)-1))
            im.paste(view,((i%2)*(w+2),(i//2)*(h+2)))
            if k in snaps:
                sheet.paste(view.resize((296,264),Image.Resampling.LANCZOS),(snaps.index(k)*298,i*266))
        proc.stdin.write(im.tobytes())
    proc.stdin.close()
    if proc.wait(): raise RuntimeError('MP4')
    sheet.save(str(stem)+'_sheet.png')
    filters='fps=15,split[p][v];[p]palettegen=max_colors=248:stats_mode=full[map];[v][map]paletteuse=dither=bayer:bayer_scale=4:diff_mode=rectangle'
    subprocess.run([args[0],'-loglevel','error','-i',str(stem.with_suffix('.mp4')),'-vf',filters,'-loop','0','-y',str(stem.with_suffix('.gif'))],check=True)
    info=[dict(id=chr(65+i) if opts.counter else i+1,**x[2]) for i,x in enumerate(captures)]
    stem.with_suffix('.json').write_text(json.dumps(info,indent=2),encoding='utf8')
    if opts.staff:
        print('PAVEL_GUIDE',stem,flush=True)
        return
    payload=[np.round(x[0],4).tolist() for x in captures]
    html=Path(__file__).with_name('candidate_viewer.html').read_text(encoding='utf8')
    if opts.counter:
        html=html.replace("'0'+(i+1)",'String.fromCharCode(65+i)').replace(":'#c4d2e4'",":[16,18,20].includes(b)?'#ff9a51':'#c4d2e4'").replace('蓝色为右臂。','蓝色为右臂，橙色为左臂。')
    if opts.study:
        html=html.replace('原始动作保留身体位移，未加杖体、坎肩或特效。','Colab 分段组合预演，已调整落杖时间和双脚位置。未加坎肩或特效。')
    stem.with_suffix('.html').write_text(html.replace('__DATA__',json.dumps(payload,separators=(',',':'))).replace('__FPS__',str(fps)),encoding='utf8')
    print('PAVEL_PREVIEWS',stem,flush=True)


if __name__=='__main__':
    main()
