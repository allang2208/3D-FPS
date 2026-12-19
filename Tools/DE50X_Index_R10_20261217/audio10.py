from base10 import *
import imageio_ffmpeg,subprocess
ff=imageio_ffmpeg.get_ffmpeg_exe()
def ffmpeg(*args):
    subprocess.run([ff,'-hide_banner','-loglevel','error','-nostdin','-y',*map(str,args)],check=True,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
def soundtrack():
    for key in ['inspect_Clean','inspect_Wide_1x','inspect_Wide_Slow']:
        sound=w9/'Audio'/(key+'.wav')
        ffmpeg('-i',out/'Review'/(key+'.mp4'),'-i',sound,'-map','0:v','-map','1:a','-c:v','copy','-c:a','aac','-ar',48000,'-b:a','256k','-movflags','+faststart',out/'Show'/(key+'.mp4'))
def makegif(key,name,width,fps):
    src=out/'Show'/(key+'.mp4')
    flt='[0:v]fps='+str(fps)+',scale='+str(width)+':-2:flags=lanczos,tpad=stop_mode=clone:stop_duration=0.38,split[a][b];[a]palettegen=max_colors=256:reserve_transparent=0:stats_mode=full[p];[b][p]paletteuse=dither=bayer:bayer_scale=3:diff_mode=rectangle[v]'
    ffmpeg('-i',src,'-filter_complex_threads',3,'-filter_complex',flt,'-map','[v]','-an','-loop','0',out/'Show'/(name+'.gif'))
if __name__=='__main__':
    soundtrack()
    makegif('inspect_Clean','Inspect_R10',800,25)
