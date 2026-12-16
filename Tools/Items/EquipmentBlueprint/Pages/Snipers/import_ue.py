"""Save full spreads in a new namespace under the isolated FolioHost."""
import os,json
from pathlib import Path
import unreal as u

host=Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).name
series='Snipers'
if host!='SniperFolioHost':
    raise RuntimeError('Use the isolated folio host only')
root=Path(os.environ['FPS_FOLIO_ART_ROOT'])
version='20261215-Snipers'
src=root/'SourceAssets/Items/EquipmentBlueprint'/version/'Spreads'
batch=root/'EquipmentBlueprint'/version
batch.mkdir(parents=True,exist_ok=True)
mount='/Game/Items/EquipmentBlueprint/Pages/'+series
E=u.EditorAssetLibrary
A=u.AssetToolsHelpers.get_asset_tools()
dirty={p.get_name() for p in u.EditorLoadingAndSavingUtils.get_dirty_content_packages()}
if not E.does_directory_exist(mount):E.make_directory(mount)
saved=[]

L=u.MaterialEditingLibrary
u.SystemLibrary.execute_console_command(None,'Interchange.FeatureFlags.Import.FBX 0')
def save(obj):
    E.set_metadata_tag(obj,'FolioPages',version)
    if not E.save_loaded_asset(obj,False):
        raise RuntimeError('Could not save '+obj.get_path_name())
    saved.append(obj.get_path_name())
    u.log('SNIPER_FOLIO_SAVED '+saved[-1])
    return obj

def ingest(name,file,opts=None):
    path=mount+'/'+name
    if path in dirty or (E.does_asset_exist(path) and E.get_metadata_tag(E.load_asset(path),'FolioPages')!=version):
        raise RuntimeError('Existing package outside this batch '+path)
    task=u.AssetImportTask()
    task.filename=str(file)
    task.destination_name=name
    task.destination_path=mount
    task.automated=True
    task.save=False
    task.replace_existing=True
    task.replace_existing_settings=True
    if opts:
        task.factory=u.FbxFactory()
        task.options=opts
    A.import_asset_tasks([task])
    obj=E.load_asset(path) if task.imported_object_paths else None
    if not obj:raise RuntimeError('No imported object for '+path)
    return obj

def texture(name,alpha=False,ui=True):
    t=ingest(name,src/(name+'.png'))
    t.set_editor_property('compression_settings',u.TextureCompressionSettings.TC_BC7)
    t.set_editor_property('compression_no_alpha',not alpha)
    t.set_editor_property('srgb',True)
    if ui:
        t.set_editor_property('lod_group',u.TextureGroup.TEXTUREGROUP_UI)
        t.set_editor_property('mip_gen_settings',u.TextureMipGenSettings.TMGS_NO_MIPMAPS)
        t.set_editor_property('never_stream',True)
    return save(t)

def make_mat(name,tex=None,rgb=None,rough=.6,metal=0.):
    key=mount+'/'+name
    if E.does_asset_exist(key):
        mat=E.load_asset(key)
        if E.get_metadata_tag(mat,'FolioPages')!=version:raise RuntimeError('Unexpected material in staging')
        L.delete_all_material_expressions(mat)
    else:
        mat=A.create_asset(name,mount,u.Material,u.MaterialFactoryNew())
    def node(kind,x,y,**fields):
        n=L.create_material_expression(mat,getattr(u,'MaterialExpression'+kind),x,y)
        for k,v in fields.items():n.set_editor_property(k,v)
        return n
    def bind(n,ch,prop):
        if not L.connect_material_property(n,ch,getattr(u.MaterialProperty,'MP_'+prop)):
            raise RuntimeError('Could not bind '+prop)
    if tex:
        color=node('TextureSample',-590,-240,texture=tex,sampler_type=u.MaterialSamplerType.SAMPLERTYPE_COLOR)
        bind(color,'RGB','BASE_COLOR')
        subdued=node('Multiply',-280,195,const_b=.19)
        L.connect_material_expressions(color,'RGB',subdued,'A')
        bind(subdued,'','EMISSIVE_COLOR')
    else:
        bind(node('Constant3Vector',-420,-200,constant=u.LinearColor(*rgb,1.)),'','BASE_COLOR')
    bind(node('Constant',-220,-66,r=rough),'','ROUGHNESS')
    bind(node('Constant',-220,21,r=metal),'','METALLIC')
    bind(node('Constant',-220,105,r=.22),'','SPECULAR')
    L.recompile_material(mat)
    return save(mat)

for plate in json.loads((src.parent/'plates.json').read_text(encoding='utf8')):
    texture(plate['name'])
texture('T_Workshop_Equipment120',True)
mat_tex=texture('T_ProofMat',False,False)
mats={'ProofSurface':make_mat('M_ProofPaper',tex=mat_tex,rough=.73),
      'EdgeInk':make_mat('M_ProofInk',rgb=(.023,.045,.055)),
      'Gilt':make_mat('M_ProofGilt',rgb=(.52,.262,.054),rough=.33,metal=.78)}
for name in ['SM_ProofFrame']+['SM_ProofTile'+str(j) for j in range(1,6)]:
    opt=u.FbxImportUI()
    opt.automated_import_should_detect_type=False
    opt.import_mesh=True
    opt.mesh_type_to_import=u.FBXImportType.FBXIT_STATIC_MESH
    opt.import_as_skeletal=opt.import_animations=opt.import_materials=opt.import_textures=False
    opt.static_mesh_import_data.combine_meshes=True
    opt.static_mesh_import_data.auto_generate_collision=False
    opt.static_mesh_import_data.generate_lightmap_u_vs=False
    opt.static_mesh_import_data.normal_import_method=u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    obj=ingest(name,src.parent/'Mesh'/(name+'.fbx'),opt)
    ns=obj.get_editor_property('nanite_settings').copy()
    ns.enabled=False
    obj.set_editor_property('nanite_settings',ns)
    for index,slot in enumerate(obj.static_materials):
        obj.set_material(index,mats[str(slot.get_editor_property('material_slot_name'))])
    save(obj)
(batch/'host.json').write_text(json.dumps(dict(packages=saved,source=str(src),game_tested=False),indent=2),encoding='utf8')
u.log('SNIPER_FOLIO_COMPLETE '+str(len(saved)))
