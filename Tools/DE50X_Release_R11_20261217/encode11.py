from common11 import *
import subprocess,imageio_ffmpeg
ff=imageio_ffmpeg.get_ffmpeg_exe()
dest=root11/'Review';show=root11/'Show'
def run(*args):
    subprocess.run([ff,'-loglevel','error','-hide_banner','-nostdin','-y',*map(str,args)],check=True,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
def mux(src,dst,track):
    run('-i',dest/(src+'.mp4'),'-i',root11/'Audio'/(track+'.wav'),'-map','0:v','-map','1:a','-c:v','copy','-c:a','aac','-b:a','256k','-ar','48000','-movflags','+faststart',show/(dst+'.mp4'))
def gif(src,title,width,fps,factor=1,stats='diff'):
    filt=f'[0:v]setpts={factor}*(PTS-STARTPTS),fps={fps},scale={width}:-2:flags=lanczos,split[a][b];[a]palettegen=stats_mode={stats}:reserve_transparent=0:max_colors=256[p];[b][p]paletteuse=dither=bayer:bayer_scale=3:diff_mode=rectangle[v]'
    file=show/(title+'.gif')
    run('-i',dest/(src+'.mp4'),'-filter_complex_threads','4','-filter_complex',filt,'-map','[v]','-an','-loop','0',file)
    print(file.name,file.stat().st_size,flush=True)
if __name__=='__main__':
    mux('Release_B','Release_B','Compare_1')
    for stem,ratio in [('Release_1x',1),('Release_Slow',3)]:
        mux(stem,stem,'Compare_'+str(ratio))
        mux(stem,stem+'_LR','Channels_'+str(ratio))
        gif(stem,stem,1280,30)
        gif(stem,stem+'_Preview',896,24)
