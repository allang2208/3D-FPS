"""Present the authored R5 state chains at their production speed on the saved bear skin.
Explicit GIF/film deliverable only. No UE interaction or gameplay simulation.
"""
from pathlib import Path
import sys, subprocess
import numpy as np
from take_io import load_bear
from studio import Studio


SECTIONS={
    'Rise':('击倒与起身',('Knockdown','KnockdownIdle','GetUp')),
    'Stun':('眩晕与恢复',('StunEnter','StunLoop','StunExit')),
    'Hit':('受击反应',('HitLight','HitMedium','HitHeavy')),
    'Death':('站立死亡',('Death',)),
    'Down':('倒地受击与死亡',('Knockdown','KnockdownIdle','HitDowned','DeathDowned')),
    'Fatal':('击倒中转入死亡',('FatalFall',)),
}
TEXT={'Idle':'待机','Knockdown':'失衡倒地','KnockdownIdle':'侧卧呼吸','GetUp':'撑地起身',
      'StunEnter':'进入眩晕','StunLoop':'失衡摇晃','StunExit':'恢复站立',
      'HitLight':'轻受击','HitMedium':'中受击','HitHeavy':'重受击',
      'Death':'倒下与定姿','HitDowned':'倒地受击','DeathDowned':'侧卧死亡','FatalFall':'倒地后停止呼吸'}


def chain(data,roles):
    poses=[data['idle'][90:120]]
    names=['Idle']*30
    for i,name in enumerate(roles):
        clip=data[name]
        poses.append(clip[:-1])
        names.extend([name]*(len(clip)-1))
        if name.startswith('Hit') and name!='HitDowned' and i<len(roles)-1:
            poses.append(data['idle'][0:16])
            names.extend(['Idle']*16)
    if roles[-1] not in ('Death','FatalFall','DeathDowned'):
        poses.append(data['idle'][:42])
        names.extend(['Idle']*42)
    else:
        poses.append(np.repeat(data[roles[-1]][-1:],18,axis=0))
        names.extend([roles[-1]]*18)
    return np.concatenate(poses)[::2],names[::2]


def titles(dest):
    from PIL import Image, ImageFont, ImageDraw
    bar=Image.new('RGB',(960,70),'#14202B')
    draw=ImageDraw.Draw(bar)
    def font(sz):
        return ImageFont.truetype('C:/Windows/Fonts/msyhbd.ttc',sz)
    def make(section,ordinal,key,n):
        bar.paste('#14202B',(0,0,960,70))
        draw.text((23,32),f'{ordinal:02}    {section}',font=font(23),fill='#F5F7FA',anchor='lm')
        draw.text((936,32),TEXT[key],font=font(22),fill='#96DFCB',anchor='rm')
        draw.rectangle((0,66,959,69),fill='#2F4C56')
        draw.rectangle((0,66,int(959*n),69),fill='#78CEB9')
        return np.array(bar)[:,:,::-1]
    return make


def main(source,r5,output,ffmpeg,vendor):
    sys.path.insert(0,str(vendor))
    b=load_bear(source)
    data=np.load(r5/'Rig/BearMotion.npz')
    output.mkdir(exist_ok=True,parents=True)
    player=Studio(b,r5/'Exports/GrizzlyBear_R5.glb',(960,600),3.61,(0,.69,.035))
    caption=titles(output)
    common=[str(ffmpeg),'-nostdin','-hide_banner','-loglevel','error','-y']
    codec=['-an','-c:v','libx264','-crf','15','-preset','veryfast','-threads','5',
           '-pix_fmt','yuv420p','-movflags','+faststart']
    proc=subprocess.Popen(common+['-f','rawvideo','-pixel_format','bgr24','-video_size','960x670',
                          '-framerate','30','-i','-']+codec+[str(output/'Grizzly_R5.mp4')],stdin=subprocess.PIPE)
    try:
        for i,(file,(section,roles)) in enumerate(SECTIONS.items(),1):
            body,labels=chain(data,roles)
            seq=b.global_pose(body)
            start=0
            counts=[]
            for j,label in enumerate(labels):
                if j>0 and label!=labels[j-1]:
                    counts.extend(np.linspace(0,1,j-start))
                    start=j
            counts.extend(np.linspace(0,1,len(labels)-start))
            for j,w in enumerate(seq):
                img=player.draw(w)
                bar=caption(section,i,labels[j],counts[j])
                proc.stdin.write(bar.tobytes())
                proc.stdin.write(img.tobytes())
            print(file,len(seq),flush=True)
    finally:
        proc.stdin.close()
    if proc.wait():raise RuntimeError('Encoding failed')
    start=0
    for file,(title,roles) in SECTIONS.items():
        count=len(chain(data,roles)[0])
        g=('fps=15,scale=512:320:flags=lanczos,split[a][b];'
           '[a]palettegen=reserve_transparent=0[p];[b][p]paletteuse=dither=bayer:bayer_scale=3:diff_mode=rectangle')
        subprocess.run(common+['-i',str(output/'Grizzly_R5.mp4'),'-filter_complex',
            f'trim=start_frame={start}:end_frame={start+count},setpts=PTS-STARTPTS,crop=960:600:0:70,'+g,
            '-loop','0',str(output/(file+'.gif'))],check=True)
        start+=count


if __name__=='__main__':
    main(*(Path(x) for x in sys.argv[1:6]))
