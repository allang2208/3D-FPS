from solve import *
if source_dir==work:np.savez(work/'rig.npz',names=ns,parents=parents,rest=rest)
def dump(side,key,p,scale,fps=60):
    local=inv(bind)@rel(p);q=quat(rot(local))
    q[1:]*=np.cumprod(np.where((q[1:]*q[:-1]).sum(2)<0,-1.,1.),axis=0)[:,:,None]
    data=np.concatenate((pos(local)*.01,q[:,:,[3,0,1,2]]),axis=2).astype('f')
    dest=source_dir/side;dest.mkdir(exist_ok=True)
    np.savez(dest/(key+'.npz'),channels=data,scales=scale,fps=fps,weights=np.empty((len(data),0)))
def emit(key,p,sc,paired=True,primary=True):
    if primary:
        dump('Single',key,p,sc);dump('Left',key,mirror(p),sc)
    if paired and source_dir==work:
        # Keep main-hand geometry rigid in the independent R3 stance.
        shift=rig_r['idle'][0,wp]@inv(G0)
        q=p.copy();ids=arms['r']+gun+[I('ik_hand_gun'),I('ik_hand_r')]
        q[:,ids]=shift@p[:,ids]
        if key.startswith('inspect'):
            # One-handed inspect keeps the magazine seated, since the other hand may be busy.
            for j in [mag,I('WPN_Bullet'),I('WPN_Follower')]:q[:,j]=q[:,wp]@grip[j]
        dump('r',key,q,sc);dump('l',key,mirror(q),sc)
def body_track(side,key):
    # Reuse R3's hand separation, recovery spin and V5's alternating arm phase, not an invented akimbo source.
    v5=key.startswith('sprint')
    if v5:
        f=np.load(work.parent/'PairSprintV5_20261218'/(side+'_source.npz'));drive=f[key].astype('d')
    else:
        folder=work.parent/'PistolFamily_20261217'/'M1911';f=np.load(folder/'rig.npz')
        k=key
        if not (folder/side/(k+'.npz')).exists():k=k.replace('_fitted','').replace('_long','')
        raw=np.load(folder/side/(k+'.npz'));d=raw['channels'].astype('d')
        drive=mat(mats(d[:,:,[4,5,6,3]]),d[:,:,:3]*100)
        ref=f['rest'].astype('d');ids=f['names'].tolist()
        for i,parent in enumerate(f['parents']):
            if parent:
                j=ids.index(parent);drive[:,i]=drive[:,j]@inv(ref[j])@ref[i]@drive[:,i]
            else:drive[:,i]=ref[i]@drive[:,i]
    find=f['names'].tolist().index
    g=drive[:,find('WPN_root')]
    target=rig_r if side=='r' else rig_l
    pose=extend(target['idle_empty' if 'empty' in key else 'idle'][0])
    out=np.broadcast_to(pose,(len(g),len(pose),4,4)).copy()
    ids=gun+[I('ik_hand_gun')]+[j for j in arms[side] if ns[j].startswith(digits+('hand',))]
    # Place the G18 contact at the donor wrist through the V5 spin.
    h=I('hand_'+side)
    root=g if v5 else drive[:,find(ns[h])]@inv(pose[h])@pose[wp]
    out[:,ids]=root[:,None]@inv(pose[wp])@pose[ids]
    for j in arms[side]:
        if j not in ids:out[:,j]=drive[:,find(ns[j])]
    if not v5 and key.startswith('quick'):
        # Carry through the release/regrip, always on V9 finger lengths.
        follow=drive[:,find(ns[h])]
        for j in arms[side]:
            if not ns[j].startswith(digits):continue
            donor=drive[:,find(ns[j])]
            q=rot(out[:,j]);out[:,j,:3,:3]=turn(q,rot(donor),.56)
            out[:,j,:3,3]=pos(out[:,J[j]])+mv(rot(out[:,J[j]]),pos(bind[j]))
    out[:,I('ik_hand_'+side)]=out[:,h]
    sc=np.ones(out.shape[:2],'f');sc[:,-1]=.0001
    if 'empty' in key:sc[:,I('WPN_Bullet')]=.0001
    dump(side,key,out,sc,120 if v5 else int(raw['fps']))
rig_r=rig('r');rig_l=rig('l')
meta={};parts={}
def make(key,src,ads=False,dry=False,pair=False):
    c=clip(src,ads,dry);p,sc=solve(c)
    meta[key]=c.meta
    if src.startswith('super_sprint'):parts[key]=p,sc
    if src=='melee_miss_01':emit('quickcombat'+('_empty' if dry else ''),p,sc,False)
    if src=='sprint_loop':emit('sprint'+('_empty' if dry else ''),p,sc,False)
    emit(key,p,sc,pair)
    print(key,len(p),flush=True)
if '--drums' in sys.argv:
    for k in seqs:
        if k.startswith('reload') and '_drum' in k:
            make(k,k,pair=not k.endswith('_fast'));make('aim_'+k,k,True)
    sys.exit()
for dry in [False,True]:
    e='_empty' if dry else ''
    for k,label in [('idle','idle'),('aim','aim_offset'),('equip','draw'),('holster','holster'),('draw_quick','draw_quick'),('holster_quick','holster_quick'),('sprint_loop','sprint_loop'),('super_sprint_in','super_sprint_in'),('super_sprint_loop','super_sprint_loop'),('super_sprint_out','super_sprint_out')]:
        make(k+e,label,False,dry,k in ('idle','equip','holster'))
    if dry:make('melee_miss_01_empty','melee_miss_01',False,True)
    make('equip_charge'+e,'draw' if dry else 'draw_first',False,dry)
    # Pack the lift, loop and recovery using the project's two common boundary keys.
    a,b,c=[parts['super_sprint_'+k+e] for k in ['in','loop','out']]
    v,w=[np.concatenate((a[i][:-1],b[i][:-1],c[i]),axis=0) for i in [0,1]]
    v[168]=v[46]
    for i in range(1,6):
        for edge,direction in [(46,-1),(168,1)]:
            u=smooth(0,6,i);j=edge+i*direction
            v[j]=mat(turn(rot(v[edge]),rot(v[j]),u),pos(v[edge])*(1-u)+pos(v[j])*u)
    emit('tactical_sprint'+e,v,w,False)
for label in seqs:
    if label.startswith(('reload','fire','inspect','melee','jog_in','jog_out','sprint_in','sprint_out','jog_loop','walk_loop','freefall_loop','jump','ads_')):
        make(label,label,pair=label.startswith(('inspect','fire','reload')) and not ('_fast' in label or label.endswith('_xmag')))
        if label.startswith(('reload','fire')):make('aim_'+label,label,True)
for k in seqs:
    if k.startswith('grip_'):make(k,k)
for side in ('rl' if source_dir==work else ''):
    for k in ['sprint','yield','quickcombat','quickcombat_fitted','quickcombat_long','quickcombat_left','quickcombat_left_fitted','quickcombat_left_long']:
        for end in ['','_empty']:body_track(side,k+end)
(source_dir/'timing.json').write_text(json.dumps(meta,indent=2))
