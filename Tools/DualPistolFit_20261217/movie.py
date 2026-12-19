from render import *
import imageio_ffmpeg as ff,subprocess
F=ff.get_ffmpeg_exe()
W,H=1600,900
def shoot():
    st=Stage(W,H,1.28)
    for ch,c in enumerate(json.load(open(studio/'Timeline.json',encoding='utf8'))):
        if len(sys.argv)>1 and str(ch) not in sys.argv[1:]:continue
        play=Playback(c)
        path=job/(c['name']+'.mp4')
        enc=subprocess.Popen([F,'-loglevel','error','-y','-f','rawvideo','-pix_fmt','rgb24','-video_size',f'{W}x{H}','-r','60','-i','-','-c:v','libx264','-threads','5','-preset','veryfast','-crf','12','-pix_fmt','yuv420p',str(path)],stdin=subprocess.PIPE)
        ts=time.time()
        try:
            for i in range(c['end']):
                image=st.draw(play,i)
                if i in (66,100,178,357,470,473,615,786):Image.fromarray(image).save(job/(c['name']+'_%04d.png'%i))
                enc.stdin.write(image.tobytes())
                if i%180==0:print(c['name'],i,'/',c['end'],round(time.time()-ts,1),flush=True)
        finally:
            enc.stdin.close();code=enc.wait()
        if code:raise RuntimeError(code)
        print('shot',c['name'],time.time()-ts,flush=True)
if __name__=='__main__':shoot()
