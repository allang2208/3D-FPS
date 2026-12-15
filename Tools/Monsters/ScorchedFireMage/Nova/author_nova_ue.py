"""Create the dedicated Pavel nova packages. No edits to shared spells."""
import json
import math
import os
from pathlib import Path
import unreal as ue

MAT = ue.MaterialEditingLibrary
LIB = ue.EditorAssetLibrary
TOOLS = ue.AssetToolsHelpers.get_asset_tools()
DEST = '/Game/Monsters/ScorchedFireMage/Nova'
HERE = Path(__file__).resolve().parent
SOURCE = Path(os.environ['PAVEL_FIELD_SOURCE'])
OUT = Path(os.environ['PAVEL_AUTHOR_OUT'])
OUTPUTS = []


def save(obj):
    obj.modify()
    if not LIB.save_loaded_asset(obj, False):
        raise RuntimeError('Cannot save ' + obj.get_path_name())
    OUTPUTS.append(obj.get_path_name())
    print('NOVA_SAVED', OUTPUTS[-1], flush=True)


def bake_field():
    name = 'T_Pavel_NovaLattice'
    path = DEST + '/' + name
    if not LIB.does_asset_exist(path) or os.getenv('PAVEL_REIMPORT') == '1':
        task = ue.AssetImportTask()
        task.filename = str(SOURCE / (name + '.png'))
        task.destination_path = DEST
        task.destination_name = name
        task.automated = True
        task.replace_existing = True
        task.save = False
        TOOLS.import_asset_tasks([task])
        tex = LIB.load_asset(path)
        tex.set_editor_property('srgb', False)
        tex.set_editor_property('compression_settings', ue.TextureCompressionSettings.TC_BC7)
        tex.set_editor_property('filter', ue.TextureFilter.TF_TRILINEAR)
        tex.set_editor_property('lod_group', ue.TextureGroup.TEXTUREGROUP_EFFECTS)
        tex.set_editor_property('never_stream', False)
        save(tex)
    else:
        tex = LIB.load_asset(path)
        OUTPUTS.append(tex.get_path_name())
    return tex


def shader(kind, field, arc):
    name = 'M_Pavel_Nova' + kind.title()
    path = DEST + '/' + name
    obj = LIB.load_asset(path) if LIB.does_asset_exist(path) else TOOLS.create_asset(name, DEST, ue.Material, ue.MaterialFactoryNew())
    MAT.delete_all_material_expressions(obj)
    obj.set_editor_property('blend_mode', ue.BlendMode.BLEND_ADDITIVE if kind in ('seal','impact') else ue.BlendMode.BLEND_TRANSLUCENT)
    obj.set_editor_property('shading_model', ue.MaterialShadingModel.MSM_UNLIT)
    obj.set_editor_property('two_sided', kind != 'shard')
    obj.set_editor_property('disable_depth_test', False)
    obj.set_editor_property('enable_responsive_aa', True)
    obj.set_editor_property('output_translucent_velocity', False)
    obj.set_editor_property('translucency_pass', ue.MaterialTranslucencyPass.MTP_BEFORE_DOF)
    if kind == 'shard':
        MAT.set_base_material_usage(obj, ue.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES, True)

    def node(cls, x, y, **options):
        n = MAT.create_material_expression(obj, cls, x, y)
        for k, v in options.items():
            n.set_editor_property(k, v)
        return n

    def link(a, b, pin):
        if isinstance(pin, int):
            pin = str(MAT.get_material_expression_input_names(b)[pin])
        if not MAT.connect_material_expressions(a, '', b, pin):
            raise RuntimeError('Cannot wire ' + str(pin))

    white = node(ue.MaterialExpressionConstant3Vector, -1320, 380, constant=ue.LinearColor(1,1,1,1))
    inv = node(ue.MaterialExpressionEyeAdaptationInverse, -1020, 380)
    link(white, inv, 'LightValueInput')
    nodes = {
        'UV': node(ue.MaterialExpressionTextureCoordinate, -1020, -520),
        'Field': node(ue.MaterialExpressionTextureObject, -1020, -360, texture=field),
        'Charge': node(ue.MaterialExpressionScalarParameter, -1020, -120, parameter_name='Charge', default_value=.88),
        'Burst': node(ue.MaterialExpressionScalarParameter, -1020, 20, parameter_name='Burst', default_value=-1.),
        'DepthCM': node(ue.MaterialExpressionPixelDepth, -1020, 175),
        'Inv': inv,
    }
    if kind in ('veil', 'seal', 'impact'):
        nodes['Arc'] = node(ue.MaterialExpressionTextureObject, -1020, 620, texture=arc)
    if kind in ('veil', 'shard'):
        nodes['Sight'] = node(ue.MaterialExpressionCameraVectorWS, -1020, 910)
    if kind == 'shard':
        nodes['VNorm'] = node(ue.MaterialExpressionVertexNormalWS, -1020, 1060)
    pins = []
    for k in nodes:
        pin = ue.CustomInput()
        pin.set_editor_property('input_name', k)
        pins.append(pin)
    block = node(ue.MaterialExpressionCustom, -610, -140, inputs=pins,
                 code=(HERE / (kind + '.hlsl')).read_text(encoding='utf8'),
                 description=name, output_type=ue.CustomMaterialOutputType.CMOT_FLOAT4)
    for key, src in nodes.items():
        link(src, block, key)
    color = node(ue.MaterialExpressionComponentMask, -305, -110, r=True,g=True,b=True,a=False)
    alpha = node(ue.MaterialExpressionComponentMask, -425, 195, r=False,g=False,b=False,a=True)
    link(block, color, 0)
    link(block, alpha, 0)
    if kind in ('veil', 'wave', 'breaker'):
        fade = node(ue.MaterialExpressionDepthFade, -202, 187, fade_distance_default=14. if kind == 'veil' else 22.)
        link(alpha, fade, 0)
        alpha = fade
    MAT.connect_material_property(color, '', ue.MaterialProperty.MP_EMISSIVE_COLOR)
    MAT.connect_material_property(alpha, '', ue.MaterialProperty.MP_OPACITY)
    errors = MAT.recompile_material(obj)
    if errors:
        raise RuntimeError(name + ' compilation failed ' + str(list(errors)))
    save(obj)
    return obj


