from pathlib import Path
import unreal as u
import math
exec((Path(__file__).parent/"common.py").read_text(encoding="utf8"))
exec((recipe.parent/"PlanA20/lib.py").read_text(encoding="utf8"))
folder=out+"/Meshes"
materials=out+"/Materials"
for d in [folder,materials]:lib.make_directory(d)
mesh_sub=u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
kit=json.loads((src/"kit.json").read_text())
products={};record={}
def save_part(obj):
    save(obj)
    path=obj.get_path_name().split('.')[0]
    products[obj.get_name()]=path
    print('HM40 SAVED',path,flush=True)
def box_mm(x0: float, y0: float, z0: float, x1: float, y1: float, z1: float) -> dict:
    return {"center": ((x0 + x1) * 0.5, (y0 + y1) * 0.5, (z0 + z1) * 0.5), "size": (abs(x1 - x0), abs(y1 - y0), abs(z1 - z0))}


def apply_kbox_collisions(sm: u.StaticMesh, colliders: list[dict]) -> None:
    sm.modify()
    mesh_sub.remove_collisions(sm)
    body=sm.get_editor_property('body_setup')
    agg = body.get_editor_property("agg_geom")
    boxes = []
    for col in colliders:
        box = u.KBoxElem()
        c, s = col["center"], col["size"]
        box.set_editor_property("center", u.Vector(float(c[0]), float(c[1]), float(c[2])))
        box.set_editor_property("x", float(s[0]))
        box.set_editor_property("y", float(s[1]))
        box.set_editor_property("z", float(s[2]))
        pitch, yaw, roll = float(col.get("pitch", 0.0)), float(col.get("yaw", 0.0)), float(col.get("roll", 0.0))
        if abs(pitch) > 0.01 or abs(yaw) > 0.01 or abs(roll) > 0.01:
            box.set_editor_property("rotation", u.Rotator(pitch=pitch, yaw=yaw, roll=roll))
        boxes.append(box)
    agg.set_editor_property("box_elems", boxes)
    body.set_editor_property("agg_geom", agg)
    body.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX)
    sm.set_editor_property("body_setup", body)



def scan(m,folder_name,suffix,y):
    texture=must('/Game/UnrealNormandy/Textures/T_'+folder_name+'_'+suffix)
    cs=texture.get_editor_property('compression_settings')
    s=u.MaterialSamplerType
    sampler=s.SAMPLERTYPE_COLOR if texture.get_editor_property('srgb') else s.SAMPLERTYPE_LINEAR_COLOR
    if cs==u.TextureCompressionSettings.TC_NORMALMAP:sampler=s.SAMPLERTYPE_NORMAL
    if cs==u.TextureCompressionSettings.TC_MASKS:sampler=s.SAMPLERTYPE_MASKS
    if texture.get_editor_property('virtual_texture_streaming'):raise RuntimeError('Virtual texture '+texture.get_name())
    return expression(m,u.MaterialExpressionTextureObject,-1090,y,texture=texture,sampler_type=sampler)

