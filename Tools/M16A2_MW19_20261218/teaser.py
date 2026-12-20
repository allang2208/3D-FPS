"""Compact inline clip, made from the rendered highlights at their original speed."""
from pathlib import Path
import imageio_ffmpeg as ff,subprocess
T=Path(__file__).resolve().parent
W=T.parents[1]/'Work'/T.name/'Review'
cmd=['-i',str(W/'Highlights.mp4'),'-filter_complex',
     r"select='between(t,3.02,4.4)+between(t,16.62,18.99)+between(t,27.15,29.34)',setpts=N/(60*TB),fps=20,scale=704:-2:flags=lanczos,split[x][y];[x]palettegen=max_colors=192:stats_mode=diff[p];[y][p]paletteuse=dither=bayer:bayer_scale=4",
     '-loop','0',str(W/'M16A2.gif')]
subprocess.run([ff.get_ffmpeg_exe(),'-hide_banner','-loglevel','error','-y']+cmd,check=True)
