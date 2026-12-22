"""Encode GIF and MP4 from the same Cycles sequence, preserving exact 50ms frame timing."""
import os,subprocess,sys,shutil
from pathlib import Path
w=Path(os.environ['DN_WORK']);out=w/'Review'
exe=sys.argv[1]
tasks={'Idle':('IdleFront',240,520),'Move':('MoveWalk',120,592),'Hands':('MoveHands',120,700)}
for key in (sys.argv[2:] or tasks):
    label,n,size=tasks[key]
    src=w/'Frames'/('R6'+label);stem=out/('DrownedNun_R6_'+key)
    graph=('[0:v]split=2[m][g];[m]pad=ceil(iw/2)*2:ceil(ih/2)*2,format=yuv420p[movie];'
           f'[g]scale={size}:-2:flags=lanczos,split=2[c][d];[c]palettegen=max_colors=256:reserve_transparent=0:stats_mode=full[p];'
           '[d][p]paletteuse=dither=bayer:bayer_scale=3:diff_mode=rectangle[gif]')
    cmd=[exe,'-nostdin','-hide_banner','-loglevel','error','-y','-threads','4','-framerate','20','-f','image2pipe',
        '-vcodec','png','-i','pipe:0','-filter_complex_threads','4','-filter_complex',graph,
        '-map','[movie]','-an','-c:v','libx264','-crf','15','-threads','4','-movflags','+faststart',str(stem.with_suffix('.mp4')),
        '-map','[gif]','-loop','0','-final_delay','5',str(stem.with_suffix('.gif'))]
    proc=subprocess.Popen(cmd,stdin=subprocess.PIPE)
    for i in range(0,n,3):
        proc.stdin.write((src/('%04d.png'%i)).read_bytes())
    proc.stdin.close()
    if proc.wait():raise RuntimeError('Encode '+label)
    print('Encoded',key,n//3,'frames',stem.with_suffix('.gif').stat().st_size,flush=True)
for label,index,key in [('IdleHands',78,'Contact'),('IdleVessel',0,'Chalice')]:
    path=w/'Frames'/('R6'+label)/('%04d.png'%index)
    if path.is_file():shutil.copyfile(path,out/('R6_'+key+'.png'))