def material(name,flow=False):
    path=materials+'/'+name
    clean(path)
    if lib.does_asset_exist(path):
        m=must(path);m.modify();ed.delete_all_material_expressions(m)
    else:m=tools.create_asset(name,materials,u.Material,u.MaterialFactoryNew())
    m.set_editor_property('blend_mode',u.BlendMode.BLEND_TRANSLUCENT if flow else u.BlendMode.BLEND_OPAQUE)
    m.set_editor_property('two_sided',not flow)
    m.set_editor_property('shading_model',u.MaterialShadingModel.MSM_DEFAULT_LIT)
    m.set_editor_property('used_with_instanced_static_meshes',True)
    if not flow:m.set_editor_property('used_with_nanite',True)
    wp=expression(m,u.MaterialExpressionWorldPosition,-1740,625)
    wp.set_editor_property('world_position_shader_offset',u.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS)
    tp=u.MaterialPositionTransformSource
    lp=expression(m,u.MaterialExpressionTransformPosition,-1350,625,transform_source_type=tp.TRANSFORMPOSSOURCE_WORLD,transform_type=tp.TRANSFORMPOSSOURCE_INSTANCE)
    if not ed.connect_material_expressions(wp,'',lp,''):raise RuntimeError("Local space")
    ins={'Profile':expression(m,u.MaterialExpressionTextureCoordinate,-1050,-330,coordinate_index=2),'LocalCm':lp}
    typ=u.CustomMaterialOutputType
    mp=u.MaterialProperty
    pins={'return':mp.MP_BASE_COLOR}
    if flow:
        ins.update(Clock=expression(m,u.MaterialExpressionTime,-1030,75),CameraDir=expression(m,u.MaterialExpressionCameraVectorWS,-1010,212),
                   NormalWS=expression(m,u.MaterialExpressionVertexNormalWS,-1100,380))
        pins.update(Opacity=mp.MP_OPACITY,Glow=mp.MP_EMISSIVE_COLOR)
    else:
        ins.update(UV=expression(m,u.MaterialExpressionTextureCoordinate,-1090,-640),
                   Tint=expression(m,u.MaterialExpressionTextureCoordinate,-1090,-474,coordinate_index=1),
                   Scan=scan(m,'StoneSurface_00A','BaseColor',-160),NMap=scan(m,'StoneSurface_00A','Normal',55),
                   PackedMap=scan(m,'StoneSurface_00A','RHAOM',270),Wet=wetness(m))
        pins.update(OutNormal=mp.MP_NORMAL,OutRough=mp.MP_ROUGHNESS,OutSpec=mp.MP_SPECULAR,OutMetal=mp.MP_METALLIC,OutAO=mp.MP_AMBIENT_OCCLUSION)
    file='flow.ush' if flow else 'surface.ush'
    c=expression(m,u.MaterialExpressionCustom,-438,-295,code=(recipe/file).read_text(encoding='utf8'),output_type=typ.CMOT_FLOAT3)
    outputs=[]
    for key in list(pins)[1:]:
        item=u.CustomOutput()
        item.set_editor_property('output_name',key)
        item.set_editor_property('output_type',typ.CMOT_FLOAT3 if key in ('OutNormal','Glow') else typ.CMOT_FLOAT1)
        outputs.append(item)
    c.set_editor_property('additional_outputs',outputs)
    connect_inputs(c,ins)
    for pin,prop in pins.items():
        if not ed.connect_material_property(c,pin,prop):raise RuntimeError(pin)
    errors=ed.recompile_material(m)
    if errors:raise RuntimeError(str(errors))
    save_part(m);return m
def copy_asset(obj,name):
    path=materials+'/'+name
    clean(path)
    new=must(path) if lib.does_asset_exist(path) else lib.duplicate_asset(obj.get_path_name().split('.')[0],path)
    if not new:raise RuntimeError(path)
    new.modify();return new
