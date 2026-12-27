"""Fit the assembled carrier to all three body poses AND adjacent load paths."""
from quiver_sweep import *
from itertools import product
def clouds(sex,groups,pb,mo,cs):
    arms=[];packs=[]
    for g in groups:
        for pose in poses_to_fit:
            arms.append(arm_vertices(mo,pb,g,sex,pose))
            _,hip,sp=poses(sex,pose)
            tohip=np.linalg.inv(hip)@sp
            for item in bags:
                q=cs[sex,item,g['pieces'][1]]
                if q['rigid_mesh']:
                    R,p=placement(q);_,a=shape(q['rigid_mesh'])
                    pts=a['v']@R.T+p
                else:
                    pts,a,_=dressed(q['harness'],sex,pose,'spine')
                    mask=red(q['harness'])
                    f=np.asarray(q['current_and_previous_wpo'])
                    pts+=((pts-f[:3])@f[3:12].reshape(3,3).T+f[12:15])*mask[:,None]
                cloud=transform(pts,tohip)
                t=a['t'];t=t[(cloud[t,0]<-14.).any(1)]
                p=np.vstack((cloud[cloud[:,0]<-14.],cloud[t].mean(1)))
                packs.append(p[(p[:,2]>59)&(p[:,2]<145)&(p[:,1]>-28)])
    return np.vstack(arms),np.vstack(packs)
def approximate(cloud,step=.32):
    q=np.unique(np.rint(cloud/step).astype(int),axis=0)
    return cKDTree(q*step)
def solve(r,mo,pb,cs):
    sex=r['sex'];groups=[g for g in sets if g['id']in r['sets']]
    name=r['id']
    path=cache/'Envelope'/(name+'.npz');path.parent.mkdir(parents=True,exist_ok=True)
    q=r['old_motion'];ref=r['previous_mount']
    if not path.exists():
        a,p=clouds(sex,groups,pb,mo,cs);np.savez(path,arms=a.astype('f'),packs=p.astype('f'))
    with np.load(path)as stuff:
        arms=approximate(stuff['arms']);bags=approximate(stuff['packs'])
    raw=shape(ref)[1];v=raw['v'];mk=red(ref)
    rigid=v[mk>.988]
    rpts=np.unique(np.rint(rigid/.82),axis=0)*.82
    origin=np.mean(q['arrow_tips'],0)+np.array(q['arrow_up'])*42
    trials=np.array(list(product([6.,10.,14.,17.,20.],[-9.,-5.,-2.,1.,4.,7.],[-29.5,-31.5,-33.5,-35.],[-8.,-9.5,-11.,-12.5])))
    # Rearward tilt and outward cant are independent; never distort the leather shell.
    matrices=Rotation.from_euler('xy',trials[:,:2],degrees=True).as_matrix()
    shifts=np.c_[np.minimum(-.25,trials[:,2]-origin[0]),trials[:,3]-origin[1],np.zeros(len(trials))]
    positions=lambda p:np.einsum('nij,pj->npi',matrices,p-origin)+origin+shifts[:,None]
    arrows=positions(np.array(q['arrow_tips'])[:,None,:].__add__(np.linspace(42.,76.,32)[None,:,None]*np.array(q['arrow_up'])).reshape(-1,3))
    def distance(tree,positions):return tree.query(positions,distance_upper_bound=6.,workers=2)[0].min(1).clip(0.,6.)
    a=distance(arms,arrows);b=distance(bags,arrows)
    caps=positions(rpts)
    length=np.linalg.norm(caps-rpts,axis=2).max(1)
    ok=(length<15.65)&(np.max(caps[:,:,0],axis=1)<-21.2)
    score=np.minimum(a,2.25)+np.minimum(b,2.25)-.16*abs(shifts[:,0])-.062*abs(shifts[:,1])-.017*abs(trials[:,1])-.022*abs(trials[:,0]-10)
    score-=20.*(~ok)
    subset=np.argsort(-score)[:55]
    p=distance(arms,caps[subset]);s=distance(bags,caps[subset])
    rating=score[subset]+np.minimum(p,1.5)+np.minimum(s,1.4)
    rating+=np.minimum(1.3,np.minimum.reduce([p,s,a[subset],b[subset]]))*.50
    winner=np.argmax(rating);j=subset[winner]
    stats=[a[j],b[j],p[winner],s[winner],length[j]]
    print(name,np.round(trials[j],1),np.round(stats,2),flush=True)
    return dict(basis=matrices[j].tolist(),shift=shifts[j].tolist(),origin=origin.tolist(),params=trials[j].tolist(),clearance=stats)
if __name__=='__main__':
    pb,mo,_=read3('After')
    cs=contact_map('After');out=read(cache/'FittedSolutions.json')if (cache/'FittedSolutions.json').is_file()else {}
    for r in read(ac/'R1/seat_jobs.json'):
        if r['id']in out:continue
        if not (cache/'Envelope'/(r['id']+'.npz')).exists():continue
        out[r['id']]=solve(r,mo,pb,cs)
        save(cache/'FittedSolutions.json',out)
