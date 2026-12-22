"""Encode GIF and MP4 from the same Cycles sequence, 30 fps full action, half-speed grip GIF."""
import os,subprocess,sys,shutil
from pathlib import Path
w=Path(os.environ['DN_WORK']);out=w/'Review'
exe=sys.argv[1]
import json
table=json.loads((w/'Author/Attacks.json').read_text(encoding='utf-8'))['motion_table']
tasks={'Volley':(0,table['Volley']['length'],848),'Grip':(30,142,692)}
for key in (sys.argv[2:] or tasks):
    begin,n,size=tasks[key];label=key
    timebase='setpts=2*PTS,' if key=='Grip' else ''
    src=w/'Frames'/('R10'+label);stem=out/('DrownedNun_R10_'+key)
    graph=('[0:v]split=2[m][g];[m]pad=ceil(iw/2)*2:ceil(ih/2)*2,format=yuv420p[movie];'
           f'[g]{timebase}scale={size}:-2:flags=lanczos,split=2[c][d];[c]palettegen=max_colors=256:reserve_transparent=0:stats_mode=full[p];'
           '[d][p]paletteuse=dither=bayer:bayer_scale=3:diff_mode=rectangle[gif]')
    cmd=[exe,'-nostdin','-hide_banner','-loglevel','error','-y','-threads','4','-framerate','30','-f','image2pipe',
        '-vcodec','png','-i','pipe:0','-filter_complex_threads','4','-filter_complex',graph,
        '-map','[movie]','-an','-c:v','libx264','-crf','15','-threads','4','-movflags','+faststart',str(stem.with_suffix('.mp4')),
        '-map','[gif]','-loop','0','-final_delay','34',str(stem.with_suffix('.gif'))]
    proc=subprocess.Popen(cmd,stdin=subprocess.PIPE)
    for i in range(begin,n,2):
        proc.stdin.write((src/('%04d.png'%i)).read_bytes())
    proc.stdin.close()
    if proc.wait():raise RuntimeError('Encode '+label)
    print('Encoded',key,(n-begin)//2,'frames',stem.with_suffix('.gif').stat().st_size,flush=True)
