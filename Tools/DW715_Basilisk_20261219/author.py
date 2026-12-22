"""Selected single-wield 715 takes. Parent-local source time, target pivots in centimetres."""
from solver import *
from pathlib import Path
import json
from scipy.spatial import cKDTree

out=work/'Actions';out.mkdir(exist_ok=True)
G=[j for j,n in enumerate(ns) if n.startswith('WPN_') or n=='ik_hand_gun']
drum=[I('WPN_Cylinder'),I('WPN_Extractor')]+[j for j,n in enumerate(ns) if n.startswith(('WPN_Case_','WPN_Round_'))]
crane=[I(n) for n in ('WPN_Crane','WPN_SOCKET_Eject','WPN_SOCKET_Magazine','WPN_Bullet','WPN_Follower')]+drum
ad=seated('aim')
def blend(a,b,t):
    t=np.broadcast_to(np.asarray(t)[:,None],b.shape[:2])
    a=np.broadcast_to(a,b.shape)
    r=turn(rot(a).reshape(-1,3,3),rot(b).reshape(-1,3,3),t.ravel()).reshape(*t.shape,3,3)
    return mat(r,pos(a)+(pos(b)-pos(a))*t[...,None])
def sample(seq,which=0):
    data=seqs[seq];rec=data['records'][which]
    meta=next(x for x in sdata['actions'] if x['key']==data['aliases'][0])
    hz=meta['rate'];span=(rec['samples']-1)/hz
    t=np.arange(round(span*FREQ)+1)/FREQ
    p,q,_=track(rec['record']);p=p.copy();r=mats(q)
    layers={}
    for layer in data['layers']:
        key=layer['sequence'];ix=int(key=='aim_offset' and which==1)
        row=seqs[key]['records'][ix];dp,dq,w=track(row['record'])
        if not row['additive'] or any(layer['window']) or layer['flags']:raise ValueError(key)
        # Zero endpoints of the locomotion blends are identity. The ADS endpoint
        # is a static weighted offset even though it has no changing tracks.
        layers[key]=row['record']
        rv=R.from_quat(dq[0]).as_rotvec()*w[:,None]
        p+=dp[0]*w[:,None];r=r@R.from_rotvec(rv).as_matrix()
    x=Clip(p,quat(r),hz).sample(t)
    return t,eye(x),camframe(x[:,idsrc['tag_camera']]),dict(sequence=seq,record=rec['record'],input=which,source_fps=rec['fps'],playback_fps=hz,samples=rec['samples'],duration=span,script=meta,layer_inputs=layers,events=data['events'],lua=data['cues'])
def shoot_angle(b,name,axis):
    i=idsrc[name]
    d=inv(b[:,body])@b[:,i]@inv(inv(src0[body])@src0[i])
    return np.unwrap(R.from_matrix(rot(d)).as_rotvec()[:,axis])
def around(ref,r):
    c=pos(ref)
    return mat(r,c-mv(r,c))
def mechanism(p,b,seq):
    g=p[:,wp];local=inv(g[:,None])@p
    def axle(n,r):
        return around(local[:,I(n)],r)
    def ry(rad):
        return R.from_rotvec(rad[:,None]*[0.,1.,0.]).as_matrix()
    amt=np.zeros(len(p))
    if seq=='fire_pre':
        def travel(n):
            a=shoot_angle(b,n,1)
            return np.clip((a-a[0])/(a[-1]-a[0]),0,1)
        amt=travel('j_trigger')
        # Match 715's firing reference for the cocked end of the hammer.
        for n,r in [('WPN_Hammer',-.45*travel('j_hammer')),('WPN_Trigger',.24*amt)]:
            p[:,I(n)]=g@axle(n,rx(np.rad2deg(r)))@local[:,I(n)]
        a=shoot_angle(b,'j_cylinder',0)
        theta=(a-a[0])/(a[-1]-a[0])*(np.pi/3)
        p[:,drum]=(g@axle('WPN_Cylinder',ry(theta)))[:,None]@local[:,drum]
    elif seq=='draw_first':
        # Source hinge and cylinder are siblings. Remove hinge rotation before
        # applying the roll once to the 715's six-round parent/child assembly.
        h=shoot_angle(b,'j_cylinder_hinge',0)
        roll=shoot_angle(b,'j_cylinder',0)-h
        swing=+np.deg2rad(77.6)*np.clip(h/h.min(),0,1)
        tilt=axle('WPN_Crane',ry(swing))
        spin=axle('WPN_Cylinder',ry(-(roll-roll[-1])*5/6))
        p[:,crane]=(g@tilt)[:,None]@local[:,crane]
        p[:,drum]=(g@tilt@spin)[:,None]@local[:,drum]
    return amt
