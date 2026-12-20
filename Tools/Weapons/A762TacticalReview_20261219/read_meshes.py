"""Read active device render geometry, including the A762 light's UE-reduced LOD0.
The 'flat' references are only for clearance trials. No packages are saved."""
from pathlib import Path
import sys, json
def paths():
    out={}
    for n,s in enumerate(('', '_em_rail','_amethyst_energy','_argent')):
        for i in ([1,2] if n<3 else [1]):
            stem='QBZ191' if n==3 else 'A762'
            base='/Game/Weapons/TacticalDevices20260913/'
            for k,folder in [('red','RL01_R4/Meshes/SM_RL01_'),('gold','BL01_R3/Meshes/SM_BL01_')]:
                out[f'{k}_{n}_{i}']=base+folder+stem+s+'_'+str(i)
            if n in (0,3):out[f'light_{n}_{i}']=base+'DualFit20261008/'+stem+'/SM_flashlight_'+str(i)
    return out
def prep(stage,work):
    import re,shutil,hashlib
    root=Path(__file__).resolve().parents[3]; data=stage/'Content'
    data.mkdir(parents=True,exist_ok=True)
    (stage/'ReadA762.uproject').write_text(json.dumps({'FileVersion':3,'EngineAssociation':'5.8','Plugins':[{'Name':n,'Enabled':True} for n in ('PythonScriptPlugin','EditorScriptingUtilities','GeometryScripting')]}))
    pending=[s[6:] for s in paths().values()]
    copied={}
    while pending:
        item=pending.pop()
        if item in copied:continue
        f=root/'Content'/(item+'.uasset')
        if not f.is_file():continue
        if len(copied)>200:raise RuntimeError('Unexpected dependency count')
        copy=data/(item+'.uasset')
        copy.parent.mkdir(parents=True,exist_ok=True)
        if not copy.exists():shutil.copyfile(f,copy)
        copied[item]=hashlib.sha256(copy.read_bytes()).hexdigest()
        with copy.open('rb') as h:
            pending.extend(k.decode() for k in re.findall(rb'/Game/([A-Za-z0-9_/]+)',h.read(205000)) if not k.startswith(b'/'))
    (work/'input_hashes.json').write_text(json.dumps(copied,indent=2))
    print('Mesh and surface packages',len(copied),flush=True)
def dump():
    import unreal as u, array, os, gc
    work=Path(os.environ['A762_REVIEW_DIR'])
    def read(tag,path):
        obj=u.load_asset(path)
        dm,status=u.GeometryScript_AssetUtils.copy_mesh_from_static_mesh(obj,u.DynamicMesh(),u.GeometryScriptCopyMeshFromAssetOptions(apply_build_settings=False),u.GeometryScriptMeshReadLOD(lod_type=u.GeometryScriptLODType.RENDER_DATA,lod_index=0))
        if status!=u.GeometryScriptOutcomePins.SUCCESS:raise RuntimeError(path)
        _,p,_=u.GeometryScript_MeshQueries.get_all_vertex_positions(dm,False)
        _,f,_=u.GeometryScript_MeshQueries.get_all_triangle_indices(dm,False)
        p=u.GeometryScript_List.convert_vector_list_to_array(p)
        f=u.GeometryScript_List.convert_triangle_list_to_array(f)
        with (work/(tag+'.bin')).open('wb') as fh:
            array.array('i',[len(p),len(f)*3]).tofile(fh)
            array.array('f',(a for v in p for a in (v.x*10.,-v.y*10.,v.z*10.))).tofile(fh)
            array.array('i',(a for t in f for a in (t.x,t.y,t.z))).tofile(fh)
        u.log('A762_READ '+tag+' '+str(len(f)))
        return dict(path=path,triangles=len(f),vertices=len(p))
    receipt={}
    for tag,path in paths().items():
        receipt[tag]=read(tag,path)
        gc.collect()
    (work/'render_inputs.json').write_text(json.dumps(receipt,indent=2))
    u.log('A762_READ_DONE')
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
