"""Build one sound track per duel, not two copies of the same foley. Match the original time grid."""
from sound8 import *
import subprocess as sp,imageio_ffmpeg,shutil
ff=imageio_ffmpeg.get_ffmpeg_exe()
dest=work/'Review';tmp=work/'Audio'
prev=work.parent/'DE50X_Set_R7_20261217'/'Review'
out=work/'Show';out.mkdir(exist_ok=True)
def command(*cmd):
    sp.run([ff,'-loglevel','error','-hide_banner','-nostdin','-y',*map(str,cmd)],check=True,creationflags=getattr(sp,'CREATE_NO_WINDOW',0))
codec=['-c:v','libx264','-preset','veryfast','-threads','6','-crf','15','-pix_fmt','yuv420p']
aac=['-c:a','aac','-ar','48000','-b:a','256k','-movflags','+faststart']
def movie(key,style):
    factor=3 if style=='Slow' else 1
    delay=.4 if key=='fire' else 0.
    stem=key+('_Clean' if style=='Clean' else '_Wide_'+style)
    src=(prev if key in ('idle','equip','reload') else dest)/(stem+'.mp4')
    if key=='diff':
        stem='ReloadDiff_'+style;src=dest/(stem+'.mp4')
        l=mix(cues('reload'),factor).mean(1);r=mix(cues('empty'),factor).mean(1)
        track=np.zeros((max(len(l),len(r)),2),'f')
        track[:len(l),0]=l;track[:len(r),1]=r
    else:
        track=mix(cues(key),factor,delay)
    wav=tmp/(stem+'.wav');write(wav,track)
    path=out/(stem+'.mp4')
    if key=='fire':
        # The pose is held for the lead-in and decay. No duplicate shot, retime or extra recoil.
        video=['-vf','tpad=start_mode=clone:start_duration=0.4:stop_mode=clone:stop_duration=4',*codec,'-t','4.0']
    elif key in ('equip','reload') and factor==1:
        video=['-vf','tpad=stop_mode=clone:stop_duration=0.25',*codec,'-t',str(np.ceil(len(track)/sr*60)/60)]
    else:video=['-c:v','copy']
    command('-i',src,'-i',wav,'-map','0:v','-map','1:a',*video,*aac,path)
    print('mux',path.name,len(track)/sr,flush=True)
def combine():
    sources=['equip','idle','inspect','reload','fire']
    inputs=[];vf=[];frames=[]
    for i,key in enumerate(sources):
        file=out/(key+'_Clean.mp4')
        inputs+=['-i',str(file)]
        vf.append('[%d:v]fps=60,setsar=1,setpts=PTS-STARTPTS[v%d]'%(i,i))
        vf.append('[%d:a]aresample=48000,asetpts=PTS-STARTPTS[a%d]'%(i,i))
        frames.append('[v%d][a%d]'%(i,i))
    vf.append(''.join(frames)+'concat=n=5:v=1:a=1[v][a]')
    command(*inputs,'-filter_complex_threads',3,'-filter_complex',';'.join(vf),'-map','[v]','-map','[a]',*codec,*aac,out/'Set_R8.mp4')
    print('merged',flush=True)
if __name__=='__main__':
    for key in sys.argv[1:]:
        if key=='combine':combine();continue
        for style in (['1x','Slow'] if key=='diff' else ['Clean'] if key=='idle' else ['1x','Slow','Clean']):
            movie(key,style)
