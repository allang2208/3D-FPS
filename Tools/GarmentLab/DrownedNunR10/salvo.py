"""R10 | three independent projectiles, driven by the shared R9 vessel solve."""
from attack import bind_body,secondary,position,names,sides,idle,bonespace,blend,sk,ease,xyz,curve,A
from pathlib import Path
import os,json,math,numpy as np
from scipy.spatial.transform import Rotation
import attack as solver
R9=Path(os.environ['DN_R9'])
shots=[54,81,117]
count=186
author=dict(title='圣泉连矢',length=count,loop=False,stages=[
    (0,'护杯'),(15,'沉身'),(36,'举杯'),(48,'蓄压'),(54,'第一发'),(63,'卸力'),
    (81,'第二发'),(102,'回吸'),(117,'第三发'),(127,'后坐'),(156,'收杯')],
    releases=shots,contacts=[[f,f] for f in shots],direction='aim sampled at each release',surface='projectile',
    contact_mode='marks are releases only, resolve contacts on projectile travel',
    template='SM_SpringLance_R10',length_m=[1.72,1.72,1.96],speed_mps=[12.,12.,13.2],origin='chalice',offset_mm=[0.,-67.,328.])
# The wrists fire first. The reaction reaches the shoulders and head several frames later.
def pose(label,t):
    low,up,braced=curve(t,(0,0,0,0),(8,.44,0,.1),(15,1,.035,.37),(25,.31,.62,.76),
        (35,-.13,.986,1),(43,-.11,1,1),(49,.09,.93,1),(69,.17,.9,1),
        (90,.23,.88,1),(105,.055,1.02,1),(113,.16,.96,1),(125,.52,.81,.96),
        (137,.38,.59,.81),(149,.5,.25,.46),(167,.072,-.037,.13),(180,0,0,0))
    yaw=curve(t,(0,0),(14,-10),(34,-6),(48,-4),(59,-2),(73,5),(86,5),(106,-4),(121,-3),
        (134,-7),(152,-4),(170,1.7),(182,0))[0]
    fire,body,jolt,nod=np.zeros(4)
    for i,frame in enumerate(shots):
        u=t-frame
        wt=[1.,.93,1.18][i]
        q=curve(u,(-13,0,0,0,0),(-7,-.19,-.07,0,0),(-3,.16,.1,0,.01),
            (0,1,.55,.06,.03),(2,.94,.72,.24,.11),(5,.245,.16,.98,.54),
            (7,.08,-.19,1,.98),(10,-.112,-.21,.46,.81),(14,-.08,-.045,.07,.23),
            (18,0,0,0,0))
        fire+=wt*q[0];body+=wt*q[1];jolt+=wt*q[2];nod+=wt*q[3]
    # Do not advance the root in the clip. Stepping into a split stance counterbalances the bowl.
    hip=np.array([-26*low+15*braced+12*body,-42.*braced+29*low-34*body+21*jolt,-94*low-27*braced-29*jolt])
    pelvis=xyz(-3.5*low+3.3*body-3.*jolt,1.72*low-1.33*body,5.2*braced+yaw*.57)
    back=np.array([8*low-9.7*up+11*body-7.6*jolt,-3.3*low+2.8*up-2.4*jolt,yaw*1.1-3.*jolt+3*body])
    skull=np.array([5.5*low-20*braced-10*up-6.4*nod+4.2*body,7*up+3*nod,-.33*yaw+1.4*body])
    parts=curve(t,(0,0,0,0,0,0,0),(12,-12,-19,-51,5,-5,-8),(18,-27,4,42,1,-5,-12),
        (26,-21,50,317,-5,-4,-9),(38,-13,-6,600,6,-3,-6),(44,-11,-18,594,12,1,-5),
        (53,0,-16,525,26,2,-1),(64,-1,-26,526,22,3,1),(72,5,-10,534,25,3,3),
        (82,10,-5,516,28,1,3),(93,5,-21,516,20,1,-1),(103,2,-38,607,6,-3,-2),
        (112,3,-17,559,20,-1,0),(118,4,-3,509,23,1,1),(129,5,-23,475,16,-2,0),
        (141,4,35,316,8,-3,-4),(155,3,5,51,-3,-1,-3),(165,-2,-10,-21,3,1,1),(183,0,0,0,0,0,0))
    parts+=np.array([0.,83.*fire-60.*jolt,-61.*fire+40.*jolt,29.*fire-6.*jolt,1.7*fire,1.5*body])
    return hip,pelvis,back,skull,parts,up,.49*braced+.52*fire

