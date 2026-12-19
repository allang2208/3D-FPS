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

for n,seq in [('inspect_xmaglrg_empty',[294,296,297,298]),('inspect_xmag_empty',[297,298])]:
 data=np.load(work/(n+'_fitcheck.npz'))
 for f in seq:
    ix=list(data['sample']).index(f)
    side=1 if f<200 else 0
    p=data['result'][ix]
    tree=mk(p,T[side]);m=data['mag'][ix];mg=prop('xmaglrg' if 'xmaglrg' in n else 'xmag',m)
    hits=np.array(tree.overlap(grip if side else mg))
    if not len(hits):continue
    h=hits[gn[side][hits[:,0]]==(5 if f==175 else 4 if f==151 else 1)]
    if not len(h):continue
    faces_i=T[side][h[:,0]]
    ids=w[faces_i].mean(1).argmax(1)
    pos=p[faces_i].mean(1)
    if not side:pos=(pos-m[:3,3])@m[:3,:3]
    print(n,f,{labels[j]:int(sum(ids==j))for j in set(ids)},pos.min(0).round(2),pos.max(0).round(2))
