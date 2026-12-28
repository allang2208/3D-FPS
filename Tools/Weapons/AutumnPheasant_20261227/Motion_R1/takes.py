"""AP motion board. Art-directed assembly on a common 60 Hz clock. No import into UE."""
from solve import *
import sys
from math import pi
TRACKS=WORK/'Takes';TRACKS.mkdir(exist_ok=True)
RIG=json.loads((SRCROOT:=ART/'AutumnPheasant_20261227'/'R4'/'Rig.json').read_text())
S=RIG['art_scale']
B=np.diag([-1.,-1.,1.])
ORIGIN=np.array([4.95557833,.00006915,-2.79199955])*.0254
FPS=60
MECH=['j_barrel','j_breakaction','j_trigger','j_safety','j_ejectortop','j_ejectorbottom']
CLIPS=[
 ('draw_first','首次装备'),('idle','持枪待机'),('fire','第一发'),('reload','单发补装'),
 ('fire_last','末发'),('reload_empty','空仓双装'),('ads_in','举枪瞄准'),('aim_idle','瞄准待机'),
 ('fire_ads','瞄准射击'),('ads_out','退出瞄准'),('reload_fast','快速补装'),
 ('double','双管齐射'),('reload_empty_fast','快速双装'),('inspect','翻转检视'),
 ('walk_loop','行走'),('jog_loop','小跑'),('jog_out','小跑收势'),
 ('sprint_in','进入冲刺'),('sprint_loop','冲刺'),('sprint_out','退出冲刺'),
 ('super_sprint_in','战术冲刺起手'),('super_sprint_loop','高举冲刺'),('super_sprint_out','战术冲刺收势'),
 ('jump','起跳'),('freefall_loop','滞空'),('jump_land','落地'),
 ('melee_miss_01','近战挥空 A'),('melee_hit_01','近战命中 A'),
 ('melee_miss_02','近战挥空 B'),('melee_hit_02','近战命中 B'),
 ('melee_miss_03','近战挥空 C'),('melee_hit_03','近战命中 C'),
 ('holster','收起'),('draw','常规装备')]
HOLD={'idle','aim_idle','walk_loop','jog_loop','jog_out','jump','freefall_loop','jump_land','sprint_in','sprint_loop','sprint_out','super_sprint_in','super_sprint_loop','super_sprint_out'}
BASE={'fire_ads':'fire','double':'fire_last'}
TRANS={'sprint_in':'a_walk_to_sprint','sprint_out':'a_sprint_to_walk','super_sprint_in':'a_walk_to_super_sprint','super_sprint_out':'a_super_sprint_to_walk','jump':'a_jumpdelta','jump_land':'a_landdelta','jog_out':'a_jog_to_walk'}
def res(k,slot=0):
    a=seq_ai(k,slot)
    p,r=load_src_anim(a);frames=round(60*(len(p)-1)/SRC['anims'][a]['fps'])+1
    return resample_pr(p,r,frames)
def add(base,seq,slot=0,gain=1.,length=None):
    pa,ra=res(seq,slot)
    if length:pa,ra=resample_pr(pa,ra,length)
    t=len(pa)
    w=np.broadcast_to(gain,t)[:,None]*seq_w(seq)[None,:]
    pb,rb=base
    if len(pb) not in [1,t]:pb,rb=pb[:1],rb[:1]
    rv=Rotation.from_matrix(ra.reshape(-1,3,3)).as_rotvec().reshape(t,-1,3)
    return pb+pa*w[:,:,None],rb@Rotation.from_rotvec((rv*w[:,:,None]).reshape(-1,3)).as_matrix().reshape(ra.shape)
