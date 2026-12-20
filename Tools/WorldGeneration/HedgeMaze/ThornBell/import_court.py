"""Author the four T4 court assets in the isolated FBX host only."""
import unreal as u
from pathlib import Path
import json, os
source = Path(os.environ['TB_SOURCE'])
host = Path(os.environ['TB_HOST'])
dest = '/Game/Dungeons/HedgeMaze/ThornBellCourtR2'
tools = u.AssetToolsHelpers.get_asset_tools()
ed = u.EditorAssetLibrary
me = u.MaterialEditingLibrary

def load(file):
    t = u.AssetImportTask()
    t.filename = str(source/file)
    t.destination_path = dest
    t.automated = True
    t.replace_existing = True
    if file.endswith('.fbx'):
        o = u.FbxImportUI()
        o.automated_import_should_detect_type = False
        o.import_as_skeletal = o.import_materials = o.import_textures = False
        o.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
        data = o.static_mesh_import_data
        data.combine_meshes = True
        data.generate_lightmap_u_vs = data.auto_generate_collision = False
        data.convert_scene_unit = False
        data.import_uniform_scale = 1.0  # Blender vertices already authored in cm
        data.normal_import_method = u.FBXNormalImportMethod.FBXNIM_COMPUTE_NORMALS
        t.options = o
    tools.import_asset_tasks([t])
    asset = ed.load_asset(dest+'/'+Path(file).stem)
    if not asset:
        raise RuntimeError(file)
    return asset

# Keep the saved render and LOD policy on future batch reimports.
import importlib.util as _hc_import
from pathlib import Path as _HCPath
_hc_spec = _hc_import.spec_from_file_location('court_asset_policy',_HCPath(__file__).resolve().parents[1]/'Closeout20261220/policy.py')
_hc_policy = _hc_import.module_from_spec(_hc_spec)
_hc_spec.loader.exec_module(_hc_policy)
def save(asset):
    if isinstance(asset,u.StaticMesh):_hc_policy.apply(asset)
    if isinstance(asset,u.Material):_hc_policy.set_material_flags(asset)
    if not ed.save_loaded_asset(asset,False):
        raise RuntimeError(asset.get_name())

name = 'M_TB_AgedBronze'
mat = ed.load_asset(dest+'/'+name) if ed.does_asset_exist(dest+'/'+name) else tools.create_asset(name,dest,u.Material,u.MaterialFactoryNew())
me.delete_all_material_expressions(mat)
mat.set_editor_property('used_with_instanced_static_meshes',True)
for is_normal in (False,True):
    tex = load('T_TB_Trim_N.png' if is_normal else 'T_TB_Trim.png')
    tex.set_editor_property('srgb',not is_normal)
    tex.set_editor_property('compression_settings',u.TextureCompressionSettings.TC_NORMALMAP if is_normal else u.TextureCompressionSettings.TC_DEFAULT)
    save(tex)
    n = me.create_material_expression(mat,u.MaterialExpressionTextureSample,-490,320 if is_normal else -120)
    n.set_editor_property('texture',tex)
    n.set_editor_property('sampler_type',u.MaterialSamplerType.SAMPLERTYPE_NORMAL if is_normal else u.MaterialSamplerType.SAMPLERTYPE_COLOR)
    if is_normal:
        me.connect_material_property(n,'RGB',u.MaterialProperty.MP_NORMAL)
    else:
        me.connect_material_property(n,'RGB',u.MaterialProperty.MP_BASE_COLOR)
        me.connect_material_property(n,'A',u.MaterialProperty.MP_ROUGHNESS)
metal = me.create_material_expression(mat,u.MaterialExpressionConstant,-225,120)
metal.set_editor_property('r',.78)
me.connect_material_property(metal,'',u.MaterialProperty.MP_METALLIC)
me.recompile_material(mat)
save(mat)
mesh = load('SM_TB_BronzeRipple.fbx')
mesh.set_material(0,mat)
save(mesh)
u.log('T4 inlay cm '+str(mesh.get_bounding_box()))
(host/'saved.json').write_text(json.dumps(list(ed.list_assets(dest)),indent=2))
