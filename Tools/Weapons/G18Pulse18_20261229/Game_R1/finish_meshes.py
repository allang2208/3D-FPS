"""Create only the new Pulse-18 assets in the live project. Invoke-UEPython owns the whole session."""
from pathlib import Path
import sys,json,os
here=Path(__file__).resolve().parent
sys.path[:0]=[str(here),str(here.parents[2]/'Build')]
from ue_python_queue import require_ue_ticket
require_ue_ticket(__file__)
from paths import DEST,PREV
import unreal as u
PKG_ROOT='/Game/Weapons/G18/Pulse18_20261229'
PKG_MAT=PKG_ROOT+'/Materials'
PKG_TEX=PKG_ROOT+'/Textures'
ICON='/Game/ColdSteelData/AttachmentIcons20260913'
E=u.EditorAssetLibrary
AT=u.AssetToolsHelpers.get_asset_tools()
L=u.MaterialEditingLibrary
SK=u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)
SM=u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
hosts=json.loads((DEST/'LiveHands/donors.json').read_text())
rigs=json.loads((DEST/'rigs.json').read_text())
icons=sorted((DEST/'Icons').rglob('*.png'))
manifest=json.loads((DEST/'Optic/manifest.json').read_text())
receipt={'ticket':os.environ['FPSGAME_QUEUE_BATCH'],'saved':[],'rigs':{},'optic':{}}
def save(obj):
    if not E.save_loaded_asset(obj,False):raise RuntimeError('save '+obj.get_path_name())
    receipt['saved'].append(obj.get_path_name())
    (DEST/'ue_saved.json').write_text(json.dumps(receipt,indent=2),encoding='utf8')
def load(p):
    obj=u.load_asset(p)
    if not obj:raise RuntimeError('Missing dependency '+p)
    return obj
def fresh(p):
    if E.does_asset_exist(p):raise RuntimeError('Occupied output: '+p)
def fbx(file,name,skel=None):
    opts=u.FbxImportUI()
    opts.automated_import_should_detect_type=False
    opts.mesh_type_to_import=u.FBXImportType.FBXIT_SKELETAL_MESH if skel else u.FBXImportType.FBXIT_STATIC_MESH
    opts.import_mesh=True;opts.import_as_skeletal=bool(skel);opts.import_materials=False
    opts.import_textures=False;opts.import_animations=False;opts.create_physics_asset=False;opts.override_full_name=True
    if skel:
        opts.skeleton=skel
        data=opts.skeletal_mesh_import_data
        data.set_editor_property("import_morph_targets",True)
        data.set_editor_property("update_skeleton_reference_pose",False)
        data.set_editor_property("preserve_smoothing_groups",True)
    else:
        data=opts.static_mesh_import_data
        data.combine_meshes=True;data.auto_generate_collision=False;data.generate_lightmap_u_vs=False
        data.remove_degenerates=False;data.build_nanite=False
    data.set_editor_property("normal_import_method",u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS)
    t=u.AssetImportTask();t.filename=str(file);t.destination_path=PKG_ROOT;t.destination_name=name
    t.automated=True;t.replace_existing=False;t.save=False;t.options=opts;t.factory=u.FbxFactory()
    AT.import_asset_tasks([t])
    return load(PKG_ROOT+'/'+name)
for meta in rigs.values():fresh(PKG_ROOT+'/'+meta['asset'])
fresh(PKG_ROOT+'/SM_P18_MicroReflex')
# Explicit mesh-only job after orphan on an unavailable editor subsystem.
# There is no material authoring or overwrite path here.
prev=DEST/'ue_saved.json'
before=json.loads(prev.read_text())
if before['rigs'] or before['optic'] or len(before['saved'])!=10:
    raise RuntimeError('Unexpected source receipt')
(DEST/'surfaces.json').write_bytes(prev.read_bytes())
receipt['source_ticket']=before['ticket']
receipt['saved']=before['saved']
mm=load(PKG_MAT+'/M_P18_Receiver')
mor=load(PKG_MAT+'/M_P18_CyanDot')
fallback=load('/Game/Weapons/TacticalDevices20260913/LOD20261220/DA_FactoryWeapon_LOD')
glass=load('/Game/Weapons/M1911/SplitBolt_20261227/Materials/M_SB2_OpticGlass')
optic=fbx(DEST/'Optic'/manifest['lods'][0],'SM_P18_MicroReflex')
for j,p in enumerate(manifest['lods'][1:],1):
    if SM.import_lod(optic,j,str(DEST/'Optic'/p))!=j:raise RuntimeError(p)
SM.set_lod_screen_sizes(optic,[1.,.09,.042,.018])
smats=list(optic.get_editor_property('static_materials'))
for mat in smats:
    slot=next(n for n in ['M_P18_Housing','M_P18_Lens','M_P18_Reticle']if str(mat.material_slot_name).startswith(n))
    mat.material_slot_name=slot
    mat.material_interface={'M_P18_Housing':mm,'M_P18_Lens':glass,'M_P18_Reticle':mor}[slot]
optic.set_editor_property('static_materials',smats)
for name,v in manifest['sockets'].items():
    s=u.StaticMeshSocket(outer=optic);s.set_editor_property('socket_name',name)
    s.set_editor_property('relative_location',u.Vector(*v))
    optic.add_socket(s)
optic.modify()
receipt['optic']=dict(sockets=manifest['sockets'],slots=[str(m.material_slot_name)for m in smats],lods=SM.get_lod_count(optic))
save(optic)
for key,h in hosts.items():
    name=rigs[key]['asset']
    ref=load(h['pkg'])
    obj=fbx(DEST/'Rigs'/(name+'.fbx'),name,ref.get_editor_property('skeleton'))
    obj.set_editor_property('lod_settings',ref.get_editor_property('lod_settings') or fallback)
    for field in ('physics_asset','post_process_anim_blueprint','positive_bounds_extension','negative_bounds_extension'):
        val=ref.get_editor_property(field)
        if val is not None:obj.set_editor_property(field,val)
    binding={str(x.material_slot_name):x.material_interface for x in ref.materials}
    for slot in ['M_G18_Magazine','M_G18_ReserveMagazine','M_P18_Body','M_P18_Sensor','M_P18_Grip']:
        binding[slot]=mm
    mats=list(obj.materials)
    for m in mats:
        k=str(m.material_slot_name)
        if k not in binding:
            k=next(n for n in binding if k.startswith(n+'_'))
            m.material_slot_name=k
        m.material_interface=binding[k]
    obj.materials=mats
    if SK.get_lod_count(obj)<4:SK.regenerate_lod(obj,4,True)
    receipt['rigs'][key]=dict(name=name,source=h['pkg'],slots=[str(m.material_slot_name)for m in mats],
        morphs=len(obj.get_all_morph_target_names()),lods=SK.get_lod_count(obj),skeleton=obj.get_editor_property('skeleton').get_path_name())
    save(obj)
u.log('P18 production assets saved')
