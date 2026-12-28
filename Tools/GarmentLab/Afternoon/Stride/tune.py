"""Pose-space line search on the actual sewn surfaces. Do not edit source animations or the figure."""
import os,sys,json,itertools,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
from cage import *
from mathutils.bvhtree import BVHTree
args=sys.argv[sys.argv.index('--')+1:];series=args[0]
review=Path(os.environ['AF_REVIEW'])
def faces(p,closed):
    q=np.arange(np.prod(p.shape[:2])).reshape(p.shape[:2])
    if closed:q=np.column_stack([q,q[:,0]])
    u=q[:-1,:-1];v=q[:-1,1:];d=q[1:,:-1];e=q[1:,1:]
    return np.stack([np.stack([u,v,e],2),np.stack([u,e,d],2)],2).reshape(-1,3)
def flat(q,w):
    p=q.reshape(-1,3)
    return (np.c_[p,np.ones(len(p),dtype='f')][:,None,:]*w.reshape(len(p),-1,1)).reshape(len(p),-1)
def tree(q,t):
    return BVHTree.FromPolygons(q.tolist(),t,all_triangles=True)
def bind_full(p,w):
    wt=w.reshape(-1,6,2);ids=np.unique(wt[:,:,0].astype(int))
    mat=np.zeros((len(wt),len(ids)),dtype='f')
    np.add.at(mat,(np.arange(len(wt))[:,None],np.searchsorted(ids,wt[:,:,0].astype(int))),wt[:,:,1])
    return flat(p,mat),ids
def each(part,T):
    q,i=part
    return q@T[i].transpose(0,2,1).reshape(-1,3)
