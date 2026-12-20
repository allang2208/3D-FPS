"""Read the M16A2 devices, grips and articulated core in isolation, WPN_root scale in mm."""
from pathlib import Path
import sys,json
def paths():
    out={}
    for i,s in enumerate(('', '_dawn_verdict','_astral_orrery')):
        for tag,base,version in [('RL','RL01','R4'),('BL','BL01','R3'),('FL','FL01','R3')]:
            out[f'{tag}{i}']=f'/Game/Weapons/TacticalDevices20260913/{base}_{version}/Meshes/SM_{base}_M16A2{s}_1'
    out['angled']='/Game/Weapons/ResonanceGrip20260913/FourFingerR2/SM_R2_m16a2_0_angled'
    for name in ['prism','canted','tactical_vertical','vertical']:
        out[name]='/Game/Weapons/M16A2/UniversalAttachments20260920/Meshes/SM_M16_'+name
    for name in ['OrbCore','Ring1_InnerGold','Ring2_MidPlatinum','Ring3_OuterHalo','SpinTrail_Inner','SpinTrail_Mid']:
        out[name]='/Game/Weapons/M16A2/AstralOrrery_20261215/Rings/SM_M16Astral_'+name
    return out
def prep(stage,work):
    import re,shutil,hashlib
    root=Path(__file__).resolve().parents[3]; data=stage/'Content'
    data.mkdir(parents=True,exist_ok=True)
    (stage/'ReadM16Review.uproject').write_text(json.dumps({'FileVersion':3,'EngineAssociation':'5.8','Plugins':[{'Name':n,'Enabled':True} for n in ('PythonScriptPlugin','EditorScriptingUtilities','GeometryScripting')]}))
    pending=[s[6:] for s in paths().values()]
    copied={}
    while pending:
        item=pending.pop()
        if item in copied:continue
        f=root/'Content'/(item+'.uasset')
        if not f.is_file():
            if "/Game/"+item in paths().values():raise RuntimeError(item)
            continue
        if len(copied)>375:raise RuntimeError('Unexpected dependency count')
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
    work=Path(os.environ['M16Review_REVIEW_DIR'])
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
            array.array('f',(a for v in p for a in (v.x*10.,v.y*10.,v.z*10.))).tofile(fh)
            array.array('i',(a for t in f for a in (t.x,t.y,t.z))).tofile(fh)
        u.log('M16Review_READ '+tag+' '+str(len(f)))
        return dict(path=path,triangles=len(f),vertices=len(p))
    receipt={}
    for tag,path in paths().items():
        receipt[tag]=read(tag,path)
        gc.collect()
    (work/'render_inputs.json').write_text(json.dumps(receipt,indent=2))
    u.log('M16Review_READ_DONE')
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
