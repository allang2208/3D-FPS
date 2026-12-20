"""Bake approved V9/R8 master clips into local-space tracks for the production M16 skeleton."""
import sys,hashlib
from pathlib import Path
T=Path(__file__).resolve().parent
sys.path.insert(0,str(T.parent))
from core import *
from pose import sample
U=W/'GameR1'
rigs=read(U/'rigs.json')
clips=[p.stem for p in sorted((W/'Clips/OT/base').glob('*.npz')) if not p.stem.startswith('burst')]
# Same V9 basis as the live M4 arms, applied to the M16 reference chain.
def skeleton(rig):
    ns=rig['all_bones']; ii={n:j for j,n in enumerate(ns)}
    pp=[ii.get(rig['bones'][n]['parent'],-1) for n in ns]
    rest=np.array([c.make_mat4(*[rig['bones'][n]['l_'+k] for k in ('pos','rot','scl')]) for n in ns])
    g=rest.copy()
    for j,x in enumerate(pp):
        if x>=0:g[j]=g[x]@rest[j]
    return ns,ii,pp,rest,g
def local(v,f,k,spec):
    ns,ii,pp,rest,bind=spec
    if k.startswith('group'):
        h,a=firing(v,f,k)
    else:
        with np.load(W/'Clips'/v/f/(k+'.npz')) as d:
            h=d['bones'].astype('d');a=d['actors'].astype('d')
    if k.endswith('_ext'):
        # Same source clock as the matching 30-round clip. Actual duration
        # already includes the magazine multiplier in the gunsmith stats.
        n=145 if 'empty' in k else 110
        tick=np.linspace(0.,len(a)-1,n)
        h=sample(h,tick);a=sample(a,tick)
    # Both the outgoing and the incoming magazine already use actor 5. During
    # the off-screen swap its transform is intentionally stowed below the camera.
    z=np.broadcast_to(bind,(len(a),*bind.shape)).copy()
    arm=[ii[n] for n in m.bones]
    h[...,:3,:3]=h[...,:3,:3]@c.R_CONV_T*100.
    z[:,arm]=F@h@F
    root=ii['WPN_root']
    mech={'WPN_root':0,'WPN_bolt':1,'WPN_ChargingHandle':2,'WPN_BoltCatch':3,'WPN_Trigger':4,'WPN_SOCKET_Magazine':5}
    convert=F@a[:,:6]@c.R180Z@F
    convert[...,:3,:3]*=100.
    for name,index in mech.items():
        j=ii[name]
        z[:,j]=convert[:,index]@(np.linalg.inv(bind[root])@bind[j])
    result=np.broadcast_to(rest,z.shape).copy()
    active=arm+[ii[n] for n in mech]
    for j in active:result[:,j]=np.linalg.inv(z[:,pp[j]])@z[:,j]
    pos=result[...,:3,3].astype('<f4')
    scl=np.linalg.norm(result[...,:3,:3],axis=-2)
    rot=m.quat(result[...,:3,:3]/scl[...,None,:]).astype('<f4')
    rot[1:]*=np.cumprod(np.where((rot[1:]*rot[:-1]).sum(-1)<0.,-1,1),axis=0)[...,None]
    return pos,rot,scl.astype('<f4')
def firing(v,f,k):
    # Each confirmed shot starts one self-contained segment. No future
    # bolt stroke is present if that shot is the last in a partial burst.
    import pose
    master='fire_ads' if k.endswith('_ads') else 'fire'
    z=np.load(M/'Animation/Poses'/(master+'.npz'))
    h,b,_=source(master)
    parts=[]
    for j in range(3):
        times=[.08*i for i in range(j+1)]
        t=np.arange(24+int(j==2))/60.+times[-1]
        hands,body,actors=pose.recoil(h,b,z['actors'].astype('d'),times,t)
        delta=np.array([.035,4.4,-3.39] if master=='fire_ads' else [0.,1.5,-2.95])
        body[:,:3,3]+=delta
        hands[:,:,:3,3]+=delta
        actors[:,:7,:3,3]+=delta
        hands=pose.seat(hands,body,v,f,master,np.arange(len(t)),t,actors[:,7],'std')
        parts.append((hands,actors))
    return tuple(np.concatenate(p) for p in zip(*parts))
def run():
    records=read(U/'catalog.json') if '--groups' in sys.argv else {}
    for v in variants:
        spec=skeleton(rigs[v])
        for f in families:
            group=v+'_'+f;folder=U/'Tracks'/group;folder.mkdir(exist_ok=True,parents=True)
            rows=[r for r in records.get(group,{}).get('clips',[]) if r['key'] in clips]
            for k in (clips+(['group','group_ads'] if v!='AO' else [])):
                if any(r['key']==k for r in rows):continue
                pos,rot,scl=local(v,f,k,spec)
                path=folder/(k+'.npz')
                np.savez_compressed(path,pos=pos,rot=rot,scl=scl,fps=np.array([60],dtype='<i4'))
                stem='A_M16_'+group+'_'+k
                rows.append(dict(key=k,file=str(path.relative_to(U)),path='/Game/Weapons/M16A2/MW19_R1/'+group+'/'+stem,keys=len(pos),sha256=hashlib.sha256(path.read_bytes()).hexdigest()))
            records[group]=dict(mesh=rigs[v]['mesh'],skeleton=rigs[v]['skeleton'],bones=spec[0],clips=rows)
            print('M16',group,len(rows),flush=True)
            dump(U/'next.json',records)
    (U/'next.json').replace(U/'catalog.json')
if __name__=='__main__':run()
