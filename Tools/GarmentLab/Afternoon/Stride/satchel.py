"""Select the smallest relocation of the complete rigid case that clears the skirt and the moving sleeve."""
import os,sys,json,itertools
from pathlib import Path
from mathutils.bvhtree import BVHTree
sys.path.insert(0,str(Path(__file__).parent))
from cage import *
from collections import defaultdict
args=sys.argv[sys.argv.index('--')+1:]
review=Path(os.environ['AF_REVIEW'])
archive=np.load(a/'Tracks'/(args[0]+'.npz'))
mesh=json.loads((root/'Game/WhiteDragon.json').read_bytes())
groups=defaultdict(list);i=0
for k,n in mesh['sections']:
    label=None
    if k.startswith(('Coat','Tide_reverse','Scale_haunch','Scale_skirt','Hip_pocket','Pocket_flap','Waist','Tunic')):label='skirts'
    if k.startswith(('Turn_l','Turn_r','Sleeve_l','Sleeve_r')):label='arm'
    if k.startswith(('Articulated_hands','Dorsal_lame')):label='hand'
    if k in ('Saddlebag_hide','Bag_flap_hide','Pouch_ear_hide'):label='bag'
    if label:groups[label].extend(mesh['triangles'][i:i+n])
    i+=n
v=np.asarray(mesh['positions'],'f')
def read(k):
    ids,t=np.unique(np.array(groups[k]),return_inverse=True)
    t=t.reshape(-1,3)
    if k!='bag':
        lo=68 if k in ('arm','hand') else 64
        keep=(v[ids[t],0].max(1)>6.)&(v[ids[t],2].min(1)<(112. if k=='arm' else 104.))&(v[ids[t],2].max(1)>lo)
        ids,tri=np.unique(ids[t[keep]],return_inverse=True)
        t=tri.reshape(-1,3)
    w=[mesh['weights'][i]for i in ids]
    idx=np.unique([b for r in w for b,_ in r]).astype(int)
    dense=np.zeros([len(ids),len(idx)],'f')
    for i,row in enumerate(w):
        for j,val in row:dense[i,np.searchsorted(idx,j)]=val
    mat=(dense[:,:,None]*np.c_[v[ids],np.ones(len(ids),'f')][:,None,:]).reshape(len(ids),-1)
    return mat,idx,t.tolist(),dense[0],v[ids]
def tree(part,T):
    m,j,F,_,_=part
    p=m@T[j].transpose(0,2,1).reshape(-1,3)
    return BVHTree.FromPolygons(p.tolist(),F,all_triangles=True)
C=read('skirts');A=read('arm');H=read('hand');_,idx,f,w,p=read('bag')
cfg=json.loads((a/'binding.json').read_bytes())
assert set(idx)==set([names.index('thigh_l'),names.index('pelvis')])
prior_offset=np.array(cfg.get('bag_xyz',[.79*cfg['shift'],.61*cfg['shift'],0.]))
pivot=np.array([27.74,11.28,84.44])
def turn(angle):
    r=np.radians(angle);c=np.cos(r);s=np.sin(r)
    return np.array([[c,-s,0],[s,c,0],[0,0,1]])
Q=(p-prior_offset-pivot)@turn(cfg.get('yaw',0))
tests=[]
seams=np.load(review.parent/'20261227-Tide-R9/Coverage/poses.npz')
for title in archive.files+['anchor']:
    T=archive[title] if title!='anchor' else np.stack([seams[key]for key in seams.files])
    selected=np.unique(np.linspace(0,len(T)-1,min(11,len(T))).astype(int)) if title!='anchor' else np.arange(len(T))
    if 'dense' in args and title!='anchor':selected=np.arange(0,len(T),6)
    if 'near' in args and title!='anchor':selected=np.arange(0,len(T),8)
    for fi in selected:
        m=T[fi]
        tests.append((title,int(fi),tree(C,m),tree(A,m),tree(H,m),m[names.index('pelvis')],m[names.index('thigh_l')]))
