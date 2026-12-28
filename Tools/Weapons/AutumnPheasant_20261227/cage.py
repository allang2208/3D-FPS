import bpy,bmesh,sys,pickle,json
import numpy as np
from pathlib import Path
from collections import defaultdict
here=Path(__file__).resolve().parent
work=here.parents[2]/'Work'/here.name/'R3'
seat='--seat' in sys.argv
P=pickle.load((work/('seated.pkl' if seat else 'parts.pkl')).open('rb'))
bpy.ops.wm.read_factory_settings(use_empty=True)
scene=bpy.context.scene
assets=bpy.data.collections.new("01  /  AUTUMN PHEASANT")
scene.collection.children.link(assets)
groups=defaultdict(list)
for p in P:groups[(p['name'],p['bone'],p['sheet'])].append(p)
report={};bake=defaultdict(list)
for (name,bone,sh),parts in groups.items():
    vs=[];fs=[];uv=[];tags=[]
    for p in parts:
        fs.extend(p['f']+len(vs));vs.extend(p['v']);uv.extend(p['uv']);tags.extend([p['mat']]*len(p['f']))
    geo=bpy.data.meshes.new(name)
    pos=np.array(vs)
    geo.from_pydata(((pos-[500,0,0])*.001).tolist(),[],np.asarray(fs).tolist())
    geo.update()
    tex=geo.uv_layers.new(name='UV0')
    tex.data.foreach_set("uv",np.array(uv,np.float32).ravel())
    geo.polygons.foreach_set('use_smooth',np.ones(len(fs),dtype=bool))
    obj=bpy.data.objects.new(name,geo);assets.objects.link(obj)
    obj["joint"]=bone;obj["sheet"]=int(sh)
    at=geo.attributes.new(name="FinishID",type='INT',domain='FACE')
    at.data.foreach_set('value',np.array(tags,np.int32))
    bm=bmesh.new();bm.from_mesh(geo)
    # Hard split on flat end faces, not on a longitudinal crown.
    non=sum(not e.is_manifold for e in bm.edges)
    zero=sum(f.calc_area()<1.e-16 for f in bm.faces)
    for e in bm.edges:
        if e.is_manifold and e.calc_face_angle() > 1.26:e.smooth=False
    bm.to_mesh(geo);bm.free();geo.update()
    geo.calc_tangents(uvmap="UV0")
    def extract(domain,key,dim,dtype=np.float32):
        result=np.empty((len(domain),dim),dtype)
        domain.foreach_get(key,result.ravel());return result
    idx=extract(geo.loops,'vertex_index',1,np.int32).reshape(-1,3)
    ns=extract(geo.loops,'normal',3).reshape(-1,3,3)
    uv=extract(geo.uv_layers.active.data,'uv',2).reshape(-1,3,2)
    pp=pos[idx].astype('f')
    bake[sh].append((pp,ns,uv,np.array(tags,np.int32)))
    report[obj.name]=dict(triangles=len(fs),non_manifold=non,degenerate=zero,bone=bone)
for sh,blocks in ([] if seat else bake.items()):
    np.savez(work/f'bake{sh}.npz',**{k:np.concatenate(a,axis=0) for k,a in zip(['p','n','uv','mat'],zip(*blocks))})
(work/'geometry.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8')
print('triangles, non-manifold, zero',sum(r['triangles'] for r in report.values()),sum(r['non_manifold'] for r in report.values()),sum(r['degenerate'] for r in report.values()))
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(work/'Form.blend'))
