"""Same body, bind pose and native animation samples. Count actual BVH triangle pairs, not nearby vertices."""
from pathlib import Path
from mathutils import Matrix,Vector,Quaternion
from mathutils.bvhtree import BVHTree
from collections import defaultdict
import numpy as np,os,sys,json
args=sys.argv[sys.argv.index('--')+1:];tag=args[0]
base=Path(os.environ['AF_BASE']);root=Path(os.environ['DN_WORK']);review=Path(os.environ['AF_REVIEW'])/tag
review.mkdir(exist_ok=True,parents=True)
def read(p):return json.loads(p.read_bytes())
rig=read(root/'Author/rig.json');bones=rig['bones'];names=[b['name']for b in bones]
def mat(x):
    return Matrix.LocRotScale(Vector(x[:3]),Quaternion([x[6],*x[3:6]]).normalized(),Vector(x[7:10]))
bind=[mat(b['tf']) for b in bones]
def transform(frame):
    pose=[]
    for i,b in enumerate(bones):
        M=mat(frame[i]);parent=b['parent']
        pose.append(pose[parent]@M if parent>=0 else M)
    return np.array([m@b.inverted() for m,b in zip(pose,bind)],dtype='f')[:,:3,:]
poses={'A':None}
contour='contour' in args
if contour:
    stored=Path('F:/FPSGAMEData/ArtReviews/Afternoon/20261227-Fit/poses.npz')
    if names!=[b['name'] for b in read(base/'Garments/R4/Author/rig.json')['bones']]:
        raise RuntimeError('Pose bone order differs')
    with np.load(stored) as frames:
        poses.update({k:frames[k] for k in frames.files})
    f=root/'Author/motion.json'
    if f.is_file():
        pack=read(f)
        if names!=pack['bones']:raise RuntimeError('Native pose binding')
        for name,clip in pack['clips'].items():
            for pct,row in clip['poses'].items():
                poses[name+pct]=np.array([mat(t)@b.inverted() for t,b in zip(row,bind)],dtype='f')[:,:3,:]
    # Shoulder clearance under a deterministic two-arm elevation, in addition to native clips.
    lift=[Matrix.Identity(4)for b in bind]
    for i,b in enumerate(bones):
        if b['name'] in ('upperarm_l','upperarm_r'):
            c=Matrix.Translation(bind[i].translation)
            lift[i]=c@Matrix.Rotation(-1.08 if b['name'].endswith('_l') else 1.08,4,'Y')@c.inverted()
        elif b['parent']>=0:lift[i]=lift[b['parent']]
    poses['RaiseRig']=np.array(lift,dtype='f')[:,:3,:]
    if 'quick' in args:poses={k:v for k,v in poses.items() if k in ('A','RaiseRig','Land9','RunStart25')}
    np.savez_compressed(review/'poses.npz',**{k:v for k,v in poses.items() if v is not None})
if 'motion' in args:
    jump=Path('F:/FPSGAMEData/ArtProduction/SourceAssets/Characters/PlayerJump3P20261209/Masters')
    for title,frame in [('RunStart',0),('RunStart',25),('FallLoop',6),('Land',9)]:
        d=read(jump/('A_Jump3P_Kaitlin_'+title+'.json'))
        poses[title+str(frame)]=transform([d['tracks'][b][frame]for b in names])
    dual=read(base.parent/'KukriDualIdleThirdPerson20261027/kaitlin-actions.json')
    for title,frame in [('Dual.Idle',0),('Dual.Whirlwind.Start',31)]:
        poses[title+str(frame)]=transform([dual['clips'][title]['frames'][frame][dual['names'].index(n)]for n in names])
    np.savez_compressed(review.parent/'poses.npz',**{k:v for k,v in poses.items() if v is not None})