ID=(P0_IDLE[:1],R0_IDLE[:1])
def make_clip(k):
    if k=='idle':
        p,r=res('a_idle_active',0)
        # Use only the quiet opening breath. Fade back to the reference pose.
        t=181;w=(np.sin(np.linspace(0,pi,t))**2)[:,None]*seq_w('a_idle_active')[None,:]
        rv=Rotation.from_matrix(r[:t].reshape(-1,3,3)).as_rotvec().reshape(t,-1,3)
        return ID[0]+p[:t]*w[:,:,None],ID[1]@Rotation.from_rotvec((rv*w[:,:,None]).reshape(-1,3)).as_matrix().reshape(t,-1,3,3)
    if k=='aim_idle':
        p,r=res('ads_in');return np.repeat(p[-1:],84,0),np.repeat(r[-1:],84,0)
    if k=='fire_ads':
        pp,rr=res('ads_in');p,r=res('fire',1)
        return pp[-1:]+(p-p[:1]),rr[-1:]@(r[:1].swapaxes(-1,-2)@r)
    if k in TRANS:
        pb,rb=add(ID,TRANS[k])
        if k in ('jump','jump_land','jog_out'):
            phase=np.linspace(0.,1.,len(pb))
            if k=='jump':fade=1-smoothstep(.76,1.,phase)
            elif k=='jump_land':fade=1-smoothstep(.69,1.,phase)
            else:fade=smoothstep(0,.24,phase)*(1-smoothstep(.79,1.,phase))
            return add(ID,TRANS[k],0,fade)
        return pb,rb
    if k in ('sprint_loop','super_sprint_loop'):
        p,r=add(ID,TRANS[k.replace('_loop','_in')])
        return add((p[-1:],r[-1:]),k,1,.58 if k=='sprint_loop' else .70)
    if k in ('walk_loop','jog_loop','freefall_loop'):
        return add(ID,k,1,1.)
    return res(BASE.get(k,k))
def mix(A,B,t):
    out=A.copy()
    r=Rotation.from_matrix((A[:,:3,:3].transpose(0,2,1)@B[:,:3,:3])).as_rotvec()
    out[:,:3,:3]=A[:,:3,:3]@Rotation.from_rotvec(r*t[:,None]).as_matrix()
    out[:,:3,3]=A[:,:3,3]*(1-t[:,None])+B[:,:3,3]*t[:,None]
    return out