def feet(label,t,s):
    if s>0:
        shift=curve(t,(0,0,0,0,0,0),(9,0,0,0,0,0),(16,18,-81,63,4,-4),
           (24,38,-177,0,-5,-10),(27,38,-177,0,0,-10),(142,38,-177,0,0,-10),
           (152,29,-88,44,10,-7),(164,0,0,0,0,0))
    else:
        shift=curve(t,(0,0,0,0,0,0),(22,-4,2,0,0,-6),(38,-8,15,0,0,-10),
                 (138,-8,15,0,0,-10),(171,0,0,0,0,0))
    x,y,z,r,a=shift
    return np.array([s*110.+x,40.-45*s+y,96.+z+max(0.,2.91*r)]),xyz(r,0,s*7.2+a)
def water(label,cup):
    # Constrain a tilted reservoir to the octagonal lip. Additional shot loss and refill
    # lag are independent from horizontal acceleration in the base slosh model.
    result=solver.reservoir(label,cup)
    for i,(D,S,W) in enumerate(result['water']):
        remainder=0.
        for f in shots:
            remainder+=float(curve(i-f,(-14,0),(-6,12),(-1,24),(4,111),(9,93),(16,38),(22,0))[0])
        depth=max(D,min(113.,remainder))
        radius=np.interp(depth,[0,12,37,62,86,107,124],[1.,.976,.941,.901,.838,.767,.686])
        result['water'][i]=[depth,radius,W]
    return result
def build():
    # Use the exact R9 arm, support and cloth solvers with this clip's channels.
    solver.pose=pose;solver.feet=feet
    keys=[];vessels=[];angles={}
    for t in range(count+1):
        record,cup=bind_body('Volley',t,angles)
        keys.append(record);vessels.append(cup)
    secondary('Volley',keys,np.zeros((count+1,3)))
    local=[];pelvis=[];basis={n:bonespace(n) for n in names}
    for k,(q,offset,_,__) in enumerate(keys):
        r=[]
        for name in names:
            p=q.get(sk[name]['parent'],np.eye(3))
            if name not in q:q[name]=p
            b=basis[name]
            r.append(b.T@p.T@q[name]@b)
        fade=ease(0,5,k)*ease(count,count-8,k)
        if fade<1:r=[blend(u,v,fade) for u,v in zip(idle['body'][0],r)]
        local.append(r);pelvis.append(offset)
    cups=np.array(vessels)
    np.savez_compressed(A/'Volley.npz',body=local,offset=pelvis,names=names,cup=cups,**water('Volley',cups))
    # Local forward is -Y. Aim at chest height beyond the camera. Detached shots
    # retain their own direction even while the carrier recoils.
    marks=[]
    for i,f in enumerate(shots):
        start=cups[f,:,:3]@author['offset_mm']+cups[f,:,3]
        aim=np.array([0.,-8500.,1280.])-start;aim/=np.linalg.norm(aim)
        marks.append(dict(index=i+1,frame=f,blender_frame=f+1,sec=f/60.,origin_m=(start*.001).tolist(),
                    direction=aim.tolist(),speed_mps=author['speed_mps'][i],length_m=author['length_m'][i]))
    score=json.loads((R9/'Author/Attacks.json').read_text(encoding='utf8'))
    score['source']='Attacks_R9';score['motion_table']['Volley']=author
    (A/'Attacks.json').write_text(json.dumps(score,indent=2,ensure_ascii=False),encoding='utf8')
    (A/'ReleaseEvents.json').write_text(json.dumps(dict(space='Actor local, Z up, -Y forward. Authoring events, not hits.',
        carrier='chalice',local_origin_mm=author['offset_mm'],events=marks),indent=2))
    print('Volley 60 Hz',count,'frames',[(e['frame'],np.round(e['origin_m'],3).tolist()) for e in marks],flush=True)
if __name__=='__main__':build()