def body_pose(b,t,seq,ads):
    anchor=ad if ads else orig
    p=np.broadcast_to(anchor,(len(t),len(ns),4,4)).copy()
    if seq=='fire_pre':return p
    # Source right palm position is registered to the approved 715 socket.
    tr=mat(p=pos(anchor[wp])-pos(src0[body]))
    b=tr@b
    g=b[:,body]@inv(tr@src0[body])
    p[:,G]=g[:,None]@anchor[G]
    for s in 'rl':
        h=I('hand_'+s)
        for j in arms[s]:
            name=ns[j]
            if name.startswith(digits+('hand',)):p[:,j]=g@anchor[j];continue
            i=idsrc[lookup(name)]
            # Use original 715 shoulder base. Borrow elbow pole and roll.
            joint=pos(anchor[j])+pos(b[:,i])-pos(tr@src0[i])
            p[:,j]=mat(rot(b[:,i])@rot(src0[i]).T@rot(anchor[j]),joint)
        if s=='l':pose_fit(p,b,s)
        else:
            hand=p[:,h].copy()
            pole_reach(p,s,pos(hand),-rot(hand)[:,:,0])
            twist(p,s,hand);p[:,I('ik_hand_'+s)]=hand
    f=np.ones(len(t))
    if seq=='holster' or seq.startswith('melee_'):f*=smooth(0,.048,t)
    if seq!='holster':f*=smooth(t[-1],t[-1]-.105,t)
    # Ease the arm bases while maintaining a rigid right grip. No mixing the
    # offscreen start of draw or the offscreen end of holster with idle.
    sel=np.where(f<1)[0]
    if len(sel):
        v=blend(anchor,p[sel],f[sel])
        for s in 'rl':
            h=I('hand_'+s)
            if s=='r':
                attached=G+[j for j in arms[s] if ns[j].startswith(digits+('hand',))]
                v[:,attached]=(v[:,wp]@inv(anchor[wp]))[:,None]@anchor[attached]
            else:
                # Interpolate the release in weapon space and the fingers in
                # parent space. This retains the separation in fast holsters.
                relhand=inv(p[sel,wp])@p[sel,h]
                v[:,h]=v[:,wp]@blend(inv(anchor[wp])@anchor[h],relhand[:,None],f[sel])[:,0]
                fingers=[j for j in arms[s] if ns[j].startswith(digits)]
                mixed=blend(old[fingers],rel(p[sel])[:,fingers],f[sel])
                for a,j in enumerate(fingers):v[:,j]=v[:,J[j]]@mixed[:,a]
            pole_reach(v,s,pos(v[:,h]))
            v[:,I('ik_hand_'+s)]=v[:,h]
        # Keep exact end posture, including the accepted twist bases.
        for s in 'lr':
            for j in arms[s]:
                if 'twist' in ns[j]:
                    v[:,j,:3,:3]=turn(np.broadcast_to(rot(anchor[j]),(len(v),3,3)),rot(v[:,j]),f[sel])
        p[sel]=v
    p[f==0]=anchor
    return p
def channels(p):
    l=inv(bind)@rel(p);q=quat(rot(l))
    q[1:]*=np.cumprod(np.where((q[1:]*q[:-1]).sum(2)<0,-1.,1.),axis=0)[:,:,None]
    c=np.concatenate([pos(l)*.01,q[:,:,[3,0,1,2]],np.ones_like(pos(l))],2)
    c[:,I('WPN_Loader'),7:]=.0001
    return c.astype('f')
def main():
    from contact import pad_fit,index_finger
    plan=[];k0=1
    takes=[('draw_first','draw_first',0),('draw','draw',0),('holster','holster',0),('charge_hip','fire_pre',0),('charge_ads','fire_pre',1)]
    for i in (1,2,3):
        for mode in ('miss','hit'):
            n='melee_%s_%02d'%(mode,i);takes.append((n,n,0))
    for key,seq,ix in takes:
        t,b,cam,meta=sample(seq,ix)
        if seq.startswith('melee_hit'):
            _,start,cc,_=sample(seq.replace('hit','miss'))
            # Same windup until the 8/30 split, retain each recorded recovery.
            a=smooth(8,10,t*30)
            b=blend(start,b,a)
            cam=blend(cc[:,None],cam[:,None],a)[:,0]
        p=body_pose(b,t,seq,ix)
        pull=mechanism(p,b,seq)
        release=index_finger(p,b,pull,seq)
        if seq.startswith('melee_miss'):
            windup=p[:49].copy();shared=release[:49].copy()
        if seq.startswith('melee_hit'):p[:49]=windup;release[:49]=shared
        c=channels(p)
        weights=pad_fit(p,pull)*(1.-release[:,None])
        np.savez_compressed(out/(key+'.npz'),channels=c,fps=FREQ,weights=weights,camera=cam.astype('f'))
        marks={}
        if seq=='fire_pre':marks={'Trigger':.08,'Cocked':float(t[-1])}
        if seq=='draw_first':marks={'Swing out':5/30,'Close':13/30,'Seated':14/30}
        if seq.startswith('melee_'):marks={'Branch':8/30,'Recover':26/30}
        plan.append(dict(key=key,action='A_DW715_'+key,start=k0,end=k0+len(t)-1,markers=marks,**meta))
        k0+=len(t)+round(.36*FREQ)
        print(key,len(t),flush=True)
    (work/'Timeline.json').write_text(json.dumps(dict(fps=FREQ,clips=plan,version='DW715 Basilisk R1',model=sdata['source'],sha256=sdata['sha256'],skeleton='SK_DW715_Manny',camera='Baked once on skeleton in view space. Camera reference kept separately.',mapping={ns[j]:lookup(ns[j]) for s in 'rl' for j in arms[s]}|{'WPN_root':'tag_pistol_offset','WPN_Crane':'j_cylinder_hinge','WPN_Cylinder':'j_cylinder','WPN_Hammer':'j_hammer','WPN_Trigger':'j_trigger','View':'tag_camera'},parents=dict(zip(ns,rig['parents'].tolist()))),indent=2))
if __name__=='__main__':main()
