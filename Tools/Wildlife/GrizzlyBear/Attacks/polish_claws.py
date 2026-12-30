"""Refine only the right swipe and double finish on the captured Claws take.
Retain the original video-derived pose sequence as the editing source. All
pose edits use metres, Y up, +Z forward. Key and event numbers use 60 Hz.
"""
from pathlib import Path
import json,sys
import numpy as np
from scipy.spatial.transform import Rotation
from fit_claws import (load_bear, PAWS, ROOT, Support, resample, mix, vec, norm,
                       angles, rot, axis_rot, ypr, curve, fade, between,
                       gaussian, blend, solve)

TRIPLE='AttackTripleClaw'
SWEEP='AttackSingleSweep'
# Output key, original action key. The first two attacks are copied exactly.
CLOCK={
    TRIPLE:[(0,0),(114,114),(120,120),(131,133),(138,142),(143,150),
            (146,154),(149,158),(152,162),(155,167),(158,170.6),(161,174),
            (164,179),(167,182),(173,187),(182,196),(202,216)],
    SWEEP:[(0,0),(9,12),(20,27),(32,44),(41,55),(45,60),(47,62),
           (50,66),(52,70),(55,75),(58,80),(63,85),(71,92),(81,101),
           (91,111),(112,134),(131,151),(145,165)]}
CONTACTS={SWEEP:[('Right',47,51,56)],TRIPLE:[('Left',36,40,46),('Right',82,86,92),('Both',151,155,161)]}

def rotation_mix(a,b,f):
    delta=angles(b@a.swapaxes(1,2))
    return rot(delta*f[:,None])@a

def move_paw(b,w,i,r):
    j,d,e=PAWS[i][2:]
    for m in (j,d,e):
        w[:,m,:3,:3]=r
        w[:,m,:3,3]=w[:,j,:3,3]+r@(b.bind[m,:3,3]-b.bind[j,:3,3])

def wrist(b,w,i,amount,curl):
    # Reference the actual wrist-to-toe axis, not local +Z. The resting
    # plantigrade foot is already pitched relative to the arm in bind pose.
    a,k,j,_,end=PAWS[i]
    upper=vec(w[:,k,:3,3]-w[:,a,:3,3])
    fore=vec(w[:,j,:3,3]-w[:,k,:3,3])
    r=w[:,j,:3,:3].copy()
    toe=vec(r@(b.bind[end,:3,3]-b.bind[j,:3,3]))
    bend=np.arccos((fore*toe).sum(1).clip(-1.,1.))
    target=np.radians(curl)
    # Smoothly soften the limit so the paw doesn't suddenly hinge at a key.
    trim=amount*np.logaddexp(0.,(bend-target)*22.)/22.
    r=rot(vec(np.cross(toe,fore))*np.degrees(trim[:,None]))@r
    # Distribute axial roll across the forearm and shoulder. Rotating about
    # each link's own axis does not change the IK endpoint or its ground lock.
    rel=Rotation.from_matrix(r@w[:,k,:3,:3].swapaxes(1,2)).as_quat()
    tw=np.degrees(2*np.arctan2((rel[:,:3]*fore).sum(1),rel[:,3]))
    tw=gaussian((tw+180)%360-180,1.05)*amount
    w[:,k,:3,:3]=rot(fore*(.54*tw)[:,None])@w[:,k,:3,:3]
    w[:,a,:3,:3]=rot(upper*(.22*tw)[:,None])@w[:,a,:3,:3]
    move_paw(b,w,i,r)

