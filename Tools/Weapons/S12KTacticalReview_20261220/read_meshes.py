"""S12K review. Read current render LOD0 without modifying the production project."""
from pathlib import Path
import sys,json
def paths():
    out={}
    for side in [1,2]:
        for tag,base,version in [('RL','RL01','R4'),('BL','BL01','R3'),('FL','FL01','R3')]:
            out[f'{tag}{side}']=f'/Game/Weapons/TacticalDevices20260913/{base}_{version}/Meshes/SM_{base}_SAIGA12K_{side}'
    out['angled']='/Game/Weapons/ResonanceGrip20260913/FourFingerR2/SM_R2_saiga12k_0_angled'
    for name in ['prism','canted','tactical_vertical','vertical']:
        out[name]='/Game/Weapons/Saiga12K/Detail20261018/Attachments/SM_Saiga12K_'+name
    out['body']='/Game/Weapons/Saiga12K/Detail20261018/SK_Saiga12K_Manny'
    return out
def prep(stage,work):
    import re,shutil,hashlib
    root=Path(__file__).resolve().parents[3]; data=stage/'Content'
    data.mkdir(parents=True,exist_ok=True)
    (stage/'ReadS12KReview.uproject').write_text(json.dumps({'FileVersion':3,'EngineAssociation':'5.8','Plugins':[{'Name':n,'Enabled':True} for n in ('PythonScriptPlugin','EditorScriptingUtilities','GeometryScripting')]}))
    pending=[s[6:] for s in paths().values()]
    copied={}
    while pending:
        item=pending.pop()
        if item in copied:continue
        f=root/'Content'/(item+'.uasset')
        if not f.is_file():
            if "/Game/"+item in paths().values():raise RuntimeError(item)
            continue
        if len(copied)>575:raise RuntimeError('Unexpected dependency count')
        copy=data/(item+'.uasset')
        copy.parent.mkdir(parents=True,exist_ok=True)
        if not copy.exists() or hashlib.sha256(copy.read_bytes()).digest()!=hashlib.sha256(f.read_bytes()).digest():shutil.copyfile(f,copy)
        copied[item]=hashlib.sha256(copy.read_bytes()).hexdigest()
        with copy.open('rb') as h:
            pending.extend(k.decode() for k in re.findall(rb'/Game/([A-Za-z0-9_/]+)',h.read(205000)) if not k.startswith(b'/'))
    (work/'input_hashes.json').write_text(json.dumps(copied,indent=2))
    print('Mesh and surface packages',len(copied),flush=True)
def dump():
    import unreal as u, array, os, gc
    work=Path(os.environ['S12KReview_REVIEW_DIR'])
    def read(tag,path):
        obj=u.load_asset(path)
        reader=u.GeometryScript_AssetUtils.copy_mesh_from_skeletal_mesh if tag=='body' else u.GeometryScript_AssetUtils.copy_mesh_from_static_mesh
        dm,status=reader(obj,u.DynamicMesh(),u.GeometryScriptCopyMeshFromAssetOptions(apply_build_settings=False),u.GeometryScriptMeshReadLOD(lod_type=u.GeometryScriptLODType.RENDER_DATA,lod_index=0))
        if status!=u.GeometryScriptOutcomePins.SUCCESS:raise RuntimeError(path)
        _,p,_=u.GeometryScript_MeshQueries.get_all_vertex_positions(dm,False)
        _,f,_=u.GeometryScript_MeshQueries.get_all_triangle_indices(dm,False)
        p=u.GeometryScript_List.convert_vector_list_to_array(p)
        f=u.GeometryScript_List.convert_triangle_list_to_array(f)
        with (work/(tag+'.bin')).open('wb') as fh:
            array.array('i',[len(p),len(f)*3]).tofile(fh)
            array.array('f',(a for v in p for a in (v.x*10.,v.y*10.,v.z*10.))).tofile(fh)
            array.array('i',(a for t in f for a in (t.x,t.y,t.z))).tofile(fh)
        u.log('S12KReview_READ '+tag+' '+str(len(f)))
        info=dict(path=path,triangles=len(f),vertices=len(p))
        if tag[0].isupper():
            c=u.StaticMeshComponent()
            c.set_static_mesh(obj)
            info['sockets']={}
            for key in ['Emitter','AimGuide']:
                if c.does_socket_exist(key):
                    q=c.get_socket_location(key)
                    info['sockets'][key]=[q.x*10,q.y*10,q.z*10]
        return info
    receipt={}
    for tag,path in paths().items():
        receipt[tag]=read(tag,path)
        gc.collect()
    (work/'render_inputs.json').write_text(json.dumps(receipt,indent=2))
    u.log('S12KReview_READ_DONE')
if '--stage' in sys.argv:prep(*map(Path,sys.argv[-2:]))
elif 'unreal' in sys.modules or not '--pack' in sys.argv:dump()
else:
    import numpy as np
    work=Path(sys.argv[-1])
    for name in paths():
        with (work/(name+'.bin')).open('rb') as h:
            n,k=np.fromfile(h,'<i4',2)
            v=np.fromfile(h,'<f4',n*3).reshape(-1,3).astype('d')
            f=np.fromfile(h,'<i4',k).reshape(-1,3)
        print(name,len(f),v.min(0).round(3),v.max(0).round(3))
        np.savez(work/(name+'.npz'),p=v,f=f)