def skin(v,w,trans):
    if trans is None:return v
    vs=np.column_stack([v,np.ones(len(v),dtype='f')])
    r=np.zeros_like(v)
    for ids,bs,weights in w:
        np.add.at(r,ids,np.einsum('ijk,ik->ij',trans[bs],vs[ids])*weights[:,None])
    return r
def tree(v,t):
    ids,tri=np.unique(t,return_inverse=True)
    return BVHTree.FromPolygons(v[ids].tolist(),tri.reshape(-1,3).tolist(),all_triangles=True)
def load(file,head=False):
    d=read(file);v=np.array(d['positions'],dtype='f')
    counts=[len(x) for x in d['weights']]
    w=np.array([row for part in d['weights'] for row in part],dtype='f')
    ww=[(np.repeat(np.arange(len(v)),counts),w[:,0].astype(int),w[:,1])]
    groups=defaultdict(list);cursor=0
    for label,c in d['sections']:
        key=label.removesuffix('_fold')
        if key.startswith('Scale_'):key='Scales'
        if key in ['Boot_l','Boot_r','Welt_l','Welt_r','Turned_boot_trim']:key='Boot'
        if key in ['Sleeve_l','Sleeve_r']:key='Sleeve'
        if key in ['Leg_l','Leg_r']:key='Leg'
        if key in ('WhiteDragon_Meshy','Gorget','Crown','Turned_indigo_facing'):key='Head'
        if key in ('Strap_front','Strap_back','Pack_strap') or (key=='Strap' and c>200):key='BagStrap'
        if contour:
            if key.startswith('Shell_mantle'):key='Pauldron'
            elif key in ('Shawl','Shawl_return'):key='Mantle'
            elif key.startswith('Turn_'):key='Cuff'
            elif key=='Sole_tread' or key.startswith('Boot_flange_'):key='Boot'
            elif key in ('Saddlebag_hide','Bag_flap_hide','Pouch_ear_hide'):key='Traveller_satchel'
            elif key.startswith('Boot_turn_'):key='Boot'
        groups[key].extend(d['triangles'][cursor:cursor+c]);cursor+=c
    return v,ww,{k:np.array(q)for k,q in groups.items()}
