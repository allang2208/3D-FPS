"""Render every actual 120 Hz pose once. The comparison edit never estimates in-between motion."""
from rig import *
from dailies import cast
from render import Stage,Image
import imageio_ffmpeg as ff,subprocess as sp
F=ff.get_ffmpeg_exe()
W=1600;H=900
def enc(path):
    return sp.Popen([F,'-loglevel','error','-y','-f','rawvideo','-pix_fmt','rgb24','-video_size',f'{W}x{H}','-r','120','-i','-','-c:v','libx264','-threads','5','-preset','veryfast','-crf','11','-pix_fmt','yuv420p',str(path)],stdin=sp.PIPE)
def render():
    scenes=json.loads((studio/'Timeline.json').read_text(encoding='utf8'))
    st=Stage(W,H,1.28)
    for k,c in enumerate(scenes):
        r,t=cast(c)
        for name,subject in [('Original',r),('Whip',t)]:
            v=enc(job/(name+str(k)+'.mp4'))
            for i in range(c['end']):
                img=st.draw(subject,i)
                if k==0 and i in [57,58,89,103,116]:Image.fromarray(img).save(job/(name+str(i)+'.jpg'),quality=96)
                v.stdin.write(img.tobytes())
            v.stdin.close()
            if v.wait():raise RuntimeError(name)
            print(k,name,flush=True)
if __name__=='__main__':render()
