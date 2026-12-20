import os,sys,json,unreal as u
from pathlib import Path
root=Path(os.environ['COURT_REPORT'])
stage=root/'AssetHost'
if Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()!=stage.resolve():raise RuntimeError('private host only')
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here))
from policy import apply,set_material_flags,ENABLE,RATES,LIB
before=json.loads((root/'before.json').read_text())
changed=[]
def save(a):
    if not LIB.save_loaded_asset(a,False):raise RuntimeError(a.get_path_name())
    changed.append(a.get_path_name().split('.')[0]);u.log('COURT_SAVED '+changed[-1])
    (root/'assets_changed.json').write_text(json.dumps(changed,indent=2))
for k in before['mat']:
    if k in json.loads((root/'scope.json').read_text()):
        mat=LIB.load_asset(k)
        if set_material_flags(mat):save(mat)
for k,v in before['mesh'].items():
    if not v['refs'] or (not v['nanite'] and k.split('/')[-1] not in RATES.keys()|ENABLE):continue
    if k.endswith('BrokenWingCourtR2/SM_BW_Plinth'):continue
    asset=LIB.load_asset(k)
    if apply(asset):save(asset)
folder='/Game/Dungeons/HedgeMaze/CourtCloseoutR1'
if not LIB.does_directory_exist(folder):LIB.make_directory(folder)
for key,finish in [('RavenBedding','CourtStone'),('RavenPaving','Cap')]:
    name='SM_HC_'+key
    job=u.AssetImportTask()
    job.filename=str(Path(os.environ['COURT_CAP'])/(name+'.fbx'));job.destination_path=folder
    job.automated=True;job.save=False;job.replace_existing=True
    opt=u.FbxImportUI();opt.automated_import_should_detect_type=False;opt.import_as_skeletal=False;opt.import_materials=False;opt.import_textures=False
    opt.mesh_type_to_import=u.FBXImportType.FBXIT_STATIC_MESH
    d=opt.static_mesh_import_data;d.convert_scene_unit=False;d.combine_meshes=False;d.generate_lightmap_u_vs=False
    d.auto_generate_collision=False;d.one_convex_hull_per_ucx=True;d.normal_import_method=u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    job.options=opt;u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([job])
    asset=LIB.load_asset(folder+'/'+name)
    asset.set_material(0,LIB.load_asset('/Game/Dungeons/HedgeMaze/BrokenWingCourtR2/M_BW2_'+finish))
    apply(asset);save(asset)