form=np.load(root/'Author/form.npz')
w=form['w'];formW=[(w['v'],w['b'],w['w'])]
body={name:np.vstack([form['t'][r[1]//3:r[1]//3+r[2]] for r in form['sec'] if r[0] in keys])
      for name,keys in [('Torso',[3,8,9,10,14]),('Arms',[0,1]),('Lower',[12,15,16]),('Feet',[4,11,13])]}
source=base/'Garments/R3' if tag=='Before' else root
groups=['Tunic','Coat','Leg','Mantle','Scarf','Sleeve','Head','BagStrap','Waist','Scales','Pauldron','Boat','Traveller_satchel','Boot','Cuff','Articulated_hands','Lapels','Belt_buckle','Tunic_trim']
pairs={'Tunic':['Coat','Leg','Mantle'],'Coat':['Leg','Mantle','Waist','BagStrap','Scales','Traveller_satchel','Boot','Sleeve'],
       'Sleeve':['Mantle','Scarf','Pauldron','Waist','BagStrap','Traveller_satchel','Scales'],
       'Scarf':['Mantle','Head','Coat','BagStrap'],'Mantle':['BagStrap','Boat','Head','Scales','Pauldron'],
       'Waist':['Scales','BagStrap','Leg','Tunic'],'Leg':['Boot','Traveller_satchel'],'Scales':['BagStrap','Pauldron'],
       'Torso':['Tunic','Coat','Mantle','Waist','Scales'],'Arms':['Sleeve','Mantle','Cuff'],'Lower':['Coat','Tunic','Leg','Boot'],
       'Feet':['Boot'],'Articulated_hands':['Sleeve','Cuff','Traveller_satchel'],'Head':['BagStrap','Scales'],'BagStrap':['Boat','Belt_buckle','Tunic']}
report={}
if contour:
    pairs['Arms']+=['Scales','Pauldron']
    pairs['Torso']+=['Pauldron']
    pairs['Lower']+=['Scales']
    pairs['Scales']+=['Traveller_satchel']
    pairs['Pauldron']=['BagStrap']
    if 'tide' in args:
        groups.append('Tide_reverse')
        pairs['Tide_reverse']=['Tunic','Leg','Boot','Traveller_satchel','Lower']
        pairs['Tunic']+=['Traveller_satchel','Boot']
for mode,head in [('Traveler','Hood'),('WhiteDragon','WhiteDragonHead')]:
    if contour and mode!='WhiteDragon':continue
    report[mode]={}
    head_root=source/'Hood' if (source/'Hood/Game/Hood.json').is_file() and head=='Hood' else base/'Heads/R2'
    suit=load(source/'Game'/(mode+'.json'));head=load(head_root/'Game'/(head+'.json'),True)
    if 'skin' in args:
        # Include the entire assembly in the occluder. Use the actual figure, not a
        # radial proxy. A seam overlap alone is not evidence that human skin is showing.
        import math
        all_triangles=np.vstack([np.vstack(list(suit[2].values())),np.vstack(list(head[2].values()))+len(suit[0])])
        coverage={}
        directions=[(math.sin(j*math.pi/4),math.cos(j*math.pi/4),0.)for j in range(8)]
        dirs=[Vector(u) for u in directions]
        points=np.unique(np.vstack(list(body.values())))
        rest=form['v'][points]
        for pose,tf in poses.items():
            verts=np.vstack([skin(v,w,tf) for v,w,sets in (suit,head)])
            under=skin(form['v'],formW,tf)[points]
            solid=BVHTree.FromPolygons(verts.tolist(),all_triangles.tolist(),all_triangles=True)
            # Combined condition: ray must leave both the clothing and the body.
            flesh=BVHTree.FromPolygons(skin(form['v'],formW,tf).tolist(),form['t'].tolist(),all_triangles=True)
            leaks=[];exits=[]
            for i,p in enumerate(under):
                q=Vector(p)
                for direction in dirs:
                    if solid.ray_cast(q,direction)[0] is None and flesh.ray_cast(q+direction*.001,direction)[0] is None:
                        leaks.append(int(points[i]));exits.append(list(direction));break
            coverage[pose]=dict(count=len(leaks),points=leaks)
            if contour:
                coverage[pose]['directions']=exits
                coverage[pose]['by_zone']={k:len(np.intersect1d(leaks,index))for k,index in body.items()}
            print(mode,pose,'exposed',len(leaks),'of',len(points),flush=True)
            (review/(mode+'_coverage.json')).write_text(json.dumps(coverage,indent=2))
        if not contour:continue
    for pose,tf in poses.items():
        graphs={};original={}
        for v,ww,groupset in [suit,head,(form['v'],formW,body)]:
            live=skin(v,ww,tf)
            for label,tri in groupset.items():
                if label not in groups and label not in body:continue
                graphs[label]=tree(live,tri);original[label]=(v,tri)
        coll={}
        for label,other in pairs.items():
            for b in other:
                if label not in graphs or b not in graphs:continue
                hits=graphs[label].overlap(graphs[b])
                if not hits:continue
                v,t=original[label];centres=v[t[np.unique([q[0]for q in hits])]].mean(axis=1)
                v2,t2=original[b];other_xyz=v2[t2[np.unique([q[1]for q in hits])]].mean(axis=1)
                coll[label+'-'+b]=[len(hits),centres.min(0).round(1).tolist(),centres.max(0).round(1).tolist(),
                             other_xyz.min(0).round(1).tolist(),other_xyz.max(0).round(1).tolist()]
        report[mode][pose]=coll
        print(mode,pose,{k:v[0]for k,v in coll.items()},flush=True)
        (review/'hits.json').write_text(json.dumps(report,indent=2))
