"""Measure just the active shell relative to its own attachment. Exclude parked duplicate and other submeshes."""
from transfer import *
import playback
from contacts6 import grids
from scipy.ndimage import map_coordinates
c=Clip('inspect')
v,groups,palette=playback.buffers(playback.ASSETS[4],c.names)
q=c.sample([0])[0]
skin=(palette(q)[v[:,11:14].astype('i')]*v[:,8:11,None,None]).sum(1)
p=mv(skin[:,:3,:3],v[:,:3])+skin[:,:3,3]
local=xform(p,inv(q[c.names.index('j_mag1')]))*S
indices=np.unique(next(tri for key,tri in groups if 'decho_mag_v0' in key))
active=local[indices];active=active[norm(active)<28]
length=float(np.ptp(active[:,2]))
record=json.loads((work/'Project/Prop.json').read_text(encoding='utf8'))
record['source_envelope']=np.ptp(active,axis=0).tolist()
record['source_axis_length']=length
record['relative_growth']=record['revised'][2]/record['original'][2]-1.
record['original_deficit']=1-record['original'][2]/length
record['body_sections']=[]
m=np.load(work/'inspect.npz')['m'][0];seat=inv(m[0])@m[3]
s,o,dx=grids[0]
for h in [2,4,6,8]:
    y=np.arange(-6.,4,.025)
    pt=np.column_stack([y*0,y,0*y+h])
    val=map_coordinates(s,((xform(pt,seat)-o)/dx).T,order=1,cval=7)
    use=y[val<0];record['body_sections'].append(dict(height=h,grip=[float(use.min()),float(use.max())],revised_center=-.74-h*.027))
print(record)
(work/'Project/Prop.json').write_text(json.dumps(record,indent=2))
