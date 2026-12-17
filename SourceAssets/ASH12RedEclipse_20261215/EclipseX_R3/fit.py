import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
from variants import *
import variants as v
def fix(o,fam,x,y,z):
 n=o.name[:2]
 if fam=='Optic' and n=='05' and z>-.016:
  # The original optic models have several different silhouettes. Accommodate the widest envelope.
  if x<.015:
   z=-.011+(z+.016)*.20
  elif x>.165 and z>-.006:z=-.006+(z+.006)*.15
  elif z>-.013 and abs(y)>.009:
   y=np.sign(y)*(.009+(abs(y)-.009)*.18)
  if .014<=x<=.17 and z>-.0044:z=-.0044+(z+.0044)*.1
 if fam=='Spur' and n in ('01','02') and x>.167 and z<-.122:
  z=-.122+.475*(z+.122)
 if fam=='Side' and n in ('02','03') and x>.178 and y>.019:
  y=.019+(y-.019)*.46
 if fam=='Pad' and n=='01' and x<-.132:
  if z>-.103:z=-.103+(z+.103)*.33
 if fam=='Pad' and n=='03' and x<-.14 and z>-.103:
  z=-.103+(z+.103)*.33
 if fam=='Pad' and n=='04' and o.name.startswith('04 '):
  if abs(y)<.034:y=np.sign(y)*(.02855+(abs(y)-.020)*.386)

 return [x,y,z]
def alt(fam,o):
 a=np.array([p.co for p in o.data.vertices])
 b=np.array([fix(o,fam,*xyz) for xyz in a])
 if fam=='Pad' and o.name.startswith('03 '):
  groups=edges(o)
  for g in (8,49,50):
   ii=groups[g][1];b[ii]=a[ii]
   b[ii,0]=np.maximum(-.139+(.001*(a[ii,0]+.139)),a[ii,0])
 if fam=='Pad' and o.name.startswith('01'):
  groups=edges(o)
  b[groups[7][1]]=a[groups[7][1]]
  b[groups[2][1],0]=-.138+.5231*(a[groups[2][1],0]+.311)/.6961
  b[groups[2][1],2]=a[groups[2][1],2]
  for g in (5,6,7):
   ii=groups[g][1];b[ii]=a[ii]
   b[ii,0]=np.maximum(-.138+.012*(a[ii,0]+.138),a[ii,0])
 if fam=='Cell' and o.name.startswith('01'):
  idx=edges(o)[2][1]
  b[idx,0]=.155+(.3851-.155)*(a[idx,0]+.311)/.6961
  b[idx,2]=-.073+.48*(a[idx,2]+.073)
 if abs(b-a).max()<1.e-7:return o
 ob=o.copy();ob.data=o.data.copy();ob.data.vertices.foreach_set('co',b.astype(np.float32).ravel());ob.data.update();ob.name=o.name+'.'+fam
 return ob
def adjust():
 opts=accessories()
 changes={'Optic':('05',),'Spur':('01','02'),'Pad':('01','03 ','04 '),'Side':('02','03b'),'Cell':('01',)}
 modset={f:[alt(f,o) if o.name.startswith(pref) else o for o in v.hero] for f,pref in changes.items()}
 res=test(opts,modset)
 (WORK/'fit.json').write_text(json.dumps(res,indent=1))
 return opts,modset
if __name__=='__main__':
 loadscene(str(WORK/'Packed.blend')) if 'packed' in sys.argv else loadscene()
 ops,m=adjust()
 from collections import Counter
 for k,group in [('rest','Pad'),('extended','Cell'),('eoth_holographic','Optic')]:
  other=geo_info(ops[k][0])[0]
  for o in m[group]:
   if not o.name.startswith(('01','03 ','05')):continue
   b,a,t,l,h=geo_info(o)
   cs=other.overlap(b)
   if not cs:continue
   groups=edges(o)
   rev={i:j for j,(_,idx) in enumerate(groups) for i in idx}
   for g,num in Counter(rev[t[j,0]] for i,j in cs).items():
    z=a[groups[g][1]]*1000
    print(k,o.name,g,num,z.min(0).round(2),z.max(0).round(2))
