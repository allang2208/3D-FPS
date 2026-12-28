"""Build the new parent, skin instances and texture set in a separate package tree."""
from pathlib import Path
import sys,json,hashlib
import unreal as u
R=Path(__file__).resolve().parent
P=R.parents[1];W=P/'Work'/R.name
DEST='/Game/Characters/ModularOutfit20260924/BareSkinV10'
receipt=dict(saved=[],runtime_tested=False)
E=u.EditorAssetLibrary; L=u.MaterialEditingLibrary; A=u.AssetToolsHelpers.get_asset_tools()
if not (W/'material_job.json').exists():
    if E.does_directory_exist(DEST) and E.list_assets(DEST): raise RuntimeError('Unowned V10 folder')
    (W/'material_job.json').write_text(json.dumps(dict(destination=DEST)))
def save(asset):
    if not E.save_loaded_asset(asset, False): raise RuntimeError('Cannot save ' + asset.get_path_name())
    receipt['saved'].append(asset.get_path_name())


def texture(name, srgb, compression):
    task = u.AssetImportTask(); task.filename = str(R / 'Textures' / (name + '.png')); task.destination_path = DEST + '/Textures'
    task.destination_name = name; task.automated = True; task.replace_existing = True; task.save = False; task.factory = u.TextureFactory()
    A.import_asset_tasks([task]); tex = u.load_asset(DEST + '/Textures/' + name)
    if not tex: raise RuntimeError('Texture import failed ' + name)
    tex.set_editor_property('srgb', srgb); tex.set_editor_property('compression_settings', compression)
    tex.set_editor_property('lod_group', u.TextureGroup.TEXTUREGROUP_CHARACTER)
    tex.set_editor_property('max_texture_size',2048 if not srgb else 4096)
    if not srgb:tex.set_editor_property('compression_no_alpha',False)
    if compression == u.TextureCompressionSettings.TC_NORMALMAP: tex.set_editor_property('flip_green_channel', False)
    save(tex); return tex


colour = texture('T_BareSkinV10_Colour', True, u.TextureCompressionSettings.TC_DEFAULT)
normal = texture('T_BareSkinV10_Normal', False, u.TextureCompressionSettings.TC_NORMALMAP)
masks = texture('T_BareSkinV10_Masks', False, u.TextureCompressionSettings.TC_MASKS)

# ---------------------------------------------------------------- scatter profile + material
profile = u.load_asset(DEST + '/SSP_BareSkinV10') if E.does_asset_exist(DEST+'/SSP_BareSkinV10') else None
if not profile:
    profile = A.duplicate_asset('SSP_BareSkinV10', DEST, u.load_asset('/Game/Characters/ModularOutfit20260924/BareSkinV9M4/SSP_M4SkinV9'))
st = profile.get_editor_property('settings'); st.set_editor_property('mean_free_path_distance', .198)
profile.set_editor_property('settings', st); save(profile)
mat = u.load_asset(DEST + '/M_BareSkinV10') if E.does_asset_exist(DEST + '/M_BareSkinV10') else A.create_asset('M_BareSkinV10', DEST, u.Material, u.MaterialFactoryNew())
L.delete_all_material_expressions(mat)


def node(cls, **props):
    n = L.create_material_expression(mat, cls)
    for k, v in props.items(): n.set_editor_property(k, v)
    return n


def scalar(name, value): return node(u.MaterialExpressionScalarParameter, parameter_name=name, default_value=value)


def sample(name, tex, kind): return node(u.MaterialExpressionTextureSampleParameter2D, parameter_name=name, texture=tex, sampler_type=kind)


code = (R / 'skin_v10.hlsl').read_text()
inputs = {'Colour': (sample('SkinColour', colour, u.MaterialSamplerType.SAMPLERTYPE_COLOR), 'RGB'),
          'NormalSample': (sample('SkinNormal', normal, u.MaterialSamplerType.SAMPLERTYPE_NORMAL), 'RGB'),
          'Masks': (sample('SkinMasks', masks, u.MaterialSamplerType.SAMPLERTYPE_MASKS), 'RGBA'),
          'Tint': (node(u.MaterialExpressionVectorParameter, parameter_name='SkinTint', default_value=u.LinearColor(1, 1, 1, 1)), 'RGB'),
          'SkinChroma': (scalar('SkinChroma', .97), ''), 'NormalStrength': (scalar('NormalStrength', 1.20), ''), 'RoughnessScale': (scalar('RoughnessScale', 1.0), ''),
          'RoughnessOffset': (scalar('RoughnessOffset', 0.0), ''), 'SkinSpecular': (scalar('SkinSpecular', .31), ''),
          'CavitySpecular': (scalar('CavitySpecular', .7), ''), 'AOStrength': (scalar('AOStrength', .6), ''),
          'ScatterStrength': (scalar('ScatterStrength', .68), '')}
