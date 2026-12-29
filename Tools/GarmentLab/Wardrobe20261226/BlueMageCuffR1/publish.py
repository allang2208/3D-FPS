"""Blue robe FP-only materials. The Wardrobe sleeve meshes and original masters stay intact."""
from pathlib import Path
import json
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT / 'Tools/Build'))
import ue_python_queue
ue_python_queue.require_ue_ticket(__file__)
import unreal as u

E = u.EditorAssetLibrary
L = u.MaterialEditingLibrary
A = u.AssetToolsHelpers.get_asset_tools()
WARD = '/Game/Characters/ModularOutfit20260924/'
MAPS = WARD + 'BlueMageRobe20261018/FPSoftSleeves20261020/Textures/'
if Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve() != ROOT:
    raise RuntimeError('Expected main FPSGAME host')

def wire(src, dest, pin, out=''):
    if isinstance(src, tuple):
        src, out = src
    if not L.connect_material_expressions(src, out, dest, pin):
        raise RuntimeError(f'Cannot connect {out} to {pin} on {dest}')

def build(role, version, cut=None):
    recipe = 'BlueMageCuffR'+str(version)
    batch = cut['batch'] if cut else recipe
    out = WARD+'Wardrobe20261226/'+batch
    folder = HERE.parent / recipe
    soft = version >= 2
    draped = version == 3
    cuff, lining = role == 'Cuff', role == 'Lining'
    name = 'M_' + (cut['prefix'] if cut else batch) + '_' + role
    path = out + '/' + name
    if E.does_asset_exist(path):
        mat = u.load_asset(path)
        if not mat or E.get_metadata_tag(mat, 'CuffRecipe') != batch:
            raise RuntimeError('Unowned material ' + path)
        mat.modify()
        L.delete_all_material_expressions(mat)
    else:
        mat = A.create_asset(name, out, u.Material, u.MaterialFactoryNew())
    if not mat:
        raise RuntimeError(path)
    E.set_metadata_tag(mat, 'CuffRecipe', batch)
    cloth = not cut or cut['cloth']
    mat.set_editor_property('shading_model', u.MaterialShadingModel.MSM_CLOTH if cloth else u.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat.set_editor_property('use_material_attributes', True)
    mat.set_editor_property('max_world_position_offset_displacement', 2.5)
    mat.set_editor_property('used_with_skeletal_mesh', True)

    def node(kind, x, y, **props):
        n = L.create_material_expression(mat, getattr(u, 'MaterialExpression' + kind), x, y)
        for k, v in props.items():
            n.set_editor_property(k, v)
        return n

    def shader(label, code, inputs, size, x, y, smooth_output=False):
        expr = node('Custom', x, y, description=label, code=code,
                    output_type=getattr(u.CustomMaterialOutputType, 'CMOT_FLOAT' + str(size)))
        pins = []
        for key in inputs:
            ci = u.CustomInput()
            ci.set_editor_property('input_name', key)
            pins.append(ci)
        expr.set_editor_property('inputs', pins)
        if smooth_output:
            slope = u.CustomOutput()
            slope.set_editor_property('output_name', 'FoldSlopeWS')
            slope.set_editor_property('output_type', u.CustomMaterialOutputType.CMOT_FLOAT3)
            expr.set_editor_property('additional_outputs', [slope])
        for k, val in inputs.items():
            wire(val, expr, k)
        return expr

    attrs = node('MakeMaterialAttributes', 1380, 40)
    wp = node('WorldPosition', -2250, 120, world_position_shader_offset=
              u.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS)
    rel = node('Subtract', -1980, 140)
    wire(wp, rel, 'A')
    wire(node('ActorPositionWS', -2250, 260), rel, 'B')
    vc = node('VertexColor', -1850, 350)

    def data(i):
        x, y = -1820, 560 + i*206
        v = node('VectorParameter', x, y, parameter_name='SleeveSection'+str(i),
                 default_value=u.LinearColor(0, 0, 0, 0), use_custom_primitive_data=True,
                 primitive_data_index=i*4)
        a = node('AppendVector', x+300, y)
        wire(v, a, 'A', 'RGB')
        wire(v, a, 'B', 'A')
        return a

    packed = [data(i) for i in range(9)]
    if draped:
        rest_normal = node('VertexNormalWS', -1850, 448)
    frames = []
    for frame in range(2):
        y = 560+frame*1200
        inputs = dict(RelPos=rel, Mask=vc)
        for j, side in enumerate(('Left', 'Right')):
            for k, prop in enumerate(('Lag', 'Anchor', 'Axis')):
                tag = 'Cuff'+prop+('Previous' if frame else '')+side
                v = node('VectorParameter', -1130+j*320, y+k*218, parameter_name=tag,
                         default_value=u.LinearColor(int(prop=='Axis'), 0, 0, 0))
                if soft:
                    rgba = node('AppendVector', -714+j*120, y+k*218+85)
                    wire(v, rgba, 'A', 'RGB')
                    wire(v, rgba, 'B', 'A')
                    inputs[prop+side[0]] = rgba
                else:
                    inputs[prop+side[0]] = (v, 'RGB')
            if draped:
                tag = 'CuffWave'+('Previous' if frame else '')+side
                modes = node('VectorParameter', -1130+j*320, y+678, parameter_name=tag,
                             default_value=u.LinearColor(0, 0, 0, 0))
                rgba = node('AppendVector', -710+j*120, y+755)
                wire(modes, rgba, 'A', 'RGB')
                wire(modes, rgba, 'B', 'A')
                inputs['Wave'+side[0]] = rgba
        if draped:
            inputs['RestNormal'] = rest_normal
        for i, key in enumerate(('L0', 'L1', 'R0', 'R1')):
            inputs[key] = packed[frame*4+i]
        inputs['Extra'] = packed[8]
        code = (folder / 'cuff_motion.hlsl').read_text(encoding='utf8')
        if frame:
            code = code.replace('Extra.y : Extra.x', 'Extra.w : Extra.z')
        frames.append(shader('Robe sleeve '+('previous' if frame else 'current'),
                             code, inputs, 4 if soft else 3, -400, y, smooth_output=draped))
    if draped:
        slope = node('VertexInterpolator', 82, 250)
        wire(frames[0], slope, '', 'FoldSlopeWS')
    if soft:
        occlusion = node('ComponentMask', -98, 124, r=False, g=False, b=False, a=True)
        wire(frames[0], occlusion, '')
        crease = node('VertexInterpolator', 198, 124)
        wire(occlusion, crease, '')
        for i in range(2):
            rgb = node('ComponentMask', -139, 556+i*1200, r=True, g=True, b=True, a=False)
            wire(frames[i], rgb, '')
            frames[i] = rgb
    pfs = node('PreviousFrameSwitch', 80, 870)
    wire(frames[0], pfs, 'Current Frame')
    wire(frames[1], pfs, 'Previous Frame')
    wire(pfs, attrs, 'WorldPositionOffset')
    shift = node('VertexInterpolator', 0, 375)
    wire(frames[0], shift, '')
    surface = folder if draped else HERE
    gradients = dict(LocalPos=rel, Shift=shift)
    if draped:
        gradients['SmoothSlope'] = slope
    change = shader('Fold slope', (surface/'fold_normal.hlsl').read_text(encoding='utf8'),
                    gradients, 3, 325, 300)
    tangent = node('Transform', 602, 274,
                   transform_source_type=u.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_WORLD,
                   transform_type=u.MaterialVectorCoordTransform.TRANSFORM_TANGENT)
    wire(change, tangent, '')
    tiles = cut['tiles'] if cut else (0.5 if cuff else 1.,1.)
    uv = node('TextureCoordinate', -1910, -830, u_tiling=tiles[0], v_tiling=tiles[1])
    def tex(channel, sampler, y):
        ref = MAPS+'T_RobeSoft'+('Cuff' if cuff else 'Twill')+'_'+channel
        if cut:
            ref = cut['texture']+'_'+dict(BaseColor='BC',Normal='N',ORM='ORM')[channel]
        texture = u.load_asset(ref)
        if not texture:
            raise RuntimeError(ref)
        sample = node('TextureSample', -1480, y, texture=texture,
                      sampler_type=getattr(u.MaterialSamplerType,'SAMPLERTYPE_'+sampler))
        wire(uv, sample, 'UVs')
        return sample

    bc = tex('BaseColor', 'COLOR', -1370)
    orm = tex('ORM', 'MASKS', -990)
    normal = tex('Normal', 'NORMAL', -610)
    weave = (surface/'weave.hlsl').read_text(encoding='utf8')
    thread_count = cut['threads'] if cut else ((160.,64.) if cuff else (128.,128.))
    weave = weave.replace('THREADS_U', str(thread_count[0]))
    weave = weave.replace('THREADS_V', str(thread_count[1]))
    # The non-blue embroidery maps already contain their own border rails.
    weave = weave.replace('CUFF_BRAID', str(int(cuff and not cut)))
    fibers = dict(UV=uv, MetalMask=(orm,'B'))
    if draped:
        fibers['FoldDepth'] = crease
    detail = shader('Twill and braid', weave, fibers, 4, -735,-956)
    tint = 'float3(0.28,0.32,0.40)' if lining else 'float3(1,1,1)'
    pigment = dict(Dye=(bc,'RGB'), Detail=detail)
    modulation = ''
    if soft:
        pigment['FoldDepth'] = crease
        modulation = '*(1.0-FoldDepth)'
    dye = cut['dye'] if cut else 'Dye*'+tint
    color = shader('Ply shading', 'return ('+dye+')*Detail.z'+modulation+';',
                   pigment,3,115,-1340)
    wire(color,attrs,'BaseColor')
    n = shader('Deformed twill normal',
               'return normalize(TexNormal+float3(Detail.xy,0.0)+Slope);',
               dict(TexNormal=(normal,'RGB'), Detail=detail, Slope=tangent), 3, 929,-100)
    wire(n,attrs,'Normal')
    rough_base = cut['rough'] if cut else ('0.94' if lining else 'SurfaceRough')
    rough = shader('Thread roughness',
                   'return clamp('+rough_base+'+Detail.w,'+('0.18' if cut else '0.30')+',0.98);',
                   dict(SurfaceRough=(orm,'G'), Detail=detail), 1, 640,-700)
    wire(rough,attrs,'Roughness')
    if cut:
        metal = node('Multiply',750,-830,const_b=cut['metal'])
        wire(orm,metal,'A','B')
        wire(metal,attrs,'Metallic')
    else:
        wire(orm,attrs,'Metallic','B')
    if soft:
        ao = shader('Fold occlusion','return AO*(1.0-0.62*saturate(FoldDepth));',
                    dict(AO=(orm,'R'),FoldDepth=crease),1,618,-342)
        wire(ao,attrs,'AmbientOcclusion')
    else:
        wire(orm,attrs,'AmbientOcclusion','R')
    wire(node('Constant',900,-535,r=cut['spec'] if cut else (0.14 if lining else 0.22)),attrs,'Specular')
    if cloth:
        if cut:
            fuzz = node('Constant',610,-930,r=cut['fuzz'])
        else:
            fuzz = shader('Fiber scattering', 'return (1.0-saturate(MetalMask/0.68))*'+
                          ('0.15;' if lining else '0.23;' if cuff else '0.30;'),
                          dict(MetalMask=(orm,'B')), 1, 610,-930)
        wire(fuzz,attrs,'ClearCoat')
        fcol = node('Multiply',835,-1160,const_b=0.45 if cut else 0.62)
        wire(color,fcol,'A')
        wire(fcol,attrs,'SubsurfaceColor')
    if not L.connect_material_property(attrs, '', u.MaterialProperty.MP_MATERIAL_ATTRIBUTES):
        raise RuntimeError('Material attributes ' + name)
    errors = L.recompile_material(mat)
    if errors:
        raise RuntimeError(str(errors))
    return mat

def publish(version):
    batch = 'BlueMageCuffR'+str(version)
    receipt = ROOT / 'Saved' / batch / 'materials.json'
    receipt.parent.mkdir(exist_ok=True,parents=True)
    materials = [build(r,version) for r in ('Fabric', 'Cuff', 'Lining')]
    saved = []
    for asset in materials:
        if not E.save_loaded_asset(asset, False):
            raise RuntimeError('Could not save '+asset.get_path_name())
        saved.append(asset.get_path_name())
        u.log('BLUE_CUFF_SAVED '+saved[-1])
    receipt.write_text(json.dumps(dict(materials=saved, meshes_modified=0, runtime_tested=False),indent=2),
                       encoding='utf8')

if __name__ == '__main__':
    publish(1)
