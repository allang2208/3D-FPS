from fit import *
keys=list(json.loads((work/'timing.json').read_text()))
def emit(side,key,p):
    fn=work/side/(key+'.npz')
    d=dict(np.load(fn))
    ids=arms['r']+arms['l']+[I('ik_hand_l'),I('ik_hand_r')]
    if side in ('r','l'):ids=arms[side]+[I('ik_hand_'+side)]
    local=inv(bind)@rel(p);q=quat(rot(local))
    q[1:]*=np.cumprod(np.where((q[1:]*q[:-1]).sum(2)<0,-1.,1.),axis=0)[:,:,None]
    ch=np.concatenate((pos(local)*.01,q[:,:,[3,0,1,2]]),axis=2)
    d['channels'][:,ids]=ch[:,ids]
    (job/side).mkdir(exist_ok=True)
    np.savez(job/side/(key+'.npz'),**d)
def pair(key,p):
    for side in ('r','l'):
        if not (work/side/(key+'.npz')).exists():continue
        a,_=load_pose(work/side/(key+'.npz'))
        source=p if side=='r' else mirror(p)
        shift=a[:,wp]@inv(source[:,wp])
        ids=arms[side]+[I('ik_hand_'+side)]
        a[:,ids]=shift[:,None]@source[:,ids]
        emit(side,key,a)
def apply(key,p):
    emit('Single',key,p);emit('Left',key,mirror(p))
    if not key.startswith(('quickcombat','sprint')):pair(key,p)
def transition(side,key):
    # Keep the project's V5/R3 independent timing and wrist paths. Carry the new
    # local grip only into the planted zones. Never move the spinning prop.
    pose,_=load_pose(work/side/(key+'.npz'))
    idle,_=load_pose(job/side/'idle.npz')
    ids=arms[side];h=I('hand_'+side)
    target=inv(idle[0,wp])@idle[0,h];before=inv(pose[:,wp])@pose[:,h]
    d=norm(pos(before)-pos(target))+3*R.from_matrix(rot(before)@rot(target).T).magnitude()
    alpha=1.-smooth(2.,6.,d)
    if not key.startswith('quick'):alpha[:]=1.
    else:alpha=blur(alpha,2.0)
    wpalm=pose[:,wp]@target
    wrist=mat(turn(rot(pose[:,h]),rot(wpalm),alpha),pos(pose[:,h])+(pos(wpalm)-pos(pose[:,h]))*alpha[:,None])
    ref=rel(pose);aim=rel(idle[0])
    pole_reach(pose,side,pos(wrist));pose[:,h]=wrist;pose[:,I('ik_hand_'+side)]=wrist
    for i in ids:
        if ns[i].startswith(digits):
            q=turn(rot(ref[:,i]),np.broadcast_to(rot(aim[i]),rot(ref[:,i]).shape),alpha)
            chain(pose,i,q)
    emit(side,key,pose)
def main():
    report={};cache={}
    for key in keys:
        p,sc=solve_key(key);apply(key,p)
        if key.startswith('super_sprint_'):cache[key]=p
        if key.startswith('sprint_loop'):apply(key.replace('_loop',''),p)
        if key.startswith('melee_miss_01'):apply(key.replace('melee_miss_01','quickcombat'),p)
        if key.startswith(('reload','aim_reload','inspect')):
            first,_=load_pose(work/'Single'/(key+'.npz'))
            def stat(q):
                result={}
                for n,(v,z) in joint_stats(q).items():
                    result[n]=[round(float(z.max()),3),int(z.argmax())]
                return result
            report[key]=dict(before=stat(first),after=stat(p))
        print(key,len(p),flush=True)
    for e in ('','_empty'):
        a,b,c=[cache['super_sprint_'+n+e]for n in ('in','loop','out')]
        p=np.concatenate((a[:-1],b[:-1],c))
        p[168]=p[46]
        for i in range(1,6):
            for edge,direction in [(46,-1),(168,1)]:
                u=smooth(0,6,i);j=edge+i*direction
                p[j]=mat(turn(rot(p[edge]),rot(p[j]),u),pos(p[edge])*(1-u)+pos(p[j])*u)
        apply('tactical_sprint'+e,p)
    for side in 'rl':
        for fn in (work/side).glob('*.npz'):
            if fn.stem.startswith(('quickcombat','sprint','yield')):transition(side,fn.stem)
    (job/'joints.json').write_text(json.dumps(report,indent=2))
if __name__=='__main__':main()