def build(k):
    key=BASE.get(k,k)
    p,r=make_clip(k)
    n=len(p);t=np.arange(n)/60
    # The locomotion delta uses a different root axis to the viewmodel attachment.
    if k.startswith('sprint_'):
        p=p.copy();r=r.copy()
        w=basis(fk_src(p,r))
        anchor=w[:,120]@np.linalg.inv(B0_IDLE_BL[120])@B0_IDLE_BL[117]
        rot=anchor[:,:3,:3]
        v=np.linalg.norm(Rotation.from_matrix(rot@B0_IDLE_BL[117,:3,:3].T).as_rotvec(),axis=1)
        wgt=smoothstep(.015,.90,v)
        anchor[:,:3,3]+=wgt[:,None]*[.0,-.7,10.35]
        p[:,117]=anchor[:,:3,3]@C_SRC_TO_BL/S_INCH
        r[:,117]=C_SRC_TO_BL.T@rot
    if k in ('jump','jump_land','freefall_loop'):
        w=basis(fk_src(p,r));anchor=w[:,120]@np.linalg.inv(B0_IDLE_BL[120])@B0_IDLE_BL[117]
        p[:,117]=anchor[:,:3,3]@C_SRC_TO_BL/S_INCH
        r[:,117]=C_SRC_TO_BL.T@anchor[:,:3,:3]
    # Do not clamp the opening lever thumb or the two hands in examination/transition clips.
    solvekey=k if k not in ['reload','reload_empty','reload_fast','reload_empty_fast'] else 'break'
    hands,b,cam=retarget_src_to_manny(solvekey,p,r)
    cam[:,:3,3]/=100
    b[:,:,:3,3]/=100
    bl=lambda key:b[:,IDSRC[key]]
    g=bl('tag_sling')
    # Constant reference axes for the R4 model.
    gun=g@mat(B,ORIGIN)
    pose={}
    for name in MECH:
        rel=np.linalg.inv(g)@bl(name)
        zero=np.linalg.inv(B0_IDLE_BL[IDSRC['tag_sling']])@B0_IDLE_BL[IDSRC[name]]
        zero[:3,3]/=100
        D=rel@np.linalg.inv(zero)
        T=mat(B@D[:,:3,:3]@B,((D[:,:3,:3]@ORIGIN)+D[:,:3,3]-ORIGIN)@B.T/S)
        pose[name]=T
    # Left/right hand poses refer to the project probe's bone axes. Transport their deformation, not the rest axes.
    for j,bn in enumerate(V9_BONES):
        ref=G_REF[UE_IDX[bn]].copy()
        ref[:3,:]/=100;ref=F_FLIP@ref@F_FLIP
        hands[:,j]=hands[:,j]@np.linalg.inv(ref)
    shots=np.broadcast_to(np.eye(4),(n,4,4,4)).copy()
    show=np.zeros((n,4),'f')
    moments=[]
    # Separate new and spent skin props. No old shell may follow a fresh round.
    for m in [0,1]:
        bullet=bl('j_ammo_0'+str(m+1))
        charged=bl('tag_barrel_attach')@mat(p=np.array([.523,-.002,.115 if m==0 else -.786])*.0254)
        isload=k.startswith('reload') and (m==0 or 'empty' in k)
        shots[:,m]=bullet
        show[:,m]=1
        if isload:
            event=next(e for e in SEQS[k]['events'] if e['options']=='shell_eject'+str(m+1))
            start=round(event['cycle']*(n-1));moments.append((start,'eject_'+str(m+1)))
            inside=np.linalg.norm(bullet[:,:3,3]-charged[:,:3,3],axis=1)
            valid=np.where(inside<.005)[0]
            if len(valid):
                seat=int(valid[0]);moments.append((seat,'seat_'+str(m+1)))
                # Center the R4 shell in the inherited carry pivot. Keep the seated rim visible.
                shots[:,m,:3,3]-=bullet[:,:3,0]*(.0102*(1.-smoothstep(seat-8,seat,np.arange(n))))[:,None]
            show[:,m]=(inside<.79).astype('f')
            spent=charged.copy()
            e0=spent[start,:3,3].copy()
            aft=-spent[start,:3,0]
            vel=aft*1.47+np.array([-.44 if m==0 else .18,.05,.50 if m==0 else .20])
            u=t[start:]-t[start]
            spent[start:,:3,3]=e0+vel*u[:,None]+np.array([0.,0.,-4.905])*u[:,None]**2
            spin=np.array([6,12 if m else -11,-7 if m else 10.])
            spent[start:,:3,:3]=Rotation.from_rotvec(u[:,None]*spin).as_matrix()@spent[start,:3,:3]
            shots[:,m+2]=spent;show[:min(start+37,n),m+2]=1.
    # Work in a common camera frame, with small directional drift and a custom twin-shot impulse.
    move=np.broadcast_to(np.eye(4),(n,4,4)).copy()
    if k.startswith('super_sprint'):
        angle=Rotation.from_matrix(g[:,:3,:3]@B0_IDLE_BL[117,:3,:3].T).magnitude()
        move[:,:3,3]+=smoothstep(.1,1.15,angle)[:,None]*[.025,.052,.020]
    if k in ('aim_idle','fire_ads','ads_in','ads_out'):
        weight=np.ones(n)
        if k.startswith('ads_'):
            weight=q5(np.linspace(0,1,n))
            if k=='ads_out':weight=1-weight
        move[:,:3,3]+=weight[:,None]*[-.00043,.043,.00065]
    if k=='double':
        env=(1-np.exp(-t*64))*np.exp(-t*8)
        move[:,:3,:3]=Rotation.from_rotvec(np.stack([.116*env,-.038*env,.026*env],1)).as_matrix()
        move[:,:3,3]=np.stack([.007*env,-.035*env,.004*env],1)
    if k in ('aim_idle','idle'):
        env=np.sin(np.linspace(0,2*pi,n));ease=np.sin(np.linspace(0,pi,n))**2
        move[:,:3,3]+=np.stack([env*ease*.0017,np.zeros(n),ease*.0024],1)*(.31 if k=='aim_idle' else 1)
    gun=move@gun;hands=move[:,None]@hands;shots=move[:,None]@shots
    # Game camera framing, stored separately from skeletal motion.
    camera=cam.copy()
    name=BASE.get(k,k)
    marks=[]
    if name in SEQS:
        for e in SEQS[name]['events']:
            if e['code']==5004:marks.append([round(e['cycle']*(n-1)),e['options']])
    if k in ('double','fire','fire_ads','fire_last'):marks.append([0,'weap_charlie725_fire_plr_shot'])
    if k in ('ads_in','ads_out'):marks.append([0,'weap_sh_charlie725_ads_'+('up' if k=='ads_in' else 'down')])
    return dict(hands=hands,gun=gun,mechanics=np.stack([pose[nm] for nm in MECH],axis=1),camera=camera,rounds=shots,show=show),dict(id=k,length=n,events=sorted(moments),sounds=sorted(marks))
if __name__=='__main__':
    (WORK/'config.json').write_text(json.dumps(dict(bones=V9_BONES,mechanics=MECH,scale=S,clips=CLIPS),ensure_ascii=False),encoding='utf8')
    only=sys.argv[1:]
    for k,_ in CLIPS:
        if only and k not in only:continue
        data,evt=build(k)
        np.savez(TRACKS/(k+'.npz'),**{z:b.astype('f') for z,b in data.items()})
        (TRACKS/(k+'.json')).write_text(json.dumps(evt))
        print(k,evt['length'],evt['events'],flush=True)
