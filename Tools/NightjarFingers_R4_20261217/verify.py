from pathlib import Path
import numpy as np,json,time,sys
from mathutils.bvhtree import BVHTree as BV
tool=Path(__file__).resolve().parent;work=tool.parents[1]/'Work'/tool.name
c=np.load(work/'contacts.npz')
w=c['w'];labels=c['labels'].tolist();faces=c['tri']
left=w[:,[i for i,s in enumerate(labels) if s.endswith('_l')]].sum(1)>.5
T=[faces[left[faces[:,0]]],faces[~left[faces[:,0]]]]
def mk(p,t):return BV.FromPolygons(p.tolist(),t.tolist(),all_triangles=True)
def prop(key,m=np.eye(4)):
    x=c[key];return mk(x@m[:3,:3].T+m[:3,3],np.arange(len(x)).reshape(-1,3))
def groups(side):
    keys=['thumb','index','middle','ring','pinky','hand','lowerarm']
    ix=w[T[side]].mean(1).argmax(1)
    return np.array([next((j+1 for j,k in enumerate(keys) if labels[i].startswith(k)),0) for i in ix])
gn=[groups(i) for i in [0,1]]
def mark(hits,side):
    if not hits:return [0]*8
    return np.bincount(gn[side][np.array(hits)[:,0]],minlength=8).tolist()
def selfhits(tree,side):
    h=np.array([(a,b) for a,b in tree.overlap(tree) if a<b],dtype=int)
    if not len(h):return []
    a,b=T[side][h[:,0]],T[side][h[:,1]]
    h=h[~(a[:,:,None]==b[:,None,:]).any((1,2))]
    return np.vstack((h,h[:,::-1])).tolist()
grip=prop('grip');thumb=w[:,labels.index('thumb_03_l')]>.6
def calculate(p,mag,slide):
    trees=[mk(p,q) for q in T]
    row={}
    h=trees[0].overlap(trees[1]);row['hands']=mark(h,0)
    for side,label in enumerate(('l','r')):
        row[label+'_self']=mark(selfhits(trees[side],side),side)
        for title,mesh in [('gun',grip),('slide',slide),('mag',mag)]:
            row[label+'_'+title]=mark(trees[side].overlap(mesh),side)
    samples=[mag.find_nearest(v) for v in p[thumb].tolist()]
    row['tip_mm']=round(min(x[-1]for x in samples)*10,3)
    return row
from collections import defaultdict
import bpy
plan=json.loads((work/'Animation/Timeline.json').read_text(encoding='utf8'))
bpy.ops.wm.open_mainfile(filepath=str(work/'Animation/N9_V9_ActionLibrary_R4.blend'),load_ui=False)
sc=bpy.context.scene;obj=bpy.data.objects['V9_Hands_N9']
rig=bpy.data.objects['N9_V9'];source=work/'Animation'/'Poses'
times={r['name']:r['start'] for r in plan['segments']}
rest={k:np.linalg.inv(np.array(b.matrix_local)) for k,b in rig.data.bones.items()}
def prop_pose(name):
    return np.array(rig.pose.bones[name].matrix)@rest[name]
def sample(k,f):
    sc.frame_set(times[k]+int(f),subframe=float(f%1))
    bpy.context.view_layer.update()
    hand=obj.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
    p=np.empty((len(hand.vertices),3),'f')
    hand.vertices.foreach_get('co',p.ravel())
    return p,prop_pose('WPN_root'),prop_pose('WPN_SOCKET_Magazine'),prop_pose('WPN_Slide')
rows=[]
for k,start in times.items():
    windows=[]
    if k.startswith('inspect'):
        off=-20 if 'empty' in k else 0
        windows.append(('grip',np.arange(100+off,168+off,.5 if k in ('inspect','inspect_empty') else 2.)))
        if off:windows.append(('thumb',np.arange(294,356,.5 if k=='inspect_empty' else 1.)))
    elif k in ['idle','idle_empty','ads_in','ads_out','aim_idle']:
        if 'ads_' in k:frames=np.arange(0,13.5,.5)
        elif k=='aim_idle':frames=np.arange(0,91,4)
        else:frames=np.arange(0,1541,20)
        windows.append(('support',frames))
    for role,frames in windows:
        local=[]
        for f in frames:
            p,r,m,z=sample(k,f);X=np.linalg.inv(r);p=p@X[:3,:3].T+X[:3,3]
            side=int(role=='grip');t=mk(p,T[side])
            if role=='thumb':
                mesh=prop('xmaglrg' if 'xmaglrg'in k else 'xmag' if 'xmag'in k else 'mag',X@m)
                gap=min(mesh.find_nearest(x)[3] for x in p[thumb].tolist())*10
                stats={'thumb_mag':mark(t.overlap(mesh),0)[1],'thumb_self':mark(selfhits(t,0),0)[1],'tip_mm':round(gap,3)}
            elif role=='grip':
                h=mark(selfhits(t,1),1);g=mark(t.overlap(grip),1)
                stats={'index_self':h[2],'index_gun':g[2],'crossing':sum(h[2:6]),'frame':sum(g[2:6]),'slide':sum(mark(t.overlap(prop('slide',X@z)),1)[2:6])}
            else:
                stats={'other_hand':len(t.overlap(mk(p,T[1]))),'l_gun':len(t.overlap(grip)),'self':len(selfhits(t,0))}
            rows.append(dict(clip=k,f=float(f),role=role,**stats))
            local.append(stats)
        print(k,role,len(frames),{key:max(z[key] for z in local) for key in local[0]},flush=True)
(work/'verified.json').write_text(json.dumps(rows,indent=1))
