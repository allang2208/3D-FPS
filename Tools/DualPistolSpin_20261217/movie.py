"""Render 60 fps, with true sub-frame geometry samples during the flourish.
The quarter-speed edit uses the separate 120 Hz render without optical-flow interpolation."""
from rig import *
from render import Playback,Stage,Image,cv2,time
from spin import phase
import imageio_ffmpeg as ff,subprocess
F=ff.get_ffmpeg_exe()
W,H=1600,900
def rotate_at(axis,point,gun,t):
    a=-2.*np.pi*phase(gun,np.array([t]))[0]
    return mat(p=point)@mat(Rot.from_rotvec(axis*a).as_matrix())@mat(p=-point)
def between(play,i,frac):
    orig=play.cam;old=play.b
    poses=[]
    for j,w in enumerate(play.w):
        current=old[j][i:i+2].astype('d')
        interp=mix(current[0],current[1],frac)
        # Integrate the rotation at the physical index contact, not linearly between adjacent muzzle positions.
        for section in play.c['tracks'][j]['spins']:
            t=i-section['strike']
            if not 17<=t<=45:continue
            v=np.array(section['axis']);pt=np.array(section['center'])
            g0,g1=current[:,w.wp]
            rest=g0@inv(rotate_at(v,pt,w.key,t))
            end=g1@inv(rotate_at(v,pt,w.key,t+1))
            g=mix(rest,end,frac)@rotate_at(v,pt,w.key,t+frac)
            interp[w.gun]=g@inv(g0)@current[0,w.gun]
        poses.append({i:interp})
    play.cam={i:mix(orig[i],orig[i+1],frac)};play.b=poses
    try:return stage.draw(play,i)
    finally:play.cam=orig;play.b=old
def encoder(path,rate):
    return subprocess.Popen([F,'-loglevel','error','-y','-f','rawvideo','-pix_fmt','rgb24','-video_size',f'{W}x{H}','-r',str(rate),'-i','-','-c:v','libx264','-threads','4','-preset','veryfast','-crf','12','-pix_fmt','yuv420p',str(path)],stdin=subprocess.PIPE)
def start():
    global stage
    stage=Stage(W,H,1.36)
    for j,c in enumerate(json.loads((studio/'Timeline.json').read_text(encoding='utf8'))):
        if len(sys.argv)>1 and str(j) not in sys.argv[1:]:continue
        play=Playback(c)
        enc=encoder(job/(c['name']+'.mp4'),60)
        zoom=encoder(job/(c['name']+'_turn.mp4'),120) if j<2 else None
        marks=[f for f,h,k,*_ in c['events'] if k=='strike']
        try:
            for i in range(c['end']):
                image=stage.draw(play,i)
                strike=next((f for f in marks if f-4<=i<f+52),None)
                if strike is not None:
                    tick=i-strike
                    if zoom:
                        extra=between(play,i,.5)
                        zoom.stdin.write(image.tobytes());zoom.stdin.write(extra.tobytes())
                    if 22<=tick<=42 or 6<=tick<=19:
                        # A short shutter at full speed; the inspection version is tack sharp.
                        before=between(play,i-1,.855);after=between(play,i,.145)
                        image=cv2.addWeighted(image,.56,cv2.addWeighted(before,.5,after,.5,0.),.44,0.)
                enc.stdin.write(image.tobytes())
        finally:
            for v in (enc,zoom):
                if v:
                    v.stdin.close()
                    if v.wait():raise RuntimeError('Video encoder')
        print('Rendered',c['name'],flush=True)
if __name__=='__main__':start()
