"""Inspect PBR channel consistency and report the distribution over visible texel classes only."""
from pathlib import Path
import numpy as np,json,pickle,cv2
tool=Path(__file__).resolve().parents[1]
wk=tool.parents[1]/'Work'/tool.name/'V5'
art=Path('F:/FPSGAMEData/ArtProduction')/tool.name
groups=pickle.load(open(wk/'uv.pkl','rb'))
names=list(groups[3])
allchecks={}
for i,key in enumerate("ABCD"):
 d=art/'V5/PBR'
 def read(k,version='V5'):
  img=cv2.imread(str(art/version/'PBR'/('T_OBS_'+key+'_'+k+'.png')),cv2.IMREAD_UNCHANGED)
  return img if img.ndim==2 else cv2.cvtColor(img,cv2.COLOR_BGR2RGB)
 info={}
 for p in sorted(d.glob('T_OBS_'+key+'_*.png')):
  a=cv2.imread(str(p),cv2.IMREAD_UNCHANGED)
  info[p.stem]=list(a.shape)+[str(a.dtype)]
 orm=read('ORM');f=read('Finish')
 ok=[np.array_equal(orm[:,:,j],read(k)) for j,k in enumerate(['AO','Roughness','Metallic'])]
 gl=read('NormalGL');dx=read('NormalDX')
 dx[:,:,1]=255-dx[:,:,1]
 old=read('Roughness','V4')
 ids=np.load(wk/f'bake{i}.npy',mmap_mode='r')[:,:,6].astype('u1')
 summary={}
 for num in np.unique(ids):
  if num==0:continue
  z=ids==num
  if z.sum()<50:continue
  def med(a):return round(float(np.median(a[z]))/255,3)
  summary[names[num-1]]=dict(roughnessV4=med(old),roughnessV5=med(orm[:,:,1]),coat_weight=med(f[:,:,0]),coat_roughness=med(f[:,:,1]),anisotropy=med(f[:,:,2]))
 allchecks[key]={'files':info,'orm_matches':all(ok),'normal_formats_match':bool(np.array_equal(dx,gl)),'medians':summary}
 print(key,len(info),all(ok),np.array_equal(dx,gl),all(t[:2]==[4096,4096] for t in info.values()))
(wk/'pbr.json').write_text(json.dumps(allchecks,ensure_ascii=False,indent=2),encoding='utf-8')
