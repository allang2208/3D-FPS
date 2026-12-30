"""Synchronized silent source / retarget / fitted grizzly review.
All panels are sampled at the same 30 fps. The raw data only gets one constant
heading change for the comparison. Game clips return to the reference outside cuts.
"""
from pathlib import Path
import subprocess,sys,json
import numpy as np
from take_io import TAKES, load_bear, read, correct_heading
from studio import Studio

source,r3,batch,r4,review,ffmpeg=map(Path,sys.argv[1:7])
sys.path.insert(0,str(batch/'preview_lib'))
b=load_bear(source)
studio=Studio(b,r3/'Exports/GrizzlyBear_R3.glb',(640,400),3.65,(0,.716,0))
data=np.load(r4/'Rig/BearMotion.npz')
meta=json.loads((r4/'Rig/clips.json').read_text())
out=batch/'movie'
out.mkdir(exist_ok=True)
labels={'Fall':'击倒、倒地与起身','Stun':'眩晕与恢复','Hit':'三次受击','Death':'倒地死亡'}
options=[str(ffmpeg),'-nostdin','-y','-loglevel','error','-hide_banner']
encode=['-an','-c:v','libx264','-threads','5','-preset','veryfast','-crf','15','-pix_fmt','yuv420p','-movflags','+faststart']


def render(seq,path):
    cmd=options+['-f','rawvideo','-pixel_format','bgr24','-video_size','640x400','-framerate','30','-i','-']+encode+[str(path)]
    proc=subprocess.Popen(cmd,stdin=subprocess.PIPE)
    try:
        for w in b.global_pose(seq):
            proc.stdin.write(studio.draw(w).tobytes())
    finally:
        proc.stdin.close()
    if proc.wait():raise RuntimeError('Movie encoding failed')


def caption(s,x,y,size,c):
    return f"drawtext=fontfile='C\\:/Windows/Fonts/msyhbd.ttc':text='{s}':x={x}:y={y}:fontsize={size}:fontcolor={c}"


def strip(stem):
    unedited,_=correct_heading(b,read(r4/'Raw',stem,b))
    fit=np.tile(data['idle'][0],(240,1,1,1))
    for role,info in meta.items():
        if info['take']!=stem:continue
        start=int(round(info['source_s'][0]*30))
        block=data[role][::2]
        fit[start:start+len(block)]=block
        if role=='Death':fit[start+len(block):]=block[-1]
    p=out/(stem+'_raw.mp4')
    q=review/(stem+'.mp4')
    render(unedited,p)
    render(fit,q)
    number=TAKES.index(stem)+1
    title=f'0{number}   {labels[stem]}'
    fg='0xEEF1F2'
    overlay=[
        caption(title,18,14,28,fg),
        caption('源视频',18,473,22,fg),
        caption('MoCapAnything V2   原始旋转',658,473,22,'0xF8C88E'),
        caption('灰熊 R4   姿态与接地修正',1298,473,22,'0x8DDDC8'),
        'drawbox=x=0:y=53:w=640:h=3:color=0xBAC5D6:t=fill',
        'drawbox=x=640:y=53:w=640:h=3:color=0xDFAB69:t=fill',
        'drawbox=x=1280:y=53:w=640:h=3:color=0x61BFAC:t=fill',
        "drawbox=x=639:y=56:w=2:h=400:color=0x171F2A:t=fill",
        "drawbox=x=1279:y=56:w=2:h=400:color=0x171F2A:t=fill"]
    graph=('[0:v]fps=30,scale=-2:400:flags=lanczos,crop=640:400,setsar=1[a];'
           '[a][1:v][2:v]hstack=inputs=3:shortest=1,pad=1920:512:0:56:color=0x171F2A,'+','.join(overlay)+'[v]')
    src=next((r4/'Original').glob({'Fall':'*falls*','Hit':'*impacts*','Stun':'*swaying*','Death':'*collapsing*'}[stem]+'.mp4'))
    subprocess.run(options+['-i',str(src),'-i',str(p),'-i',str(q),'-filter_complex',graph,'-map','[v]']+encode+[str(out/(stem+'.mp4'))],check=True)
    gif=('fps=15,scale=448:280:flags=lanczos,split[a][b];'
         '[a]palettegen=reserve_transparent=0[p];[b][p]paletteuse=dither=bayer:bayer_scale=3:diff_mode=rectangle')
    subprocess.run(options+['-i',str(q),'-an','-filter_complex',gif,'-loop','0',str(review/(stem+'.gif'))],check=True)
    print('Rendered',stem,flush=True)


for name in TAKES:
    strip(name)
listing=out/'join.txt'
listing.write_text(''.join("file '"+n+".mp4'\n" for n in TAKES),encoding='ascii')
subprocess.run(options+['-f','concat','-safe','1','-i',str(listing),'-c','copy','-movflags','+faststart',str(review/'Grizzly_MCA_R4.mp4')],check=True)
subprocess.run(options+['-i',str(review/'Grizzly_MCA_R4.mp4'),'-ss','3.2','-frames:v','1',str(review/'Comparison.png')],check=True)
