"""Deliver the R6 motion as a synchronous tracking / fixed-camera animation."""
from pathlib import Path
import sys,subprocess
import numpy as np
from scipy.ndimage import gaussian_filter1d
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'VideoCapture'))
from take_io import load_bear,vec
import studio

# A ruled floor stands still in world coordinates for reading ground contacts.
# Reconstruct the floor point under the orthographic ray in each viewport.
FLOOR_GRID="""
 vec3 eye=normalize(vec3(-1.,camera.z,camera.w));
 vec3 right=normalize(cross(vec3(0.,1.,0.),eye));
 vec3 up=cross(eye,right);
 vec2 xy=(st-.5)*vec2(camera.x,camera.x*.5);
 vec3 p=vec3(0.,.862,camera.y)+xy.x*right+xy.y*up;
 p-=eye*p.y/eye.y;
 vec2 grid=p.xz*2.;
 vec2 delta=abs(fract(grid+.5)-.5);
 vec2 line=1.-smoothstep(vec2(0.),1.45*fwidth(grid),delta);
 float fall=1.-smoothstep(.65,2.9,abs(p.x));
 float tick=(1.-smoothstep(.012,.024,abs(p.z-round(p.z))))*
            (1.-smoothstep(.075,.095,abs(p.x+.92)));
 rgb=mix(rgb,vec3(.24,.32,.36),.105*max(line.x,line.y)*fall+.35*tick);
"""
studio.FLOOR=studio.FLOOR.replace('uniform sampler2D shade;', 'uniform sampler2D shade;\nuniform vec4 camera;')
studio.FLOOR=studio.FLOOR.replace(' rgb*=1.',FLOOR_GRID+'\n rgb*=1.')

def camera(v,width,center,slope,angle):
    eye=vec(np.array([-1.,slope,angle]))
    right=vec(np.cross([0,1,0],eye))
    up=np.cross(eye,right)
    v.p['view'].write(np.stack([right,up,eye]).T.astype('f').tobytes())
    v.p['eye'].value=tuple(eye)
    v.p['scale'].value=(2./width,4./width)
    v.p['center'].value=(0.,.862,center)
    v.board.program['camera'].value=(width,center,slope,angle)

def main(source,r6,out,ffmpeg,vendor):
    sys.path.insert(0,str(vendor))
    b=load_bear(source)
    rig=np.load(r6/'Rig/BearMotion.npz')
    # Brief idle before and after the action for the looping presentation.
    body=np.concatenate((rig['idle'][102:120],rig['AttackPounce'][:-1],rig['idle'][:28]))
    d=np.pad(rig['travel_m'][:-1],(18,28),mode='edge')
    world=b.global_pose(body)
    world[:,:,2,3]+=d[:,None]
    follow=.05+gaussian_filter1d(d,3.0)+np.gradient(d)*1.8
    player=studio.Studio(b,r6/'Exports/GrizzlyBear_R6.glb',(1600,800),4.36,(0,.862,0),.31)
    opts=[str(ffmpeg),'-nostdin','-hide_banner','-loglevel','error','-y']
    clip=out/'Grizzly_Pounce.mp4'
    cmd=opts+['-f','rawvideo','-pixel_format','bgr24','-video_size','1600x1200','-framerate','60',
        '-i','-','-an','-c:v','libx264','-crf','15','-preset','veryfast','-threads','5',
        '-pix_fmt','yuv420p','-movflags','+faststart',str(clip)]
    proc=subprocess.Popen(cmd,stdin=subprocess.PIPE)
    try:
        for k,w in enumerate(world):
            camera(player,4.36,float(follow[k]),.195,.31)
            top=player.draw(w)
            camera(player,9.52,float(d[-1]/2),.126,.07)
            wide=player.draw(w)[200:600]
            top[-3:]=(55,42,31)
            proc.stdin.write(top.tobytes())
            proc.stdin.write(wide.tobytes())
    finally:
        proc.stdin.close()
    if proc.wait():
        raise RuntimeError('Could not encode '+str(clip))
    print('Saved',clip,flush=True)
    gif=out/'Grizzly_Pounce.gif'
    g=('fps=20,scale=752:564:flags=lanczos,split[a][b];'
       '[a]palettegen=reserve_transparent=0[p];[b][p]paletteuse=dither=bayer:bayer_scale=3:diff_mode=rectangle')
    subprocess.run(opts+['-i',str(clip),'-filter_complex',g,'-loop','0',str(gif)],check=True)
    print('Saved',gif,flush=True)

if __name__=='__main__':
    main(*map(Path,sys.argv[1:6]))
