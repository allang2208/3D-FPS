"""Offline R2 motion delivery, native 60 Hz. R1 is frozen for the final 24 frames only."""
import sys,os,subprocess
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import studio as s
out=Path(os.environ['TIDE_REVIEW'])
orig=Path(os.environ['OLD_REVIEW'])/'Tide_v03.mp4'
src=Path(os.environ['STAR'])/'Tracks/Star.npz'
d=np.load(src)
T,b,P=d['matrices'],d['carry'],d['positions']
s.W,s.H=720,1000
s.screen=s.ctx.framebuffer([s.ctx.renderbuffer((s.W,s.H),4,samples=4)],s.ctx.depth_renderbuffer((s.W,s.H),samples=4))
s.resolve=s.ctx.simple_framebuffer((s.W,s.H),components=4)
def lens(yaw,elev,span,center):s.lens(yaw,elev,span,s.W/s.H,center)
def shot(name,beats):
    with subprocess.Popen([s.ff,'-loglevel','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s','720x1000','-r','60','-i','-',
                '-vf','vflip','-an','-vcodec','libx264','-pix_fmt','yuv420p','-threads','4','-preset','veryfast','-crf','15',
                '-movflags','+faststart',str(out/(name+'.mp4'))],stdin=subprocess.PIPE) as proc:
        for k in range(len(T)-1):
            rgb=s.render(T[k],b[k],P[k])
            proc.stdin.write(rgb)
            if k in beats:s.save(out/('%s_%03d.png'%(name,k)),rgb)
        proc.stdin.close()
        if proc.wait():raise RuntimeError('Encoding '+name)
    print(name,flush=True)
def pack(inputs,filters,filename,options):
    args=[s.ff,'-loglevel','error','-y']
    for file in inputs:args+=['-i',str(file)]
    args+=['-filter_complex',filters,'-an',*options,str(out/filename)]
    subprocess.run(args,check=True,cwd=Path(os.environ['WINDIR'])/'Fonts')
def title(txt):
    return "drawtext=fontfile='msyhbd.ttc':text='"+txt+"':fontcolor=0xF2EAD8:fontsize=26:x=32:y=26:shadowcolor=0x172238:shadowx=1:shadowy=1"
if __name__=='__main__':
    lens(-5.,5.,221.,[-5.,2.,96.])
    shot('Star',[0,24,48,62,75,94,104,113,119,135,148,167])
    lens(65.,5.,226.,[0.,16.,97.])
    shot('Star_side',[48,94,113,135])
    lens(-32.,4.,167.,[-8.,3.,122.])
    shot('Star_arc',[48,94,113,135])
    # The discarded review film is optional. Recreate only take 03 from the
    # retained authored tracks when a comparison is requested again.
    if not orig.is_file():
        lens(-5.,5.,221.,[-5.,2.,96.])
        s.shoot(3,'',range(144))
        orig=out/'Tide_v03.mp4'
    pack([orig,out/'Star.mp4'],"[0:v]tpad=stop_mode=clone:stop_duration=0.4,"+title('引星   /   原版     2.4 s')+"[a];[1:v]"+title('引星   /   精修     2.8 s')+"[b];[a][b]hstack=shortest=1",
           'Star_compare.mp4',['-c:v','libx264','-crf','15','-pix_fmt','yuv420p','-preset','veryfast','-threads','4','-movflags','+faststart'])
    pack([out/'Star.mp4'],"fps=25,scale=432:600:flags=lanczos,split[v][p];[p]palettegen=max_colors=254:stats_mode=full[pal];[v][pal]paletteuse=dither=bayer:bayer_scale=3",
           'Star.gif',['-loop','0','-final_delay','34'])
    print('Star_compare + GIF',flush=True)
