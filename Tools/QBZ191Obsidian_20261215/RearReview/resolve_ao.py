"""Resolve the new ray bake against the original V5 authoring layers. Only samples affected
by the removed ornament get new AO. Keep all other surfaces, all UVs and other sets intact."""
from pathlib import Path
import numpy as np,json,cv2,shutil,hashlib
t=Path(__file__).resolve().parent;root=t.parents[2]
w=root/'Work'/t.parent.name/'RearReview'
prod=Path('F:/FPSGAMEData/ArtProduction')/t.parent.name
v=prod/'V5/PBR';out=w/'PBR'
bake=np.load(w/'bake0.npy',mmap_mode='r')
old=np.load(w.parent/'V5/bake0.npy',mmap_mode='r')
used=bake[:,:,6]>0
region=used&(bake[:,:,0]>919)&(bake[:,:,0]<1019)&(bake[:,:,1]>286)&(bake[:,:,1]<352)&(bake[:,:,2]<0)
if not np.allclose(bake[region,:3],old[region,:3],atol=.002):raise RuntimeError('UV correspondence changed')
def blur(a):return cv2.GaussianBlur(a,(7,7),1.34)
def cavity(data):
 cov=np.float32(data[:,:,6]>0)
 return .135+.865*blur(data[:,:,7]*cov)/np.maximum(.001,blur(cov))
ao0=cavity(old);ao1=cavity(bake)
delta=np.where(region,np.maximum(0.,ao1-ao0),0)
hit=delta>0.0005
raw0=old[:,:,7];raw1=bake[:,:,7]
holes=(old[:,:,6]==0).astype('u1')
dist,lab=cv2.distanceTransformWithLabels(holes,cv2.DIST_L2,5,labelType=cv2.DIST_LABEL_PIXEL)
border=(holes>0)&(dist<=12)
near=np.flatnonzero(holes.ravel()==0)[lab[border]-1]
local=np.zeros_like(hit)
local[border]=hit.reshape(-1)[near]
copies=near[hit.reshape(-1)[near]]
def file(key):return 'T_OBS_A_'+key+'.png'
def publish(key,values):
 result=cv2.imread(str(v/file(key)),cv2.IMREAD_UNCHANGED)
 result[hit]=np.rint(values).clip(0,255).astype('u1')
 result[local]=result.reshape((-1,)+result.shape[2:])[copies]
 if not cv2.imwrite(str(out/file(key)),result,[cv2.IMWRITE_PNG_COMPRESSION,3]):raise RuntimeError(key)
# Preserve the reference noise, engraved marks and calibrated gloss. Lift just
# the two cavity weights from the original artist layers without changing grain.
for p in v.glob('T_OBS_A_*.png'):shutil.copyfile(p,out/p.name)
base=cv2.imread(str(v/file('BaseColor')),cv2.IMREAD_UNCHANGED)
gain=((.87+.13*raw1[hit])/(.87+.13*raw0[hit]))*((.85+.15*ao1[hit])/(.85+.15*ao0[hit]))
publish('BaseColor',base[hit]*gain[:,None])
orm=cv2.imread(str(v/file('ORM')),cv2.IMREAD_UNCHANGED)[hit].astype('f')
orm[:,2]+=255*delta[hit]
publish('AO',orm[:,2]);publish('ORM',orm)
info=json.loads((w/'repair.json').read_text(encoding='utf-8'))
info['updated']=[p.name for p in out.glob('*.png') if hashlib.sha256(p.read_bytes()).digest()!=hashlib.sha256((v/p.name).read_bytes()).digest()]
info['ao_texels']=int(hit.sum());info['bleed']=int(local.sum())
info['original_fbx']=hashlib.sha256((prod/'UE_20261216/Exports/SK_QBZ191_Obsidian_Manny.fbx').read_bytes()).hexdigest()
(w/'repair.json').write_text(json.dumps(info,ensure_ascii=False,indent=2),encoding='utf-8')
print(info)
