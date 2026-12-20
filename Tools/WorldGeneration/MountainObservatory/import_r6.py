from pathlib import Path
import sys,json,unreal as u
sys.path.insert(0,str(Path(__file__).resolve().parent))
import import_scientist_research_motions_ue as r
r.disable_interchange_fbx()
import import_observatory_assistants_ue as a
src=Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/MountainObservatory/Motion/R6")
a.ANIM_DIR=src
report={}
for role,clips in [("Doctor","Rise Descent SitDown StandUp SeatedWork PonderChin ObserveSky"),("Male","Idle ObserveSky SurveyNotes"),("Female","Idle ReadLedger PonderStudy")]:
    doc=role=="Doctor"
    dest=r.DEST if doc else a.DEST
    stem="SK_Obs_Scientist" if doc else "SK_Obs_Assistant"+role+"_Body"
    old=r.E.load_asset(dest+"/"+stem+("_R4" if doc else ""))
    skel=old.get_editor_property("skeleton")
    newname=stem+"_R6"
    task=u.AssetImportTask()
    task.filename=str(src/(newname+".fbx"))
    task.destination_name=newname
    task.destination_path=dest
    task.save=False
    task.replace_existing=True
    task.automated=True
    task.factory=u.FbxFactory()
    opt=u.FbxImportUI()
    opt.automated_import_should_detect_type=False
    opt.mesh_type_to_import=u.FBXImportType.FBXIT_SKELETAL_MESH
    opt.import_mesh=True
    opt.import_as_skeletal=True
    opt.skeleton=skel
    opt.import_animations=opt.import_materials=opt.import_textures=opt.create_physics_asset=False
    opt.skeletal_mesh_import_data.convert_scene=not doc
    opt.skeletal_mesh_import_data.convert_scene_unit=True
    opt.skeletal_mesh_import_data.normal_import_method=u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    task.options=opt
    r.A.import_asset_tasks([task])
    mesh=next(x for x in task.get_objects() if isinstance(x,u.SkeletalMesh))
    assert mesh.get_editor_property("skeleton")==skel
    mats={str(s.material_slot_name):s.material_interface for s in old.materials}
    if not doc:
        material=r.E.load_asset(dest+"/Materials/M_Obs_Assistant"+role+"_Outfit")
        mats={str(s.material_slot_name):material for s in mesh.materials}
    slots=list(mesh.materials)
    for s in slots:
        key=str(s.material_slot_name)
        if key not in mats or not mats[key]:raise ValueError((key,str(mats)))
        s.material_interface=mats[key]
    mesh.materials=slots
    sub=u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem)
    mesh.set_editor_property("lod_settings",r.E.load_asset("/Game/Characters/VillageBaker/DA_BakerLOD"))
    sub.regenerate_lod(mesh,4,True,False)
    mesh.modify()
    mesh.materials=slots
    assert all(x.material_interface for x in mesh.materials)
    count=sub.get_lod_count(mesh)
    if count!=4 or not r.E.save_loaded_asset(mesh,False):raise ValueError(count)
    rec={"mesh":mesh.get_path_name(),"lod":count,"materials":{n:m.get_path_name() for n,m in mats.items()},"clips":{}}
    keys=[("A_Obs_Scientist" if doc else "A_Obs_Asst"+role)+"_R6_"+n for n in clips.split()]
    anims={key:r.import_anim_fbx(src/(key+".fbx"),key,skel,mesh) for key in keys} if doc else a.import_anims_only(skel,keys)
    for n,anim in anims.items():
        assert anim.get_editor_property("skeleton")==skel
        if hasattr(anim,"set_preview_mesh"):anim.set_preview_mesh(mesh)
        assert r.E.save_loaded_asset(anim,False)
        rec["clips"][n]=[anim.get_path_name(),anim.get_play_length(),skel.get_name()]
    report[role]=rec
Path("F:/FPSGAMEData/ArtReviews/MountainObservatory/ResearchR6_20261219/import6.json").write_text(json.dumps(report,indent=2))
