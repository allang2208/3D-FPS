"""Encode Blender output without changing source imagery."""
from pathlib import Path
import imageio_ffmpeg as video,subprocess,json,os
T=Path(__file__).resolve().parent;W=T.parents[1]/'Work'/T.name/'Photo05'
V=Path(os.getenv('FPS_ART_PRODUCTION','F:/FPSGAMEData/ArtProduction')).parent/'ArtReviews'/T.name/'Photo05'
seq=json.loads((W/'motion_frames.json').read_text('utf8'))
dest=V/'S12K_Motion05.mp4'
p=subprocess.Popen([video.get_ffmpeg_exe(),'-y','-v','error','-f','image2pipe','-framerate','30','-i','pipe:0','-an','-pix_fmt','yuv420p','-c:v','libx264','-threads','5','-preset','medium','-crf','14','-movflags','+faststart',str(dest)],stdin=subprocess.PIPE)
for row in seq:p.stdin.write((W/'MotionFrames'/row['file']).read_bytes())
p.stdin.close()
if p.wait():raise RuntimeError('Encoding failed')
print(dest,len(seq),dest.stat().st_size)
