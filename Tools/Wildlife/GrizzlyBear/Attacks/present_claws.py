"""R6 studio deliverables. Both angles use the same moving skeleton and floor."""
from pathlib import Path
import sys,subprocess,json
import numpy as np
from PIL import Image, ImageFont, ImageDraw
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'VideoCapture'))
from take_io import load_bear,vec
import studio

# Match the orthographic shadow camera. A fixed 50 cm floor grid shows travel.
GRID="""
 vec3 e=normalize(vec3(-camera.z,.145,camera.w));
 vec3 r=normalize(cross(vec3(0.,1.,0.),e));
 vec3 u=cross(e,r);
 vec2 s=(st-.5)*vec2(camera.x,camera.x*.75);
 vec3 wp=vec3(0.,camera.y,midZ)+s.x*r+s.y*u;
 wp-=e*wp.y/e.y;
 vec2 gx=wp.xz*2.;
 vec2 line=1.-smoothstep(vec2(0.),1.33*fwidth(gx),abs(fract(gx+.5)-.5));
 float falloff=1.-smoothstep(1.1,2.9,length(wp.xz-vec2(0.,midZ)));
 rgb=mix(rgb,vec3(.235,.32,.38),.14*max(line.x,line.y)*falloff);
"""
studio.FLOOR=studio.FLOOR.replace('uniform sampler2D shade;', 'uniform sampler2D shade;\nuniform vec4 camera;\nuniform float midZ;')
studio.FLOOR=studio.FLOOR.replace(' rgb*=1.',GRID+'\n rgb*=1.')

def camera(v,width,cy,cz,sine,cosine):
    eye=vec(np.array([-sine,.145,cosine]))
    right=vec(np.cross([0,1,0],eye))
    v.p['view'].write(np.stack([right,np.cross(eye,right),eye]).T.astype('f').tobytes())
    v.p['eye'].value=tuple(eye)
    v.p['scale'].value=(2./width,2./(.75*width))
    v.p['center'].value=(0.,cy,cz)
    v.board.program['camera'].value=(width,cy,sine,cosine)
    v.board.program['midZ'].value=cz

def bar(name,frame,end,hit,profile):
    h=Image.new('RGB',(960,64),'#122029')
    d=ImageDraw.Draw(h)
    d.text((23,29),name,anchor='lm',fill='#F3F2ED',font=title)
    if profile:
        d.text((937,29),'侧前方',font=font,fill='#AFBFC7',anchor='rm')
    else:
        active=next((r for r in hit if r['frames'][0]<=frame<=r['frames'][2]),None)
        if active:
            txt={'Left':'左爪','Right':'右爪','Both':'双爪'}[active['paw']]
            d.text((937,29),txt,font=title,fill='#FFCE86',anchor='rm')
        else:
            d.text((937,29),'正面',font=font,fill='#AFBFC7',anchor='rm')
    def x(f):return round(np.clip(f/end,0,1)*959)
    d.rectangle((0,60,959,63),'#334755')
    d.rectangle((0,60,x(frame),63),'#87D9C5')
    for r in hit:
        a,_,b=r['frames']
        d.rectangle((x(a),60,x(b),63),'#F8B665')
    d.rectangle((x(frame)-2,55,x(frame)+2,63),'#F5F6FF')
    return np.array(h)[:,:,::-1]

def present(src,folder,out,ffmpeg,lib):
    sys.path.insert(0,str(lib))
    b=load_bear(src)
    data=np.load(folder/'Rig/BearMotion.npz')
    clips=json.loads((folder/'authoring.json').read_text(encoding='utf8'))['actions']
    player=studio.Studio(b,folder/'Exports/GrizzlyBear_R6Claws.glb',(960,720))
    opts=[str(ffmpeg),'-hide_banner','-nostdin','-loglevel','error','-y']
    mp4=out/'Grizzly_Claws.mp4'
    proc=subprocess.Popen(opts+['-f','rawvideo','-pixel_format','bgr24','-video_size','1920x784',
        '-framerate','60','-i','-','-an','-c:v','libx264','-crf','15','-preset','veryfast',
        '-threads','5','-pix_fmt','yuv420p','-movflags','+faststart',str(mp4)],stdin=subprocess.PIPE)
    sections=[]
    pos=0
    try:
        for role,info in clips.items():
            combo=role=='AttackTripleClaw'
            name='灰熊    /    三连击' if combo else '灰熊    /    单爪突进横扫'
            label='TripleClaw' if combo else 'SingleSweep'
            n=len(data[role])-1
            local=np.concatenate((data['idle'][102:120],data[role][:-1],data['idle'][:30]))
            distance=np.pad(data[role+'_m'][:-1],(18,30),mode='edge')
            world=b.global_pose(local)
            world[:,:,2,3]+=distance[:,None]
            cy=1.25 if combo else .885
            cz=.045 if combo else .29
            for k,w in enumerate(world):
                camera(player,4.24 if combo else 3.74,cy,cz,.122,.993)
                front=player.draw(w)
                camera(player,4.26 if combo else 4.1,cy,cz,.899,.438)
                other=player.draw(w)
                other[:,:3]=(50,35,21)
                head=np.hstack([bar(name,k-18,n,info['contacts'],flag) for flag in (False,True)])
                proc.stdin.write(head.tobytes())
                proc.stdin.write(np.hstack((front,other)).tobytes())
            sections.append((label,pos,pos+len(world)))
            pos+=len(world)
            print('Rendered',role,len(world),flush=True)
    finally:
        proc.stdin.close()
    if proc.wait():raise RuntimeError('Encoding failed')
    for label,a,bound in sections:
        graph=(f'trim=start_frame={a}:end_frame={bound},setpts=PTS-STARTPTS,crop=960:784:0:0,'
               'fps=30,scale=660:540:flags=lanczos,split[x][y];[x]palettegen=reserve_transparent=0[p];'
               '[y][p]paletteuse=dither=bayer:bayer_scale=4:diff_mode=rectangle')
        subprocess.run(opts+['-i',str(mp4),'-filter_complex',graph,'-loop','0',str(out/(label+'.gif'))],check=True)
        print('Saved',label,flush=True)

if __name__=='__main__':
    title=ImageFont.truetype('C:/Windows/Fonts/msyhbd.ttc',26)
    font=ImageFont.truetype('C:/Windows/Fonts/msyh.ttc',23)
    present(*map(Path,sys.argv[1:6]))
