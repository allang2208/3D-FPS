"""Make a short loop of one right and one left strike from the native slow edit."""
from rig import *
import imageio_ffmpeg as ff,subprocess
src=review/'V5_R3_Quarter.mp4'
f='fps=20,scale=1152:414:flags=lanczos,split[a][b];[a]palettegen=stats_mode=diff[p];[b][p]paletteuse=dither=bayer:bayer_scale=3:diff_mode=rectangle'
# Keep the printed speed truthful by using the complete first chapter of the 0.25x cut.
subprocess.run([ff.get_ffmpeg_exe(),'-loglevel','error','-y','-t','9.8','-i',str(src),'-filter_complex',f,'-loop','0',str(review/'V5_R3_Short.gif')],check=True)
