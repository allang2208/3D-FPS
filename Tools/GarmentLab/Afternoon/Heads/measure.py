"""Kaitlin head envelope, profile crown, face aperture and actual scarf overlap in engine cm."""
import sys,os,json,numpy as np,shutil
from pathlib import Path
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parents[1]/'Wardrobe20261226'))
from metrics import key,unpack,meta,table,disk,sha,save
out=Path(os.environ['DN_WORK'])
for part in ['Author','Game','Logs','Pattern','Maps','Source']:(out/part).mkdir(exist_ok=True,parents=True)
old=out.parents[1]/'Garments/R3/Author'
R=json.loads((old/'rig.json').read_bytes())
skin=table('player_body')['body_variants']['kaitlin'];ref=skin['heads'][skin['default_head']]['mesh']
h=key(ref);info=meta(h)
if sha(disk(ref))!=info['sha256'] or R['driver']!=skin['body_mesh'] or sha(disk(R['driver']))!=R['source']['sha256']:
    raise RuntimeError('Kaitlin fitting surface has changed. Capture the revised body first.')
bones,layer=unpack(h,True)
shutil.copy2(old/'rig.json',out/'Author/rig.json')
n=layer['sec'][0][4];p=layer['v'][:n];tri=layer['t'][:layer['sec'][0][2]]
# The regular MetaHuman face carries hundreds of expression bones. Collapse every
# facial subtree to its native skull parent, retaining only axial neck motion.
chain=['spine_05','neck_01','neck_02','head']
driver=[]
for i in range(len(bones)):
    j=i
    while j>0 and bones[j]['name'] not in chain:j=bones[j]['parent']
    driver.append(chain.index(bones[j]['name']) if j>0 else 0)
weights=np.zeros((n,len(chain)),dtype='f')
w=layer['w'];w=w[w['v']<n];np.add.at(weights,(w['v'],np.asarray(driver)[w['b']]),w['w'])
scarf=np.load(old/'tailored.npz')['Scarf'].copy()
scarf[:,:,1]+=np.maximum(scarf[:,:,1],0)*.15
np.savez_compressed(out/'Author/form.npz',v=p,t=tri,n=layer['normal'][:n],w=weights,scarf=scarf)
mid=float((p[:,2].max()+p[p[:,1]>9,2].min())*.5)
# Shape the visor to the facial envelope. The glass replaces, not overlays, the face.
z=round(float(p[:,2].max()-11.22),2);rim=round(float(p[:,1].max()-.30),2)
hw=round(float(np.percentile(abs(p[p[:,2]>147,0]),99.5))+.64,2)
rh=11.05
rw=max(8.1,min(hw,8.65))
# station = forward distance, width, height, height of centre. The first three
# rows turn up at the brow; the back of the crown tapers to a hidden dart cap.
crown=[[rim+1.75,rw+1.45,rh+1.95,z-.14],[rim+.25,rw+1.82,rh+2.17,z],
       [10.2,11.07,13.54,z+.08],[7.1,11.74,13.96,z-.12],
       [3.2,12.08,14.37,z-.57],[-1,11.65,14.66,z-.81],[-4.2,11.32,14.29,z-1.02],
       [-7.1,10.79,13.07,z-1.35],[-9.6,9.61,11.57,z-1.6],[-11.32,7.48,8.68,z-1.67],
       [-12.56,5.12,5.81,z-1.72],[-13.45,2.85,3.16,z-1.72]]
tube=[]
for t,rx,ry,cy in [(150.2,10.2,11.,1.2),(147.92,10.49,10.42,.87),(145.5,9.08,9.96,.58),
                    (143.4,8.13,8.79,.06),(141.6,7.49,8.19,-.21),(139.5,6.6,7.12,-.56),(137.1,6.3,6.67,-.94)]:
    tube.append([t,rx,ry,cy])
forms={}
for name,stations,count,mat,ease in [('Crown',crown,8,'Wool',1.028),('Gorget',tube,6,'Twill',1.018)]:
    b,x,y,centre=np.array(stations).T
    r=(3*(x+y)-np.sqrt((3*x+y)*(x+3*y)))/2
    h=np.r_[0,np.cumsum(np.hypot(np.diff(b),np.diff(r)))]
    forms[name]=dict(stations=stations,drop=h.tolist(),outer=r.tolist(),panels=count,mat=mat,ease=ease,gap=0.)
save(out/'Pattern/forms.json',forms)
save(out/'Author/measure.json',dict(source=info,garment='Garments/R3',neck_bones=chain,visor=[rw,rh,rim,z],chin_scarf=scarf[0,0].tolist(),nape_scarf=scarf[0,len(scarf[0])//2].tolist(),frame='cm +Y forward Z up'))
print('Rim radii, seat, height',rw,rh,rim,z,'head-envelope',len(p),'scarf',scarf.shape)