def score(vec,carry,yaw=0.):
    delta=np.array(vec);moved=Q@turn(yaw).T+pivot+delta
    result=[0,0,0,0,0,0,0,0]
    for title,i,coat,arm,hand,M,N in tests:
        R=(1.-carry)*M+carry*N
        bag=BVHTree.FromPolygons((moved@R[:,:3].T+R[:,3]).tolist(),f,all_triangles=True)
        c=len(coat.overlap(bag));h=len(arm.overlap(bag));g=len(hand.overlap(bag))
        result[0]+=c;result[1]+=h;result[2]+=int(c>0);result[3]+=int(h>0)
        if title=='anchor':result[4]+=c+h+g
        result[5]+=g
        result[7]+=int(g>0)
        if title in ('Death','CrouchDeath','Knockdown','StandUp'):result[6]+=g
    c,h,n,l,critical,hands,collapse,touched=result
    penalty=8.*c+h+140*n+28*l+92.*np.linalg.norm(delta)+96*abs(carry-.844)+20*critical+7*abs(yaw)+2.1*hands+3.18*collapse
    if 'dense' in args:
        penalty=2*c+h+145*n+38*l+192*np.linalg.norm(delta)+11*critical+20*abs(yaw)+2.1*hands+2*collapse
        if 'old' in globals():penalty+=6*max(0,hands-old['counts'][5])+4*max(0,h-old['counts'][1])
    if 'near' in args:
        penalty=c+180*n+170*np.linalg.norm(delta)+14*abs(yaw)+.45*h+hands+2*collapse+10*critical
        if 'old' in globals():
            baseline=old['counts']
            penalty+=sum(max(0,result[j]-baseline[j])*k for j,k in ((1,8),(3,930),(5,8),(7,1250),(6,9)))
    # Do not cure wrist contact by floating the case away from the hip.
    if delta[0]>1.65 or abs(yaw)>27:penalty+=1.e6
    return dict(cost=float(penalty),bag_xyz=vec,carry=carry,yaw=yaw,counts=result)
base=score(prior_offset.tolist(),cfg.get('carry',.844),cfg.get('yaw',0.));old=score([0.,0.,0.],.844)
print('Starting',base,old,flush=True)
results=[base,old]
if 'near' in args:
    for x,y,z,a0 in itertools.product([-.15,.28,.8],[-.56,.35,1.12],[-1.5,-.35,.68],[-10.,0.,8.]):
        results.append(score([x,y,z],.844,a0))
    for item in sorted(results,key=lambda r:r['cost'])[:6]:
        for carry in (.79,.815,.874,.916):
            results.append(score(item['bag_xyz'],carry,item['yaw']))
    best=min(results,key=lambda r:r['cost'])
    (review/'near.json').write_text(json.dumps(results,indent=1))
    print('Pick',best,flush=True)
    sys.exit(0)
if 'dense' in args:
    for x,y,z,yaw,carry in itertools.product((.65,1.28),(.23,-2.05,-7.7),(-1.95,1.47),(-24.,0.),(.8,.9)):
        results.append(score([x,y,z],carry,yaw))
    for x,y,z in ((0,0,-.45),(.34,.13,-1.),(.12,-.84,-.5),(.52,.21,-1.42),(.42,.36,.94),(.65,0.,0.)):
        for tilt in (0,-7):results.append(score([x,y,z],.844,tilt))
    best=min(results,key=lambda r:r['cost'])
    cfg.update({k:best[k]for k in ('bag_xyz','carry','yaw')})
    (a/'clearance.json').write_text(json.dumps(cfg,indent=2))
    (review/'bag_dense.json').write_text(json.dumps(results,indent=1))
    print('Pick',best,flush=True)
    sys.exit(0)
for x,y,z,rot in itertools.product([.48,1.57],[1.48,.38,-1.78,-4.33,-7.7],[.9,-2.4,-4.8],[0,-14,-25,16]):
    results.append(score([x,y,z],.844,rot))
for best in sorted(results,key=lambda r:r['cost'])[:18]:
    for t in (.68,.74,.795,.905,.965,1.):results.append(score(best['bag_xyz'],t,best['yaw']))
for step in (1.13,.56,.26):
    for member in sorted(results,key=lambda r:r['cost'])[:4]:
        pos=member['bag_xyz']
        for j,sg in itertools.product(range(5),(-1,1)):
            param=np.array([*pos,member['carry'],member['yaw']],dtype=float)
            param[j]+=sg*step*[1.,1.,1.,.048,5.7][j]
            if np.all(param>=(-1.,-8.8,-4.9,.63,-27)) and np.all(param<=(1.65,2.8,1.85,1.,23)):
                results.append(score(param[:3].tolist(),float(param[3]),float(param[4])))
best=min(results,key=lambda r:r['cost'])
cfg.update({k:best[k]for k in ('bag_xyz','carry','yaw')})
(a/'with_bag.json').write_text(json.dumps(cfg,indent=2))
(review/('bag_motion_'+args[0]+'.json')).write_text(json.dumps(dict(poses=[list(t[:2]) for t in tests],options=results),indent=1))
print('Pick',best)
