"""Face-level contact report for deformed hands, including all pairs of fingers."""
from pathlib import Path
import numpy as np,sys,struct,json,os
from mathutils.bvhtree import BVHTree
V=Path(__file__).resolve().parents[3]/'Work/ASH12RoseLine_Contact_20261216'
H=Path('F:/FPSGAMEData/ArtProduction/ASH12RoseLine_20261215/Hex_20261216/Preview/Work/ASH12RoseLine_Contact_20261216')
args=sys.argv[sys.argv.index('--')+1:]
name=args[0]
m=np.load(V/'mag.npz')
def tree(v,tri):return BVHTree.FromPolygons(v,tri,all_triangles=True)
mag=tree(m['v'],m['f'])
d=np.load(V/(name+'.npz'))
k=d['label']
tri=d['tri']
digits='itmrp'
frames=list(range(397))
if len(args)>1:frames=sorted({i for a in args[1:] for i in range(*(int(j)*2 for j in a.split('-')))})
faces=[tri[(k[tri]==j).all(1)] for j in range(1,6)]
rows={}
def check(i,v):
 out={}
 # v and magazine are both in component-local magazine space
 if (v.min(0)<[2.,10.,5.]).all() and (v.max(0)>[-2.,-3.5,-15.]).all():
  cut=tree(v,tri).overlap(mag)
  if cut:
   out['prop']=[len(cut),sorted(map(int,np.unique(k[tri[[l for l,r in cut]]])))]
   if i in (0,36,371):
    pts=v[tri[[q for q,w in cut]]].mean(1)
    print(i*.5,'prop',pts.min(0).round(2),pts.max(0).round(2))
 trees=[tree(v,t) for t in faces]
 for a in range(len(faces)):
  for b in range(a+1,len(faces)):
   cut=trees[a].overlap(trees[b])
   if cut:
    out[digits[a]+digits[b]]=len(cut)
    if i in (0,30,36,70,130,278,292,314,324):
     pts=v[faces[a][[q for q,w in cut]]].mean(1)
     print(i*.5,digits[a]+digits[b],pts.min(0).round(2),pts.max(0).round(2))
 if out:rows[i]=out
vv=d['v']
for i in frames:check(i,vv[i])
(V/'Records'/(name+'.json')).write_text(json.dumps(rows))
for field in sorted({j for a in rows.values() for j in a}):
 r=[i for i,a in rows.items() if field in a]
 parts=np.split(r,np.where(np.diff(r)>1)[0]+1)
 print(field,'samples',len(r),[(a[0]/2.,a[-1]/2.,rows[a[len(a)//2]][field]) for a in parts])
