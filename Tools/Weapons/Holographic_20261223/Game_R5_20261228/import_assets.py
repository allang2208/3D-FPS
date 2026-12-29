"""UE 5.8. Import into an isolated, content-only package root. Save meshes only."""
import unreal as u
import json,hashlib
from pathlib import Path
work=Path(__file__).resolve().parents[4]/'Work/HX10_Stepped_20261228'
manifest=json.loads((work/'manifest.json').read_text())
stage=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
if not (stage/'HX10Stage.uproject').is_file():raise RuntimeError('Expected HX10Stage')
tools=u.AssetToolsHelpers.get_asset_tools()
sm=u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
prefix='/Game/Weapons/Holographic_20261223'
target=prefix+'/SteppedR5'
mats={name:u.load_asset(prefix+'/Materials/M_HX10_'+name) for name in ('Housing','Controls','Lens_AR','Reticle')}
if not all(mats.values()):raise ValueError('Missing original material')
flag='Interchange.FeatureFlags.Import.FBX'
u.SystemLibrary.execute_console_command(None,flag+' 0')
out={}
for key,row in manifest.items():
    name='SM_HX10_'+key
    files=[work/r['file'] for r in row['files']]
    prior=work/'Initial/import.json'
    if prior.exists() and row['source']!='M16A2':
        record=json.loads(prior.read_text())[name]
        if record['files']==[hashlib.sha256(f.read_bytes()).hexdigest() for f in files] and u.EditorAssetLibrary.does_asset_exist(record['path']):
            out[name]=record
            continue
    task=u.AssetImportTask()
    task.filename=str(files[0]);task.destination_path=target;task.destination_name=name
    task.automated=True;task.replace_existing=True;task.replace_existing_settings=True;task.save=False
    opt=u.FbxImportUI();opt.automated_import_should_detect_type=False
    opt.mesh_type_to_import=u.FBXImportType.FBXIT_STATIC_MESH
    opt.import_mesh=True;opt.import_as_skeletal=False;opt.import_materials=False;opt.import_textures=False
    opt.import_animations=False;opt.override_full_name=True
    data=opt.static_mesh_import_data
    data.combine_meshes=True;data.auto_generate_collision=False;data.remove_degenerates=False
    data.generate_lightmap_u_vs=False;data.build_nanite=False
    data.normal_import_method=u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    task.options=opt;task.factory=u.FbxFactory()
    tools.import_asset_tasks([task])
    mesh=u.load_asset(target+'/'+name)
    if not mesh or not task.imported_object_paths:raise ValueError('Import failed for '+name)
    for n,fbx in enumerate(files[1:],1):
        if sm.import_lod(mesh,n,str(fbx))!=n:raise RuntimeError('Missing LOD '+str(n))
    slots=[str(slot.material_slot_name) for slot in mesh.get_editor_property('static_materials')]
    if len(slots)!=4:raise ValueError(slots)
    for i,slot in enumerate(slots):
        kind=next(s for s in mats if s in slot)
        mesh.set_material(i,mats[kind])
    if not sm.set_lod_screen_sizes(mesh,[1.,.072,.032]):raise RuntimeError('LOD screens '+name)
    for j in range(3):
        settings=sm.get_lod_build_settings(mesh,j)
        for prop,value in dict(use_high_precision_tangent_basis=True,use_full_precision_u_vs=True,
                          recompute_normals=False,recompute_tangents=True,use_mikk_t_space=True,
                          generate_lightmap_u_vs=False,remove_degenerates=True).items():
            settings.set_editor_property(prop,value)
        sm.set_lod_build_settings(mesh,j,settings)
    for tag,val in row['sockets_ue_cm'].items():
        sock=mesh.find_socket(tag)
        if not sock:
            sock=u.StaticMeshSocket(outer=mesh)
            sock.set_editor_property('socket_name',tag)
            mesh.add_socket(sock)
        sock.set_editor_property('relative_location',u.Vector(*val))
    if sm.get_simple_collision_count(mesh) or sm.get_convex_collision_count(mesh):sm.remove_collisions(mesh)
    mesh.modify()
    if not u.EditorAssetLibrary.save_loaded_asset(mesh,False):raise IOError(name)
    sockets={s:[getattr(mesh.find_socket(s).get_editor_property('relative_location'),k) for k in 'xyz'] for s in row['sockets_ue_cm']}
    lods=sm.get_lod_count(mesh)
    if lods!=3 or mesh.get_editor_property('nanite_settings').get_editor_property('enabled'):raise ValueError(name)
    out[name]=dict(path=mesh.get_path_name().split('.')[0],lods=lods,slots=slots,sockets=sockets,
      materials=[m.material_interface.get_path_name() for m in mesh.get_editor_property('static_materials')],
      files=[hashlib.sha256(f.read_bytes()).hexdigest() for f in files])
    u.log('HX10_SAVED '+name)
(work/'import.json').write_text(json.dumps(out,indent=2))