def wide_pass(b,w,t):
    # Lead from the shoulder. The palm passes in front of the supporting
    # leg, arcs beyond the left shoulder, then turns downward on the return.
    a,k,j,_,_=PAWS[1]
    h=w[:,a,:3,3]
    raw=w[:,j,:3,3].copy()
    old=w[:,j,:3,:3].copy()
    phase=curve(t,(37,-87),(41,-84),(44,-77),(46,-63),(48,-42),(50,-13),
                  (52,17),(54,43),(57,63),(59,66),(62,59),(67,39),(70,21))
    phi=np.radians(phase)
    active=between(t,33,43,59,72)
    # Coil outward and draw an almost level arc. Keep a little elbow bend
    # near full extension and never scale the arm to gain extra reach.
    radius=curve(t,(36,.62),(43,.703),(50,.719),(56,.707),(59,.692),(65,.598))
    height=curve(t,(36,.698),(43,.857),(47,.877),(51,.772),(56,.641),(60,.565),(66,.463))
    arc=h.copy()
    arc[:,0]+=radius*np.sin(phi)
    arc[:,2]+=radius*np.cos(phi)
    arc[:,1]=height
    c=mix(raw,arc,active)
    # Fall through and retract with a continuous tangent, rather than
    # reversing the forearm during the last two planted keys.
    gather=curve(t,(58,[.759,.624,.742]),(62,[.69,.508,.894]),
         (66,[.436,.418,.971]),(69,[.148,.372,.887]),(72,[-.075,.29,.704]),
         (75,[-.207,.231,.493]),(78,[-.276,.161,.338]),(81,[-.285,.1372,.303]))
    c=mix(c,gather,between(t,58,64,77,81))
    h[:,2]+=.04*active
    h[:,0]+=.035*np.sin(phi)*active
    ray=c-h
    limit=.719-.013*np.logaddexp(0,(.719-norm(ray))/.013)
    c=mix(c,h+vec(ray)*limit,between(t,34,42,74,81))
    r=ypr(phase+6.,curve(t,(36,13),(43,-12),(50,-17),(57,-12),(65,-2),(72,4)),
          curve(t,(36,11),(46,15),(54,21),(61,20),(69,12),(75,3)))
    r=rotation_mix(old,r,between(t,33,43,59,72))
    # Keep the curled claw clear until the final settling plant.
    c[:,1]=gaussian(c[:,1],.62)+.047*between(t,73,76,77,79)
    length=np.hypot(c[:,0]-h[:,0],c[:,2]-h[:,2])
    elbow=between(t,35,44,58,75)*(.52+.31*fade(length,.45,.7))
    solve(b,w,1,c,r,elbow)
    # Soften the lift and damp the backward curl. The old paw turned
    # independently of the ulna and could still point down while it rose.
    grip=between(t,11,17,74,81)
    wrist(b,w,1,grip,curve(t,(15,39),(30,35),(44,20),(57,20),(67,26),(73,32),(80,33)))

def edit(b,skin,role,clip,travel):
    triple=role==TRIPLE
    t=np.arange(CLOCK[role][-1][0]+1)
    f=curve(t,*CLOCK[role])
    raw=resample(clip,np.arange(len(clip)),f)
    d=np.interp(f,np.arange(len(clip)),travel)
    # Re-interpolate world anchors with the same time map as the root.
    prior=resample(b.global_pose(clip),np.arange(len(clip)),f)
    if triple:
        first,last=118,201
        active=between(t,first,126,183,last)
        turn=np.zeros_like(f)
        nod=curve(t,(138,0),(146,-3),(151,-1),(156,3),(162,8),(168,5),(178,0))
        bias=curve(t,(139,0),(149,-2.4),(155,1),(162,2.35),(169,1.3),(178,0))
        load=curve(t,(137,0),(143,.012),(150,.01),(159,0),(165,-.036),(170,-.014),(177,0))
        thrust=curve(t,(138,0),(145,-.012),(150,.003),(157,.04),(162,.052),(173,0))
    else:
        first,last=8,120
        active=between(t,first,11,103,last)
        turn=curve(t,(28,0),(39,-7),(43,-7.6),(47,-2.5),(51,5),(56,11.5),
                   (60,10),(68,3),(74,0),(83,-2),(99,0))
        bias=curve(t,(27,0),(43,-2),(51,.8),(58,2.5),(69,.35),(81,0))
        nod=curve(t,(30,0),(42,-2),(51,-6),(58,-7),(70,0))
        load=curve(t,(27,0),(41,-.026),(48,.008),(57,-.017),(64,-.027),(73,0))
        thrust=curve(t,(26,0),(41,-.028),(48,.012),(55,.041),(67,.008),(76,0))
    raw[:,ROOT,1,3]+=load
    raw[:,ROOT,2,3]+=thrust
    # Pivot through the thoracic spine. Gaze follows the hit, with a smaller
    # rotation than the shoulders so the snout stays on the original target.
    for bone,dy,dp in [(36,.27,.32),(35,.38,.38),(34,.35,.30),
                       (32,-.3,0.),(31,-.2,0.),(30,-.17,0.)]:
        q=axis_rot(1,turn*dy)@axis_rot(0,bias*dp+(nod*.5 if bone in (31,30) else 0.))
        raw[:,bone,:3,:3]=q@raw[:,bone,:3,:3]
    if not triple:
        # Keep the muzzle behind and above the claw plane, looking at the
        # target while the shoulder continues through the end of the cut.
        counter=curve(t,(41,0),(48,.18),(53,.84),(57,1.),(63,.91),(71,.16),(77,0))
        for bone,heading,pitch in ((32,-19,-16),(31,-9,-5),(30,-4,8)):
            raw[:,bone,:3,:3]=ypr(counter*heading,counter*pitch,counter*0)@raw[:,bone,:3,:3]

    def place(body):
        w=b.global_pose(body)
        for i,(a,k,j,digit,toe) in enumerate(PAWS):
            c=prior[:,j,:3,3].copy()
            r=prior[:,j,:3,:3].copy()
            if not triple and i==1:
                # The original key is used outside the adjustment; full
                # world restoration keeps the same post-contact location.
                w[:,j]=prior[:,j]
                wide_pass(b,w,t)
            else:
                if triple and i<2:
                    side=1. if i==0 else -1.
                    both=between(t,128,139,152,161)
                    c[:,0]+=side*.047*both
                    c[:,2]+=curve(t,(134,0),(144,-.019),(150,.046),(155,.088),(159,0))
                    c[:,1]+=curve(t,(134,0),(144,.031),(150,.061),(154,.051),(159,0))
                    # Brake each wrist progressively towards its staggered
                    # stance. There is no one-frame backward pull at impact.
                    landing=curve(t,(153,1.),(154,1.038),(155,1.006),
                        (156,.989 if i==0 else .946),(157,.921 if i==0 else .824),
                        (158,.81 if i==0 else .662),(159,.673 if i==0 else .487),
                        (160,.564 if i==0 else .351),(161,c[161,2]))
                    c[:,2]=mix(c[:,2],landing,between(t,152,155,161,162))
                    r=rotation_mix(r,prior[161,j,:3,:3],between(t,155,159,161,162))
                    drive=between(t,122,135,152,160)
                    solve(b,w,i,c,r,drive*.79)
                    wrist(b,w,i,between(t,120,131,155,161),curve(t,(130,41),(144,36),(154,42),(158,39)))
                else:
                    solve(b,w,i,c,r,np.zeros_like(f))
            # A support anchor is never relaxed by the shoulder follow-through.
            if not triple and i==1:
                weight=between(t,11,17,77,81)
                interval=between(t,30,40,77,81)
                for m in (a,k):
                    w[:,m]=blend(prior[:,m],w[:,m],interval)
                for m in (j,digit,toe):
                    w[:,m]=blend(prior[:,m],w[:,m],weight)
            elif not triple and i==0:
                for m in (a,k):
                    w[:,m]=blend(prior[:,m],w[:,m],between(t,28,39,74,84))
                wrist(b,w,i,between(t,19,23,37,44),np.full(len(t),38.))
            elif i>=2:
                strength=between(t,134,145,169,181) if triple else between(t,25,36,75,91)
                for m in (a,k):
                    w[:,m]=blend(prior[:,m],w[:,m],strength)
        w[:,:20]=blend(prior[:,:20],w[:,:20],active)
        q=body.copy()
        for j in range(20):
            q[:,j]=np.linalg.inv(w[:,b.parent[j]])@w[:,j]
        if triple:q[t<=first]=clip[t[t<=first]]
        q[t>=last]=resample(clip,np.arange(len(clip)),f[t>=last])
        q[0],q[-1]=clip[0],clip[-1]
        return q

    q=place(raw)
    for _ in range(3):
        low=skin.floors(b.global_pose(q)).min(1)
        excess=np.maximum(0.,-.0007-low)*active
        if excess.max()<.0001:break
        raw[:,ROOT,1,3]+=gaussian(excess,1.3)*1.15
        q=place(raw)
    return q,d,f