leg,ids=bind_full(np.vstack([original['Leg_l'],original['Leg_r']]).astype('f'),np.vstack([original['Leg_l_w'],original['Leg_r_w']]))
t=faces(original['Leg_l'],True)
legF=np.vstack([t,t+len(leg)//2]).tolist()
doc=json.loads((prior/'Game'/'WhiteDragon.json').read_bytes());cursor=0
bag=[];boots=[]
for k,n in doc['sections']:
    if k in ('Saddlebag_hide','Bag_flap_hide','Pouch_ear_hide'):bag.extend(doc['triangles'][cursor:cursor+n])
    if k in ('Boot_l','Boot_r','Boot_turn_l','Boot_turn_r'):boots.extend(doc['triangles'][cursor:cursor+n])
    cursor+=n
vs,bagF=np.unique(bag,return_inverse=True);bagF=bagF.reshape(-1,3).tolist()
bagP=np.array(doc['positions'],dtype='f')[vs]
bagB=np.unique([b for k in vs for b,w in doc['weights'][k]])
bagW=np.zeros(len(bones),dtype='f')
for b,val in doc['weights'][vs[0]]:bagW[np.where(bones==b)[0][0]]=val
ix,facesB=np.unique(boots,return_inverse=True)
foot_data=np.zeros((len(ix),8,2),'f')
for i,k in enumerate(ix):
    r=doc['weights'][k];foot_data[i,:len(r)]=r
foot_ids=np.unique(foot_data[:,:,0].astype(int))
weights=np.zeros((len(ix),len(foot_ids)),dtype='f')
np.add.at(weights,(np.arange(len(ix))[:,None],np.searchsorted(foot_ids,foot_data[:,:,0].astype(int))),foot_data[:,:,1])
footM=flat(np.asarray(doc['positions'],'f')[ix],weights)
facesB=facesB.reshape(-1,3).tolist()
del doc
first='Tunic';second='Coat'
ta=surface(first);tb=surface(second)
# Start above the sash so the layer under it and below the clasp are both included.
i0=24;j0=31
f1=faces(ta[0][i0:],True).tolist()
f2=faces(tb[0][j0:],False).tolist()
f3=faces(tb[0][55:],False).tolist()
def sample_frames():
    all_tracks=np.load(a/'Tracks'/(series+'.npz'))
    chosen=[]
    if series=='preset':
        for name,seq in all_tracks.items():
            if name in ('Death','CrouchDeath','Spin'):indices=np.arange(len(seq))
            elif name=='JumpRunStart':indices=[0,6,10,16,22,25,31,39,50,62]
            elif name=='JumpFallLoop':indices=[6,71]
            elif name=='JumpLand':indices=[0,6,9,18,36]
            elif name=='Dual.Idle':indices=[0,80,159]
            else:indices=[0,5,10,17,25,31,42,55,60]
            chosen.extend((name,int(j),seq[j]) for j in indices)
    else:
        base=json.loads((review/'R9/contacts.json').read_bytes())
        if 'hem' in args:
            if 'broad' in args:
                for name,n in [('CrouchDeath',10),('Death',12),('Knockdown',14),('SlideIn',36),('StandUp',14)]:
                    seq=all_tracks[name]
                    chosen.extend((name,int(i),seq[i])for i in np.linspace(0,len(seq)-1,n).astype(int))
            for folder in ('Cross','R9'):
                job=json.loads((review/folder/'contacts.json').read_bytes())
                for name,seq in job['clips'].items():
                    if name not in ('SlideIn','StandUp','CrouchWalk','Death','CrouchDeath','Knockdown','Dual.Whirlwind.Start','JumpRunStart'):continue
                    values=np.array(seq['contacts'])
                    errors=values[:,2]+values[:,12]
                    ixs=np.argsort(-errors)
                    picked=[]
                    for j in ixs:
                        if errors[j]==0 or len(picked)>=4:break
                        n=seq['ids'][j]
                        if any(abs(n-i)<len(errors)*.046 for i in picked):continue
                        picked.append(n)
                    T=all_tracks[name]
                    chosen.extend((name,n,T[n])for n in picked)
            with np.load(review.parent/'20261227-Tide-R9/Coverage/poses.npz')as cache:
                for name in ('Death46','Death100','RunStart0','RunStart25','Land9','Dual.Whirlwind.Start31'):
                    chosen.append((name,-1,cache[name]))
            return chosen
        for name,seq in all_tracks.items():
            values=np.array(base['clips'][name]['contacts']);idx=set([0,len(seq)//3,2*len(seq)//3,len(seq)-1])
            for k in (0,1,2,5,8,12):
                j=int(values[:,k].argmax())
                if values[j,k]>0:idx.add(j)
            chosen.extend((name,int(j),seq[j])for j in sorted(idx))
    return chosen
pick=sample_frames()
motions=np.stack([v[bones].transpose(0,2,1).reshape(-1,3) for k,i,v in pick])
legs=[tree(each((leg,ids),T),legF)for name,i,T in pick]
shoes=[tree(each((footM,foot_ids),T),facesB)for name,i,T in pick]
print('Using',len(pick),'frames',flush=True)
if 'hem' in args:
    runpy_path=Path(__file__).with_name('hind.py')
    import runpy
    runpy.run_path(str(runpy_path),init_globals=dict(globals()))
    sys.exit(0)
candidates=[]
def grade(params,charts=False):
    inner,wi=controls(ta,first,params);outer,wo=controls(tb,second,params)
    lining=outer[55:]-.139*unit(np.cross(np.gradient(outer,axis=1),np.gradient(outer,axis=0)))[55:]
    q1=flat(inner[i0:],wi[i0:]);q2=flat(outer[j0:],wo[j0:]);q3=flat(lining,wo[55:])
    bag=flat(bagP+np.array([params.get('shift',0.)*.79,params.get('shift',0.)*.61,0],dtype='f'),np.tile(bagW,(len(bagP),1)))
    data=[]
    for i,T in enumerate(motions):
        A=tree(q1@T,f1);B=tree(q2@T,f2);C=tree(q3@T,f3);D=tree(bag@T,bagF)
        L=legs[i]
        data.append([len(a.overlap(b))for a,b in [(A,B),(A,L),(B,L),(A,C),(L,C),(B,D),(C,D),(A,D),(B,shoes[i])]])
    counts=np.array(data)
    importance=np.array([1.,1.7,2.,1.,1.45,1.5,1.5,1.5,2.2])
    score=round(float((counts.sum(0)+1.72*counts.max(0)+(counts>0).sum(0)*8)@importance),2)
    entry=dict(score=score,params=params,pairs=counts.sum(0).tolist(),max=counts.max(0).tolist())
    candidates.append(entry)
    if charts:
        print(entry,flush=True)
    return entry
grade({'legacy':True},True)
def sweep(start,axis):
    options=[grade(start)]
    for sample in axis:options.append(grade(dict(start,**sample)))
    best=min(options,key=lambda e:e['score'])
    print('Best',best,flush=True)
    return best['params']
def options(keys,rows):return [dict(zip(keys,row))for row in rows]
base=json.loads((a/'chosen_preset.json').read_bytes()) if series=='all' else {'shift':1.04}
if len(args)>1 and args[1]=='read':base=json.loads((a/'setup.json').read_bytes())
grade(base,True)
base=sweep(base,options(('tail_carry','back_support','tail_run'),itertools.product([.18,.35,.55,.77,.946],[0.,.45,1.],[14.,26.])))
base=sweep(base,options(('drape','tail_length'),itertools.product([-.72,0.,1.18,2.4],[0.,1.88,3.56])))
base=sweep(base,options(('start','span'),itertools.product([99.,102.,105.],[19.,24.,30.,36.])))
base=sweep(base,options(('split','front_lift'),itertools.product([4.,8.,13.],[0.,.012,.03])))
base=sweep(base,options(('yoke','seat'),itertools.product([.28,1.3,2.18],[.0,.96,1.74])))
base=sweep(base,options(('bias','seat_split','vent'),itertools.product([0.,.14,.28],[.12,.52,.89],[0.,2.1,4.4])))
base=sweep(base,options(('knee','split_tail'),itertools.product([-.29,-.12,0.,.06,.155],[0.,.67])))
base=sweep(base,options(('rise','lift'),[(0,0),(1.,0.),(1.85,.51),(2.53,.87),(3.31,.6),(1.22,-.83),(.0,-.83)]))
base=sweep(base,options(('stand','ease'),[(0.,0.),(.42,.29),(.6,0.),(1.0,.12),(1.2,.43)]))
base=sweep(base,options(('shift',),[(x,)for x in [.0,.48,.8,1.04,1.38,1.71,2.]]))
base=sweep(base,options(('front_width','tow'),itertools.product([.83,2.33,5.,8.],[0.,.04,.096])))
base=sweep(base,options(('back_width','rear_tow'),itertools.product([.85,2.33,5.,8.],[0.,.03,.078])))
base=sweep(base,options(('bow','rear_bow','notch'),[(.22,.73,.0),(.62,1.28,0.),(.91,1.61,.65),(.18,1.61,.28),(.74,.31,.41)]))
base=sweep(base,options(('rise','knee','split_tail'),itertools.product([1.9,3.25],[-.25,-.43],[0,.46])))
grade(base,True)
(a/('chosen_'+series+'.json')).write_text(json.dumps(base,indent=2))
(review/('tune_'+series+'.json')).write_text(json.dumps(dict(frames=[(n,i)for n,i,_ in pick],candidates=candidates),indent=1))