custom = node(u.MaterialExpressionCustom, code=code, output_type=u.CustomMaterialOutputType.CMOT_FLOAT3, description='M4 bare skin V9')
pins = []
for name in inputs:
    pin = u.CustomInput(); pin.set_editor_property('input_name', name); pins.append(pin)
custom.set_editor_property('inputs', pins)
outs = []
for name, kind in (('OutColour', u.CustomMaterialOutputType.CMOT_FLOAT3), ('OutRoughness', u.CustomMaterialOutputType.CMOT_FLOAT1),
                   ('OutSpecular', u.CustomMaterialOutputType.CMOT_FLOAT1), ('OutAO', u.CustomMaterialOutputType.CMOT_FLOAT1),
                   ('OutScatter', u.CustomMaterialOutputType.CMOT_FLOAT1)):
    o = u.CustomOutput(); o.set_editor_property('output_name', name); o.set_editor_property('output_type', kind); outs.append(o)
custom.set_editor_property('additional_outputs', outs)
for name, (expr, pin) in inputs.items():
    if not L.connect_material_expressions(expr, pin, custom, name): raise RuntimeError('Cannot connect ' + name)
for pin, prop in (('', u.MaterialProperty.MP_NORMAL), ('OutColour', u.MaterialProperty.MP_BASE_COLOR), ('OutRoughness', u.MaterialProperty.MP_ROUGHNESS),
                  ('OutSpecular', u.MaterialProperty.MP_SPECULAR), ('OutAO', u.MaterialProperty.MP_AMBIENT_OCCLUSION), ('OutScatter', u.MaterialProperty.MP_OPACITY)):
    if not L.connect_material_property(custom, pin, prop): raise RuntimeError('Cannot connect output ' + pin)
if not L.connect_material_property(node(u.MaterialExpressionConstant, r=0), '', u.MaterialProperty.MP_METALLIC): raise RuntimeError('metallic')
mat.set_editor_property('shading_model', u.MaterialShadingModel.MSM_SUBSURFACE_PROFILE)
mat.set_editor_property('subsurface_profile', profile)
L.set_material_usage(mat, u.MaterialUsage.MATUSAGE_SKELETAL_MESH); L.set_material_usage(mat, u.MaterialUsage.MATUSAGE_MORPH_TARGETS)
L.layout_material_expressions(mat)
errors = L.recompile_material(mat)
if errors: raise RuntimeError('Skin material compile failed: ' + str(errors))
save(mat)

for name,tint in [('MI_BareSkinV10',(1.,1.,1.)),('MI_Kaitlin_V10',(1.65,1.32,1.30))]:
    mi=u.load_asset(DEST+'/'+name) if E.does_asset_exist(DEST+'/'+name) else None
    if not mi:mi=A.create_asset(name,DEST,u.MaterialInstanceConstant,u.MaterialInstanceConstantFactoryNew())
    L.set_material_instance_parent(mi,mat)
    L.update_material_instance(mi)
    L.set_material_instance_vector_parameter_value(mi,'SkinTint',u.LinearColor(*tint,1.))
    L.update_material_instance(mi)
    actual=L.get_material_instance_vector_parameter_value(mi,'SkinTint')
    assert max(abs(a-b)for a,b in zip((actual.r,actual.g,actual.b),tint))<.0001,(name,str(actual))
    save(mi)
receipt['hashes']={n:hashlib.sha256((P/'Content'/(n.split('.')[0][6:]+'.uasset')).read_bytes()).hexdigest() for n in receipt['saved']}
(W/'materials.json').write_text(json.dumps(receipt,indent=1))
print('BARE10_MATERIALS',len(receipt['saved']),flush=True)
