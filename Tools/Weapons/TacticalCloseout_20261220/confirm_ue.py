"""Read the saved results in a fresh, isolated engine process before replacing exact source packages."""
from pathlib import Path
import os,json,unreal as u,gc
b=Path(os.environ['TACTICAL_AUDIT'])
if Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve() != (b/'LodHost').resolve():raise RuntimeError('isolated project only')
tool=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()
p=Path(os.environ['SCRIPT_ROOT'])/'lod_ue.py'
s=p.read_text('utf-8-sig')
exec(compile(s[:s.index('policy=getpol()')],str(p),'exec'))
rows={}
for r in T:
    key=Path(r).stem
    if not (B/'Release'/(key+'.json')).exists():continue
    ref=json.loads((B/'Release'/(key+'.json')).read_text())
    sk=u.load_asset('/Game/'+r[:-7])
    saved=identity(sk)
    levels=[geo(sk,i)[:2] for i in range(sub.get_lod_count(sk))]
    if any(saved[k]!=ref[k] for k in saved) or levels!=[row[:2] for row in ref['levels']]:raise RuntimeError(key+' changed during save')
    dm,res=u.GeometryScript_AssetUtils.copy_mesh_from_skeletal_mesh(sk,u.DynamicMesh(),u.GeometryScriptCopyMeshFromAssetOptions(apply_build_settings=False),u.GeometryScriptMeshReadLOD(lod_type=u.GeometryScriptLODType.SOURCE_MODEL,lod_index=0))
    if res!=u.GeometryScriptOutcomePins.SUCCESS:raise RuntimeError('Authoring mesh not readable')
    _,bones=u.GeometryScript_BoneWeights.get_all_bones_info(dm)
    names=[str(bone.name) for bone in bones]
    if not {'wpn_root','hand_l','hand_r'}.issubset({v.lower() for v in names}):raise RuntimeError('Required weapon and arm bones missing')
    del dm
    rows[r]=dict(**saved,levels=levels,policy=loc(sk.get_editor_property('lod_settings')),bones=names)
    (B/'confirmed.json').write_text(json.dumps(rows,indent=2))
    u.log('LOD_READ '+key+' '+str(levels))
    gc.collect()
u.log('LOD_READ_DONE')
