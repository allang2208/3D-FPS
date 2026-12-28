"""Full take, detail and coverage passes. No retiming inside the action."""
import subprocess as sp,os
from pathlib import Path
import numpy as np
def films(stage,args):
    out=stage.out;ff=stage.s.ff
    def take(name,size,lens,seq,save_at,rate):
        w,h=size;stage.canvas(w,h)
        with sp.Popen([ff,'-loglevel','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s',f'{w}x{h}','-r',str(rate),'-i','-',
                    '-vf','vflip','-an','-vcodec','libx264','-pix_fmt','yuv420p','-threads','5','-preset','veryfast','-crf','14','-movflags','+faststart',str(out/(name+'.mp4'))],stdin=sp.PIPE)as proc:
            for k in seq:
                rgb=stage.render(k,*lens(k))
                proc.stdin.write(rgb)
                if k in save_at:stage.save(rgb,name+'_%03d'%k)
            proc.stdin.close()
            if proc.wait():raise RuntimeError(name)
        print(name,flush=True)
    def ffmpeg(names,ops,output):
        inputs=[]
        for name in names:inputs+=['-i',str(out/(name+'.mp4'))]
        sp.run([ff,'-loglevel','error','-y',*inputs,*ops,str(out/output)],check=True)
    if 'hero' in args:
        take('Tideline',(1008,1400),lambda k:(-6.,6.,226.,(-4.,4.,99.)),range(168),
             [0,38,48,67,79,94,99,105,109,113,118,122,128,137,145,155,167],60)
        ffmpeg(['Tideline'],['-filter_complex','fps=25,scale=504:700:flags=lanczos,split[v][p];[p]palettegen=max_colors=252[pal];[v][pal]paletteuse=dither=bayer:bayer_scale=3','-loop','0','-final_delay','79'],'Tideline.gif')
    if 'detail' in args:
        def close(k):
            t=stage.fx.ease
            return (-19+32*t((k-22)/114.),3.4,110.-31.*t((k-84)/40.),(-7+12*t((k-75)/58.),6.,137.+18.*t((k-45)/37.)-10*t((k-100)/37.)))
        take('Eye',(1080,1080),close,range(168),[37,48,79,94,106,113,118,121,127,143,167],30)
    if 'sides' in args:
        for angle,name in [(62.,'Side'),(161.,'Back')]:
            take(name,(648,900),lambda k:(angle,6.,235.,(0,8,98)),range(168),[81,97,113,143,167],60)
        ffmpeg(['Tideline','Side','Back'],['-filter_complex','[0:v]scale=648:900[first];[first][1:v][2:v]hstack=inputs=3','-an','-c:v','libx264','-crf','15','-threads','5','-preset','veryfast','-pix_fmt','yuv420p','-movflags','+faststart'],'Three_views.mp4')
