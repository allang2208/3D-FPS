"""Optional UE candidate import. The process must use an independent empty host below this batch."""
from pathlib import Path
import json,sys,os,re,hashlib,importlib.util
HOME=Path(__file__).resolve().parent
PROJECT=HOME.parents[4]
def run():
    sys.path.insert(0,str(PROJECT/'Tools/Build'))
    import ue_python_queue
    ue_python_queue.require_ue_ticket(__file__,writes=True)
    import unreal as ue
    host=Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir())).resolve()
    job=host.parent
    expected=PROJECT/'Work/ForgePrepared'
    if host.name!='Host' or job.parent!=expected or not re.fullmatch('Batch-[a-f0-9]{32}',job.name):
        raise RuntimeError('Private ForgePrepared candidate host required')
    if any(p.resolve()!=p for p in (expected,job,host,host/'Content',job/'Files',job/'ready.json')):
        raise RuntimeError('Unexpected path redirection')
    dest=host/'Content/ForgeCandidates'
    if dest.exists() or (job/'imported.json').exists():raise FileExistsError('New batch required')
    spec=importlib.util.spec_from_file_location('forge_package_plan',HOME/'catalog.py')
    cat=importlib.util.module_from_spec(spec);spec.loader.exec_module(cat)
    plan=cat.read(job/'ready.json')
    cat.need(plan==cat.check(PROJECT,plan['scope']),'Changed plan or inputs')
    paths=[v['path'] for v in plan['modelSources'].values()]
    if plan['audio']:paths.append(plan['audio'])
    targets={}
    for rel in paths:
        p=job/'Files'/Path(rel).name
        cat.need(p.resolve()==p and cat.sha(p)==plan['digest'][rel],rel)
        cat.need(p.stem not in targets and not ue.EditorAssetLibrary.does_asset_exist('/Game/ForgeCandidates/'+p.stem),p)
        targets[p.stem]=p
    service=ue.AssetToolsHelpers.get_asset_tools()
    loaded=[]
    for name,p in targets.items():
        task=ue.AssetImportTask()
        task.filename=str(p)
        task.destination_path='/Game/ForgeCandidates'
        task.destination_name=name
        task.automated=True
        task.replace_existing=False
        task.save=False
        if p.suffix.lower()=='.fbx':
            opt=ue.FbxImportUI()
            opt.import_mesh=True
            opt.import_as_skeletal=False
            opt.import_materials=False
            opt.import_textures=False
            opt.automated_import_should_detect_type=False
            opt.mesh_type_to_import=ue.FBXImportType.FBXIT_STATIC_MESH
            data=opt.static_mesh_import_data
            data.combine_meshes=True
            data.auto_generate_collision=False
            data.generate_lightmap_u_vs=False
            data.convert_scene=True
            data.convert_scene_unit=True
            data.normal_import_method=ue.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
            data.vertex_color_import_option=ue.VertexColorImportOption.REPLACE
            task.factory=ue.FbxFactory();task.options=opt
        service.import_asset_tasks([task])
        obj=ue.load_asset('/Game/ForgeCandidates/'+name)
        cat.need(isinstance(obj,ue.StaticMesh if p.suffix.lower()=='.fbx'else ue.SoundWave),name)
        loaded.append(obj)
    cat.need(plan==cat.check(PROJECT,plan['scope']),'Source changed during import')
    for obj in loaded:
        cat.need(ue.EditorAssetLibrary.save_loaded_asset(obj,False),obj.get_path_name())
    files={n:cat.sha(dest/(n+'.uasset'))for n in targets}
    cat.need(plan==cat.check(PROJECT,plan['scope']),'Source changed before handoff')
    result=dict(files=files,batch=os.environ['FPSGAME_QUEUE_BATCH'],liveWrites=False,appliedMaterials=False)
    tmp=job/'imported.pending'
    with tmp.open('x',encoding='utf8')as f:json.dump(result,f,indent=2)
    tmp.rename(job/'imported.json')
    ue.log('Isolated forge geometry and sound candidates only. No publication.')
if __name__=='__main__':run()
