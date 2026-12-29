"""Upgrade only the two final Viper carriers, under one queued UE asset lease."""
from pathlib import Path
import sys, os, json, hashlib, shutil

tools=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(tools/'Build'))
import ue_python_queue
ue_python_queue.require_ue_ticket(__file__)

import unreal as ue
E=ue.EditorAssetLibrary
SM=ue.get_editor_subsystem(ue.SkeletalMeshEditorSubsystem) or ue.new_object(ue.SkeletalMeshEditorSubsystem)
AT=ue.AssetToolsHelpers.get_asset_tools()
root=Path(os.environ['FPSGAME_VIPER_INSPECT'])
report=json.loads((root/'inputs.json').read_text(encoding='utf8'))
content=Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_content_dir()))
batch=os.environ['FPSGAME_QUEUE_BATCH']
session=root/'Publication'/batch
session.mkdir(parents=True,exist_ok=False)
destinations={'/Game/Weapons/PitViper2011/VenomBite_R5/SK_VB05_single',
              '/Game/Weapons/PitViper2011/VectorCalibration_R4/SK_DEB01_single'}
def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def asset(p):
    obj=ue.load_asset(p)
    if not obj:raise RuntimeError('Missing '+p)
    return obj

def snapshot(info):
    pkg=info['target']
    f=root/info['file']
    old=asset(pkg)
    source=content/(pkg[6:]+'.uasset')
    if not source.resolve().is_relative_to(content.resolve()) or digest(source)!=info['prior']:
        raise RuntimeError('Production mesh changed since the carrier was prepared: '+pkg)
    if f.parent!=root or f.stem!=pkg.split('/')[-1] or digest(f)!=info['sha256']:
        raise RuntimeError('Unexpected carrier input '+pkg)
    backup=session/'Before'/source.name
    backup.parent.mkdir(exist_ok=True)
    shutil.copyfile(source,backup)
    if digest(backup)!=info['prior']:raise RuntimeError('Cannot capture previous version '+pkg)
    props={k:old.get_editor_property(k) for k in ('lod_settings','physics_asset','post_process_anim_blueprint',
             'positive_bounds_extension','negative_bounds_extension')}
    return dict(info=info,path=source,backup=backup,props=props,skel=old.skeleton,
                count=SM.get_lod_count(old),morphs=sorted(map(str,old.get_all_morph_target_names())),
                slots={str(m.material_slot_name):m.material_interface for m in old.materials})

def prepare(row):
    info=row['info']
    package=info['target']
    folder,name=package.rsplit('/',1)
    task=ue.AssetImportTask()
    opts=ue.FbxImportUI()
    for k,v in dict(import_mesh=True,import_as_skeletal=True,import_animations=False,import_textures=False,
                    import_materials=False,create_physics_asset=False,skeleton=row['skel']).items():
        opts.set_editor_property(k,v)
    settings=opts.skeletal_mesh_import_data
    settings.set_editor_property('import_morph_targets',True)
    settings.set_editor_property('use_t0_as_ref_pose',False)
    settings.set_editor_property('update_skeleton_reference_pose',False)
    settings.set_editor_property('preserve_smoothing_groups',True)
    settings.set_editor_property('normal_import_method',ue.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS)
    task.filename=str(root/info['file'])
    task.destination_path=folder
    task.destination_name=name
    task.automated=True
    task.replace_existing=True
    task.replace_existing_settings=True
    task.save=False
    task.options=opts
    AT.import_asset_tasks([task])
    if not task.imported_object_paths:raise RuntimeError('No imported asset: '+package)
    sk=asset(package)
    if sk.skeleton!=row['skel']:raise RuntimeError('Unexpected skeleton on '+package)
    materials=list(sk.materials)
    slots=row['slots']
    # Subsequent revisions start from a carrier that already has this slot.
    expected=[key for key in slots if key!=report['slot']]+[report['slot']]
    if [str(m.material_slot_name) for m in materials]!=expected:
        raise RuntimeError('Unexpected slot mapping on '+name+': '+str([str(m.material_slot_name) for m in materials]))
    for m in materials:
        key=str(m.material_slot_name)
        m.material_interface=asset(info['material']) if key==report['slot'] else slots[key]
    sk.materials=materials
    for k,v in row['props'].items():
        if v is not None and sk.get_editor_property(k)!=v:sk.set_editor_property(k,v)
    if SM.get_lod_count(sk)<row['count']:SM.regenerate_lod(sk,row['count'],True)
    if SM.get_lod_count(sk)!=row['count'] or sorted(map(str,sk.get_all_morph_target_names()))!=row['morphs']:
        raise RuntimeError('Refuse incompatible LOD or arm animation binding '+package)
    E.set_metadata_tag(sk,'PitViperInspectCarrier','DisplayRound_R1 / '+report['bone'])
    row['asset']=sk
    row['slot_names']=expected

def publish():
    if len(report['variants'])!=2 or set(i['target'] for i in report['variants'])!=destinations:
        raise RuntimeError('Expected only the two legend single rigs')
    dirty={p.get_name() for p in ue.EditorLoadingAndSavingUtils.get_dirty_content_packages()}
    if dirty & destinations:raise RuntimeError('Unsaved changes on a targeted mesh')
    rows=[snapshot(i) for i in report['variants']]
    for row in rows:prepare(row)
    result=dict(batch=batch,source=report['source'],display_bone=report['bone'],saved=[])
    for row in rows:
        sk=row['asset']
        info=row['info']
        if not E.save_loaded_asset(sk,only_if_is_dirty=False):raise RuntimeError('Save failed '+info['target'])
        result['saved'].append(dict(package=sk.get_path_name(),sha256=digest(row['path']),
            previous=row['backup'].relative_to(root).as_posix(),prior=info['prior'],source=info['file'],
            display_faces=info['display_faces'],material=info['material'],slots=row['slot_names'],
            skeleton=row['skel'].get_path_name(),lods=row['count'],morphs=len(row['morphs'])))
        (session/'saved.json').write_text(json.dumps(result,indent=2),encoding='utf8')
        ue.log('VIPER_INSPECT_SAVED '+sk.get_path_name())
    (root/'published.json').write_text(json.dumps(result,indent=2),encoding='utf8')
publish()
