from draw import *
from functools import lru_cache
from scipy.signal import resample_poly
import imageio_ffmpeg,soundfile as sf,subprocess
ff=imageio_ffmpeg.get_ffmpeg_exe()
W,H,FPS=960,648,60
full=['reload','reload_empty']
labels=['普通换弹','空仓换弹']
slate='#0d1720';fg='#ecf1f2';dim='#a7bac5';amber='#efbd81';mint='#70dcca'
@lru_cache(None)
def font(sz,typ=0):
    return ImageFont.truetype('C:/Windows/Fonts/'+['msyhbd.ttc','msyh.ttc','consola.ttf','bahnschrift.ttf'][typ],sz)
def text(d,x,y,t,c=fg,size=24,face=0,anc='lm'):
    d.text((x,y),t,font=font(size,face),anchor=anc,fill=c)
def titlebar(before):
    canvas=Image.new('RGB',(W*2,78),slate);d=ImageDraw.Draw(canvas)
    for i in (0,1):
        x=i*W;color=mint if i else amber
        name='G18   /   V9 手部修正' if i else ('G18   /   游戏接入版' if before else 'GMod   /   X13 Auto')
        note='R2    ·    BLENDER' if i else ('R1    ·    BLENDER' if before else 'MDL    ·    HEV 手套')
        d.rounded_rectangle((x+26,20,x+31,56),2,fill=color)
        text(d,x+50,39,name,fg,29)
        text(d,x+W-27,39,note,color,20,1,'rm')
    d.rectangle((W-1,13,W+1,64),fill='#324656')
    return np.array(canvas)
def footer(i,total,rate,label,key,start):
    a=Image.new('RGB',(W*2,88),slate);d=ImageDraw.Draw(a)
    text(d,31,42,label,fg,27)
    d.rounded_rectangle((365,19,546,67),radius=9,fill='#223745')
    text(d,456,42,'1×  原速' if rate==1 else '0.5×  慢放',mint if rate!=1 else fg,22,0,'mm')
    st=589;end=1540
    d.line((st,43,end,43),fill='#344b5b',width=5)
    for j in range(9):
        px=st+(end-st)*j/8;d.line((px,53,px,60),fill='#637985',width=2)
    t=st+(end-st)*i/max(total-1,1)
    d.line((st,43,t,43),fill=mint,width=5);d.ellipse((t-5,38,t+5,48),fill=fg)
    elapsed=start+i*rate/FPS
    text(d,1580,43,'%.3f s'%elapsed,fg,24,2)
    text(d,1889,43,'F %05.1f'%(elapsed*60),dim,22,2,'rm')
    return np.asarray(a)
