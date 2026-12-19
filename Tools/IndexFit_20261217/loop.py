from pathlib import Path
import imageio_ffmpeg as ff,subprocess
job=Path(__file__).resolve().parents[2]/'Work'/Path(__file__).parent.name
for directory,stem,start,secs in [('Review','N9_Index',.92,3.65),('ReviewDE','DE50X_Index',.36,1.8)]:
    src=job/directory/(stem+'_Half.mp4')
    filt='fps=16,scale=960:-2:flags=lanczos,split[a][b];[a]palettegen=stats_mode=diff[p];[b][p]paletteuse=dither=bayer:bayer_scale=3:diff_mode=rectangle'
    subprocess.run([ff.get_ffmpeg_exe(),'-v','error','-y','-ss',str(start),'-t',str(secs),'-i',str(src),'-filter_complex',filt,'-loop','0',str(src.with_suffix('.gif'))],check=True)
    print(stem,src.with_suffix('.gif').stat().st_size)
