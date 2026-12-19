"""Synchronous first-person comparison with no shot-to-shot scaling."""
from encode import dest,ff
from pathlib import Path
import os
before=Path(os.environ.get('DE50X_REVIEW_R1','F:/FPSGAMEData/ArtReviews/Weapons/DesertEagleArt20261216/ViewStudy_R1'))/'DE50X_V9_R1_60fps.mp4'
after=dest/'DE50X_V9_R2_60fps.mp4'
links=[]
for i,(label,color) in enumerate([('R1    原版','0x93A4B8'),('R2    调整后','0xFFC283')]):
    links.append(f"[{i}:v]setpts=PTS-STARTPTS,scale=960:540:flags=lanczos,pad=960:612:0:72:color=0x121820,drawbox=x=29:y=20:w=4:h=32:color={color}:t=fill,drawtext=fontfile='C\\:/Windows/Fonts/msyhbd.ttc':text='{label}':fontcolor=white:fontsize=26:x=49:y=22[col{i}]")
links.append('[col0][col1]hstack=inputs=2,drawbox=x=958:y=0:w=4:h=ih:color=0x121820:t=fill[ab]')
ff('-i',before,'-i',after,'-filter_complex_threads','4','-filter_complex',';'.join(links),'-map','[ab]','-an','-pix_fmt','yuv420p','-c:v','libx264','-threads','6','-preset','fast','-crf','15','-movflags','+faststart',dest/'R1_R2_Sync.mp4')