def water():
    fountain=must('/Game/Props/RomanFountain20260917/Materials/MIC_FountainWaveWater')
    base=fountain.get_base_material()
    if base.get_name()!='M_FountainWaveWaterV3' or base.get_editor_property("shading_model")!=u.MaterialShadingModel.MSM_SINGLE_LAYER_WATER:
        raise RuntimeError('Unexpected Clearwater parent')
    parent=copy_asset(base,'M_HM_A40_Clearwater')
    mp=u.MaterialProperty.MP_NORMAL
    normal=ed.get_material_property_input_node(parent,mp)
    if str(normal.get_editor_property('desc'))!='HM40_Impacts':
        n=expression(parent,u.MaterialExpressionCustom,-310,1830,desc='HM40_Impacts',
              code=(recipe/'ripple.ush').read_text(encoding='utf8'),output_type=u.CustomMaterialOutputType.CMOT_FLOAT3)
        connect_inputs(n,{'Existing':normal,'GridUV':expression(parent,u.MaterialExpressionTextureCoordinate,-700,1870),
                          'Clock':expression(parent,u.MaterialExpressionTime,-700,2050)})
        if not ed.connect_material_property(n,'',mp):raise RuntimeError('Water normals')
    else:normal.set_editor_property('code',(recipe/'ripple.ush').read_text(encoding='utf8'))
    errors=ed.recompile_material(parent)
    if errors:raise RuntimeError(str(errors))
    save_part(parent)
    pool=copy_asset(fountain,'MI_HM_A40_ReceivingPool')
    ed.set_material_instance_parent(pool,parent)
    settings=dict(WaveHeight=.23,NormalSlope=1.04,FountainScale=1.,Wave1Length=44.,Wave1Amp=.43,Wave1Speed=1.04,
        Wave2Length=23.,Wave2Amp=.23,Wave2Speed=1.38,NoiseStrength=.135,NoiseScale=34.,NoiseSpeed=.074,
        RippleStrength=0.,NativeWaveScale=.145,NativeCausticPatchCm=84.,NativeCausticStrength=.24)
    params=set(map(str,ed.get_scalar_parameter_names(parent)))
    if not {'NativeWaveScale','WaveHeight','NativeCausticPatchCm'}.issubset(params):raise RuntimeError(str(params))
    for k,v in settings.items():
        if k in params:ed.set_material_instance_scalar_parameter_value(pool,k,v)
    for k,v in [('NativeAbsorptionPerCm',(.004,.00074,.00088,0)),('NativeScatteringPerCm',(.00028,.00052,.00068,0))]:
        ed.set_material_instance_vector_parameter_value(pool,k,u.LinearColor(*v))
    ed.update_material_instance(pool);save_part(pool)
    return pool
def boxes(key):
    b=[]
    if key=='spring_steps':
        b.append(box_mm(-340,-340,-74,340,340,-65))
        for j in range(4):
            outer=500-j*40;inner=outer-40;z=-13.5*j
            for s in [-1,1]:
                b.extend([box_mm(s*inner,-outer,-74,s*outer,outer,z),box_mm(-inner,s*inner,-74,inner,s*outer,z)])
    elif key=='spring_font':
        # Four rotated rectangles tile each regular octagon without filling the pool.
        for r,z0,z1 in [(84,-67,-43),(62,-43,-22),(49,-22,18),(87,18,34),(110,34,89),(120,89,107.5)]:
            w=r*math.tan(math.pi/8.)
            for a in range(0,180,45):
                q=box_mm(-r,-w,z0,r,w,z1);q['yaw']=a;b.append(q)
    return b
stone=material('M_HM_A40_Court')
flow=material('M_HM_A40_Waterfall',True)
pool=water()
mapping={'spring_flow':flow,'spring_pool':pool,'spring_bowl':must(hm+'/PlanA32/Materials/MI_HM_A32_ClearwaterFont')}
for key,meta in kit.items():
    name=meta['name'];path=folder+'/'+name
    clean(path)
    sm=must(path) if lib.does_asset_exist(path) and os.getenv('HM40_REIMPORT')!='1' else import_piece(name)
    sm.modify()
    sm.set_material(0,mapping.get(key,stone))
    b=boxes(key)
    if b:apply_kbox_collisions(sm,b)
    else:mesh_sub.remove_collisions(sm)
    ns=sm.get_editor_property('nanite_settings')
    ns.enabled=key not in mapping
    if ns.enabled:
        ns.explicit_tangents=True
        ns.fallback_target=u.NaniteFallbackTarget.PERCENT_TRIANGLES
        ns.fallback_percent_triangles=.22
    sm.set_editor_property('nanite_settings',ns)
    if key=='spring_flow' and mesh_sub.get_lod_count(sm)==1:
        sub=mesh_sub
        lod(sm,False)
    import runpy
    runpy.run_path(str(Path(__file__).resolve().parents[3]/'Fluids/HedgeWaterCloseout/mesh_policy.py'))['apply'](sm)
    save_part(sm)
    bounds=sm.get_bounding_box()
    record[key]=dict(mesh=path,boxes=len(b),mat=sm.get_material(0).get_path_name(),nanite=ns.enabled,
        lo=[bounds.min.x,bounds.min.y,bounds.min.z],hi=[bounds.max.x,bounds.max.y,bounds.max.z])
receipt('slots',record);receipt('packages',products)
print('HM40 COMPLETE',len(record),len(products),flush=True)
