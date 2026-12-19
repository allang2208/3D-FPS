from rig import *
import imageio_ffmpeg as ff,subprocess
p=review/'Dual_R2_Quarter.mp4'
f='fps=20,scale=800:498:flags=lanczos,split[a][b];[a]palettegen=stats_mode=diff[p];[b][p]paletteuse=dither=bayer:bayer_scale=3:diff_mode=rectangle'
subprocess.run([ff.get_ffmpeg_exe(),'-loglevel','error','-y','-i',str(p),'-t','7.46667','-filter_complex',f,'-loop','0',str(review/'Dual_R2_Turn.gif')],check=True)