def run(r1,source,out):
    b=load_bear(r1)
    skin=Support(b,source/'Exports/GrizzlyBear_R6Claws.glb')
    data=dict(np.load(source/'Rig/BearMotion.npz'))
    profile=json.loads((source/'authoring.json').read_text(encoding='utf8'))
    if profile.get('revision'):
        raise ValueError('Expected the first R6 Claws capture as the edit source')
    profile.update(revision='Impact',process=profile['process']+'; timed shoulder drive and wrist roll correction')
    for role in (SWEEP,TRIPLE):
        sequence,distance,f=edit(b,skin,role,data[role],data[role+'_m'])
        data[role]=sequence
        data[role+'_m']=distance
        info=profile['actions'][role]
        marked=info['source_mapping']
        info['original_capture_mapping']=marked
        info['retime_output_to_previous']=CLOCK[role]
        info['source_mapping']=[[int(i),round(float(v),5)] for i,v in enumerate(curve(f,*marked))]
        info['frames']=len(sequence)
        info['seconds']=(len(sequence)-1)/60.
        info['contacts']=[dict(paw=side,frames=[start,hit,end],
             seconds=[round(k/60.,6) for k in (start,hit,end)]) for side,start,hit,end in CONTACTS[role]]
        if role==SWEEP:
            info['support']='left brace f45; right lands f81; left settles f112'
        print(role,len(sequence),info['contacts'])
    np.savez_compressed(out/'Rig/BearMotion.npz',**data)
    (out/'Rig/sweep_motion.json').write_text(json.dumps(dict(fps=60,space='facing forward, ground axis',
             cumulative_cm=np.round(data[SWEEP+'_m']*100,5).tolist()),indent=2),encoding='utf-8')
    (out/'authoring.json').write_text(json.dumps(profile,ensure_ascii=False,indent=2),encoding='utf-8')

if __name__=='__main__':
    run(*map(Path,sys.argv[1:4]))