def write_shape(name, verts, uv, tris, mat):
    path = DEST + '/SM_Pavel_Nova' + name
    if LIB.does_asset_exist(path) and os.getenv('PAVEL_REMESH') != '1':
        OUTPUTS.append(LIB.load_asset(path).get_path_name())
        return
    mesh = ue.DynamicMesh()
    buffers = ue.GeometryScriptSimpleMeshBuffers(vertices=[ue.Vector(*v) for v in verts],
        uv0=[ue.Vector2D(*v) for v in uv], triangles=[ue.IntVector(*v) for v in tris])
    ue.GeometryScript_MeshEdits.append_buffers_to_mesh(mesh, buffers, 0, True)
    if LIB.does_asset_exist(path):
        asset = LIB.load_asset(path)
        _, status = ue.GeometryScript_AssetUtils.copy_mesh_to_static_mesh(mesh, asset,
            ue.GeometryScriptCopyMeshToAssetOptions(enable_recompute_normals=True, enable_recompute_tangents=True),
            ue.GeometryScriptMeshWriteLOD())
    else:
        asset, status = ue.GeometryScript_NewAssetUtils.create_new_static_mesh_asset_from_mesh(mesh, path,
            ue.GeometryScriptCreateNewStaticMeshAssetOptions(enable_recompute_normals=True,
                enable_recompute_tangents=True, enable_collision=False))
    if status != ue.GeometryScriptOutcomePins.SUCCESS:
        raise RuntimeError('Cannot create ' + path)
    asset.set_material(0, mat)
    save(asset)


def dome(mat):
    verts, uv, tris = [(0,0,100)], [(.5,.5)], []
    segs, levels = 112, 34
    for i in range(1, levels+1):
        v = i / levels
        zenith = v * math.pi * .5
        for j in range(segs):
            x, y = math.cos(math.tau*j/segs), math.sin(math.tau*j/segs)
            verts.append((100*x*math.sin(zenith), 100*y*math.sin(zenith), 100*math.cos(zenith)))
            uv.append((.5+.487*v*x, .5+.487*v*y))
            k, n = 1+(i-1)*segs+j, 1+(i-1)*segs+(j+1)%segs
            if i == 1:
                tris.append((0,n,k))
            else:
                tris += [(k-segs,n-segs,n),(k-segs,n,k)]
    write_shape('Dome', verts, uv, tris, mat)


def wake(mat):
    # Narrow skirt and swept-back crest. Ripple wavelengths close around the circumference.
    verts, uv, tris = [], [], []
    segs = 192
    for j, (v, r, z) in enumerate([(0.,61.,.7),(.30,76.,5.),(.52,84.,17.),(.74,93.,49.),
                                    (.82,97.,54.),(.90,99.,29.),(1.,100.,2.)]):
        for i in range(segs+1):
            a = i*math.tau/segs
            rr = r*(1+.011*math.sin(13*a)+.005*math.sin(33*a+.4))
            verts.append((rr*math.cos(a),rr*math.sin(a),z*(1+.15*math.cos(a*9)+.11*math.sin(a*21))))
            uv.append((i*6./segs,v))
            k, n = j*(segs+1)+i, (j-1)*(segs+1)+i
            if i and j:
                tris += [(n-1,n,k),(n-1,k,k-1)]
    write_shape('Wake', verts, uv, tris, mat)


def shard(mat):
    # A closed one-centimetre tile with cut corners, bevels and raised central facets.
    verts, uv, tris = [], [], []
    outline = [(-.38,-.5),(.405,-.5),(.5,-.405),(.5,.35),(.35,.5),(-.42,.5),(-.5,.42),(-.5,-.38)]
    for j, (scale,z) in enumerate([(.80,-.065),(1.,-.018),(1.,.018),(.82,.065)]):
        for i,(x,y) in enumerate(outline):
            verts.append((x*scale,y*scale,z))
            uv.append((x*scale+.5,y*scale+.5))
            k,n = j*8+i,j*8+(i+1)%8
            if j:
                tris += [(k-8,n,n-8),(k-8,k,n)]
    for base, z, sign in [(0,-.094,1),(24,.094,-1)]:
        verts.append((.065,-.07,z))
        uv.append((.565,.43))
        for i in range(8):
            tris.append((len(verts)-1,base+i,base+(i+sign)%8))
    write_shape('Scale', verts, uv, tris, mat)


def main():
    OUT.mkdir(exist_ok=True, parents=True)
    LIB.make_directory(DEST)
    field = bake_field()
    glyphs = LIB.load_asset('/Game/Skills/AbsoluteZero/T_AbsoluteZeroArcaneV3')
    if not field or not glyphs:
        raise RuntimeError('Missing nova field or arcane atlas')
    mats = {key:shader(key,field,glyphs) for key in ('veil','seal','wave','shard')}
    dome(mats['veil'])
    wake(mats['wave'])
    shard(mats['shard'])
    (OUT / 'nova.json').write_text(json.dumps(dict(saved=OUTPUTS, source=str(SOURCE),
        project=ue.Paths.project_dir(), gameplay_tested=False), indent=2), encoding='utf8')
    print('PAVEL_VEIL_AUTHORED', len(OUTPUTS), flush=True)


if __name__ == '__main__':
    main()