def sound(key,duration,start,rate):
    sr=48000
    track=np.zeros(round(duration*sr))
    # The project uses G18 duplicates of the original M4HK416 contact clips.
    events=[('mag_out',.60),('mag_insert',1.08),('mag_seat',1.20)] if key=='reload' else [('mag_out',.30),('mag_insert',26/30-.12),('mag_seat',26/30),('bolt_release',1.4)]
    for n,t in events:
        path=root/'SourceAssets'/('M4AnimationAudit20260910' if n=='bolt_release' else 'M4HK416AudioEmpty20260909')/'Audio'/(n+'.wav')
        x,h=sf.read(path,always_2d=True)
        x=resample_poly(x.mean(1),sr*int(1/rate),h)
        offset=int(round((t-start)*sr/rate))
        i=max(0,-offset);j=min(len(x),len(track)-offset)
        if j>i:track[offset+i:offset+j]+=x[i:j]
    fade=min(int(sr*.018),len(track)//3);track[:fade]*=np.linspace(0,1,fade);track[-fade:]*=np.linspace(1,0,fade)
    return track*.95
def p_read(key):
    a=np.load(job/(key+'_read.npz'));return a['p'].astype('d')
def capture(m,stage,key,start,stop,detail=None):
    a=p_read(key);frames=len(a)
    if detail:
        old=load_pose(work/'Single'/(key+'.npz'))
        # Matrices sampled at the same source frames. For close review only, pair at 60Hz and repeat at half speed.
        ids=[I(q+'_'+detail) for q in ['hand','thumb_02','thumb_03','index_02','middle_01','pinky_01','ring_02']]
        center=pos(a[:,ids]).mean(1)
        center=blur(center,3.45,axis=0,mode='nearest')
        width=16.3 if detail=='l' else 15.6
    else:
        x=native_track(key,frames);m.reference()
    cache=[]
    for j in range(start,stop,2 if detail else 1):
        sc=np.ones(len(ns))
        if detail:
            focus=center[j];fov=np.degrees(2*np.arctan2(width,max(-focus[1],9)))
            prev,scale=old
            left=stage.frame(m.placed(prev[j//2],scale[j//2],True),focus=focus,fov=fov)
            right=stage.frame(m.placed(a[j],sc),focus=focus,fov=fov)
        else:
            left=stage.frame(m.authored(x[j]),fov=94)
            right=stage.frame(m.placed(a[j],sc),fov=94)
        frame=np.hstack((left,right));frame[:,W-1:W+1]=[43,61,74]
        ok,data=cv2.imencode('.jpg',frame,[cv2.IMWRITE_JPEG_QUALITY,97])
        cache.append(data)
        if j==((start+stop)//4)*2 or (not detail and j in [72,96,124,154,185]):
            Image.fromarray(frame).resize((1280,432),Image.Resampling.LANCZOS).save(job/f'pair_{key}_{j}_{detail}.jpg',quality=94)
    return cache

def movie(compare):
    m=Models();stage=Stage(W,H,1.44)
    header=titlebar(compare)
    name='G18_R2_Hands_Detail' if compare else 'G18_R2_X13_Sync'
    tmp=job/(name+'_picture.mp4')
    aud=job/(name+'.wav')
    out=job/(name+'.mp4')
    music=[];timeline=[]
    proc=subprocess.Popen([ff,'-y','-loglevel','error','-f','rawvideo','-s',f'{W*2}x{H+166}','-pix_fmt','rgb24','-r','60','-i','-','-an','-c:v','libx264','-threads','5','-preset','veryfast','-crf','15','-pix_fmt','yuv420p',str(tmp)],stdin=subprocess.PIPE)
    def add(cache,rate,key,name,first,kind):
        ids=list(range(0,len(cache),2 if rate==1 else 1)) if not kind else [x for x in range(len(cache)) for _ in range(2)]
        music.append(sound(key,len(ids)/60,first,rate))
        timeline.append([key,rate,len(ids),first])
        for i,j in enumerate(ids):
            frame=cv2.imdecode(cache[j],cv2.IMREAD_COLOR)
            title=footer(i,len(ids),rate,name,key,first)
            for z in [header,frame,title]:proc.stdin.write(z.tobytes())
        print('cut',timeline[-1],flush=True)
    if compare:
        for key,side,a,b,name in [('reload','r',5,100,'普通换弹  ·  持枪手'),('reload','l',31,90,'普通换弹  ·  双匣交接'),('reload_empty','l',32,86,'空仓换弹  ·  托匣与回位'),('reload_empty','r',9,103,'空仓换弹  ·  持枪手')]:
            cache=capture(m,stage,key,a*2,b*2,side)
            add(cache,.5,key,name,a/60,side)
    else:
        cache=[capture(m,stage,k,0,len(p_read(k))-1)for k in full]
        for rate in [1,.5]:
            for j,k in enumerate(full):
                add(cache[j],rate,k,labels[j],0,None)
    proc.stdin.close()
    if proc.wait():raise RuntimeError('video failed')
    sf.write(aud,np.concatenate(music),48000)
    subprocess.run([ff,'-loglevel','error','-y','-i',str(tmp),'-i',str(aud),'-c:v','copy','-c:a','aac','-b:a','192k','-movflags','+faststart',str(out)],check=True)
    (job/(name+'.json')).write_text(json.dumps(timeline))
    print(out,flush=True)
if __name__=='__main__':movie(sys.argv[1]=='detail')
