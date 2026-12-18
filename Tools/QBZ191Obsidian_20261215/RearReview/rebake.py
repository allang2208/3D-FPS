"""V5.1 isolate the right rear mesh island from the V5 master and rebake atlas A."""
from pathlib import Path
import sys, pickle, json, numpy as np, trimesh, shutil, subprocess,hashlib
t=Path(__file__).resolve().parent
root=t.parents[2]
w=root/'Work'/t.parent.name/'RearReview'
prod=Path('F:/FPSGAMEData/ArtProduction')/t.parent.name
v=prod/'V5'
for d in ('Inputs','PBR','Parts','Blend','Exports','BaseBake'):(w/d).mkdir(exist_ok=True,parents=True)
data=pickle.load((v/'Inputs/uv.pkl').open('rb'))
obj=next(x for x in data[0] if x['label'].startswith('01 '))
points=obj['p'];f=obj['f']
m=trimesh.Trimesh(points,f,process=False)
islands=trimesh.graph.connected_components(m.edges_unique,nodes=np.arange(len(points)))
def match(indices):
 pt=points[indices]
 return (len(pt)==142 and np.allclose(pt.min(0),[948.58,312.25,-50.2],atol=.16) and np.allclose(pt.max(0),[991,323.75,-22],atol=.16))
(target,)=list(filter(match,islands))
skip=np.zeros(len(points),bool);skip[target]=True
rm=skip[f].any(1)
if not skip[f[rm]].all() or rm.sum()!=280:raise RuntimeError('Unexpected topology. Source has changed.')
new=np.cumsum(~skip)-1
obj['p']=points[~skip];obj['f']=new[f[~rm]].astype('i')
for key in ('uv','ch','mat','packed'):obj[key]=obj[key][~rm]
clean=trimesh.Trimesh(obj['p'],obj['f'],process=False)
assert clean.is_watertight and clean.is_winding_consistent
info=dict(object=obj['label'],removed_points=int(skip.sum()),removed_triangles=int(rm.sum()),remaining_body=len(obj['f']),total=sum(len(o['f']) for o in data[0]),uv_repacked=False)
print(info,flush=True)
with (w/'Inputs/uv.pkl').open('wb') as fh:pickle.dump(data,fh,protocol=4)
for p in (v/'Inputs').iterdir():
 if p.is_file() and p.name!='uv.pkl':shutil.copyfile(p,w/'Inputs'/p.name)
shutil.copyfile(w/'Inputs/uv.pkl',w/'uv.pkl')
shutil.copyfile(w.parent/'V5/occlusion.dll',w/'occlusion.dll')
for p in (v/'PBR').glob('*.png'):
 if not p.name.startswith('T_OBS_A_'):shutil.copyfile(p,w/'PBR'/p.name)
# Same bake pipeline and seed. Do not regenerate or repack UVs on unrelated surfaces.
for stage,script in [('V5','04a_rays'),('V4','04b_finish'),('V5','04b_finish')]:
 text=(t.parent/stage/(script+'.py')).read_text(encoding='utf-8-sig').replace("/'Work'/tool.name/'"+stage+"'", "/'Work'/tool.name/'RearReview'")
 if stage=='V4':text=text.replace("dst=wk/'PBR'","dst=wk/'BaseBake'")
 else:text=text.replace("src=Path('F:/FPSGAMEData/ArtProduction')/tool.name/'V4/PBR'","src=wk/'BaseBake'")
 args=[sys.executable,'-X','utf8','-c',"""import sys
from pathlib import Path
p=Path(sys.argv[1]); sys.argv=[str(p),'0']
exec(compile(sys.stdin.read(),str(p),'exec'),{'__file__':str(p),'__name__':'__main__'})""",str(t.parent/stage/(script+'.py'))]
 subprocess.run(args,check=True,input=text,encoding='utf8')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
info['updated']=[p.name for p in (w/'PBR').glob('*.png') if sha(p)!=sha(v/'PBR'/p.name)]
(w/'repair.json').write_text(json.dumps(info,ensure_ascii=False,indent=2),encoding='utf-8')
print('Done',info['updated'],flush=True)
