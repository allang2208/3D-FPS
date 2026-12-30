"""Attach the in-game beat map to the approved R6 studio exports, without a new render."""
from pathlib import Path
import sys,subprocess
import numpy as np
from scipy.io import wavfile
from master_bear import SR

def sync(ffmpeg,prev,source,out):
    out.mkdir(exist_ok=True,parents=True)
    files=[prev/'Claws/Grizzly_Claws.mp4',prev/'Pounce/Grizzly_Pounce.mp4']
    starts=[18,250+18,250+193+18]
    cues=[
        [(29,'Left'),(75,'Right'),(117,'Roar'),(161,'Slam')],
        [(19,'Growl'),(41,'Sweep'),(81,'Step')],
        [(20,'Charge'),(60,'Step'),(84,'Step'),(101,'Leap'),(140,'Land')]]
    buf=np.zeros(695*800)
    for start,row in zip(starts,cues):
        for frame,role in row:
            _,wave=wavfile.read(source/'Masters'/('S_Grizzly_'+role+'.wav'))
            samples=wave.astype(float)/2147483648.
            k=(start+frame)*800
            buf[k:k+len(samples)]+=samples[:len(buf)-k]*(.52 if role=='Step' else .92)
    wavfile.write(source/'attack_timeline.wav',SR,(np.tanh(buf)*31500.).astype('<i2'))
    cmd=[str(ffmpeg),'-nostdin','-hide_banner','-v','error','-y','-i',str(files[0]),'-i',str(files[1]),
         '-i',str(source/'attack_timeline.wav'),'-filter_complex',
         '[0:v]scale=1440:588,pad=1440:1080:0:246:color=0x122029,setsar=1[v0];'
         '[1:v]scale=1440:1080,setsar=1[v1];[v0][v1]concat=n=2:v=1:a=0[v]',
         '-map','[v]','-map','2:a:0','-c:v','libx264','-crf','15','-threads','5','-preset','veryfast','-r','60',
         '-pix_fmt','yuv420p','-c:a','aac','-b:a','192k','-movflags','+faststart',str(out/'Grizzly_Attacks_Audio.mp4')]
    subprocess.run(cmd,check=True)
    print('Saved',out/'Grizzly_Attacks_Audio.mp4')
if __name__=='__main__':
    sync(*map(Path,sys.argv[1:5]))
