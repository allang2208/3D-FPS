from rig import *
import imageio_ffmpeg as ff,subprocess
parts=[(4.6,1.82),(7.23,2.05),(13.00,1.5),(37.44,1.31)]
f=ff.get_ffmpeg_exe()
src=review/'Dual_R1_FirstPerson.mp4'
inputs=[];cmd=[]
for i,(t,d) in enumerate(parts):
    inputs.extend(['-ss',str(t),'-t',str(d),'-i',str(src)])
    cmd.append(f'[{i}:v]setpts=PTS-STARTPTS,fps=20,scale=800:498:flags=lanczos[v{i}]')
cmd.append(''.join(f'[v{i}]'for i in range(len(parts)))+'concat=n=4:v=1:a=0,split[a][b];[a]palettegen=stats_mode=diff[p];[b][p]paletteuse=dither=bayer:bayer_scale=3:diff_mode=rectangle')
subprocess.run([f,'-loglevel','error','-y']+inputs+['-filter_complex',';'.join(cmd),'-loop','0',str(review/'Dual_R1_Glimpse.gif')],check=True)
