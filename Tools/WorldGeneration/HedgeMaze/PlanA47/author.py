"""Import the original T6 dial, with compact collision and per-face finishes."""
from pathlib import Path
import unreal as u
exec((Path(__file__).parent/'common.py').read_text(encoding='utf8'))
exec((recipe.parent/'PlanA20/lib.py').read_text(encoding='utf8'))
folder=out+'/Meshes'
materials=out+'/Materials'
for d in (folder,materials):lib.make_directory(d)
mp=u.MaterialProperty
typ=u.CustomMaterialOutputType
products={};entries={};settings={}
def save_part(obj):
    save(obj)
    path=obj.get_path_name().split('.')[0]
    products[obj.get_name()]=path
    print('HM47 SAVED',path,flush=True)
def texref(m,path,y):
    im=must(path)
    cs=im.get_editor_property('compression_settings')
    s=u.MaterialSamplerType
    sampler=s.SAMPLERTYPE_COLOR if im.get_editor_property('srgb') else s.SAMPLERTYPE_LINEAR_COLOR
    if cs==u.TextureCompressionSettings.TC_NORMALMAP:sampler=s.SAMPLERTYPE_NORMAL
    if cs==u.TextureCompressionSettings.TC_MASKS:sampler=s.SAMPLERTYPE_MASKS
    return expression(m,u.MaterialExpressionTextureObject,-1040,y,texture=im,sampler_type=sampler)


import math
mesh_sub=u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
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

def build_material():
    name='M_HM_A47_Sundial'
    path=materials+'/'+name
    clean(path)
    if lib.does_asset_exist(path):
        m=must(path);m.modify();ed.delete_all_material_expressions(m)
    else:m=tools.create_asset(name,materials,u.Material,u.MaterialFactoryNew())
    m.set_editor_property('blend_mode',u.BlendMode.BLEND_OPAQUE)
    m.set_editor_property('shading_model',u.MaterialShadingModel.MSM_DEFAULT_LIT)
    m.set_editor_property('used_with_instanced_static_meshes',True)
    m.set_editor_property('used_with_nanite',True)
    m.set_editor_property('tangent_space_normal',True)
    stone='/Game/UnrealNormandy/Textures/T_StoneSurface_00A_'
    metal='/Game/Characters/ModularOutfit20260924/LeatherQuiverBelt20261025/Textures/T_Metal_AgedBrass_'
    def uv(i):return expression(m,u.MaterialExpressionTextureCoordinate,-1270,-930+140*i,coordinate_index=i)
    pixel=dict(UV=uv(0),Finish=uv(1),LocalXY=uv(2),Wet=wetness(m),Stone=texref(m,stone+'BaseColor',-415),
        StoneN=texref(m,stone+'Normal',-236),Brass=texref(m,metal+'BaseColor',-48),
        BrassN=texref(m,metal+'Normal',145),BrassPack=texref(m,metal+'ORM',642))
    surface=expression(m,u.MaterialExpressionCustom,-420,-283,code=(recipe/'sundial.ush').read_text(encoding='utf8'),output_type=typ.CMOT_FLOAT3)
    pins={'return':mp.MP_BASE_COLOR,'OutNormal':mp.MP_NORMAL,'OutRough':mp.MP_ROUGHNESS,
          'OutMetal':mp.MP_METALLIC,'OutAO':mp.MP_AMBIENT_OCCLUSION}
    outputs=[]
    for k in list(pins)[1:]:
        p=u.CustomOutput()
        p.set_editor_property('output_name',k)
        p.set_editor_property('output_type',typ.CMOT_FLOAT3 if k=='OutNormal' else typ.CMOT_FLOAT1)
        outputs.append(p)
    surface.set_editor_property('additional_outputs',outputs)
    # Use explicit distinct sockets, including the normal texture object.
    exact=[]
    for key in pixel:
        entry=u.CustomInput();entry.set_editor_property('input_name',key);exact.append(entry)
    surface.set_editor_property('inputs',exact)
    for key,val in pixel.items():
        if not ed.connect_material_expressions(val,'',surface,key):raise RuntimeError(key)
    for pin,prop in pins.items():
        if not ed.connect_material_property(surface,pin,prop):raise RuntimeError(pin)

    errors=ed.recompile_material(m)
    if errors:raise RuntimeError(str(errors))
    save_part(m)
    return m

def colliders():
    from math import sin, cos, asin, atan2, degrees, radians, tau
    shapes=[]
    # Four inscribed strips at 45 degree intervals give the exact eight-sided footprint.
    for radius,z0,z1 in [(200.,0.,15.6),(175.4,15.6,31.3),(147.5,31.3,42.3),(142.,42.3,86.6),(148.,86.6,101.8)]:
        for i in range(4):
            shapes.append(dict(center=[0,0,(z0+z1)*.5],size=[2*radius*cos(tau/16),2*radius*sin(tau/16),z1-z0],yaw=i*45.))
    for z0,z1 in [(101.8,184.),(184.,264.),(264.,355.),(355.,437.),(437.,490.),(490.,537.)]:
        z=.5*(z0+z1)
        w=(64.8-.1112*(z-105.7)) if z<490. else 15.
        shapes.append(dict(center=[0,0,z],size=[2*w,2*w,z1-z0]))
    # Approximate only the brass band. Preserve the open centre, low side and high side.
    pitch=radians(32.)
    for i in range(24):
        a=tau*(i+.75)/24.
        x,y,z=cos(a)*cos(pitch),-sin(a),cos(a)*sin(pitch)
        xf=x*cos(.092)+y*sin(.092);yf=-x*sin(.092)+y*cos(.092)
        shapes.append(dict(center=[188.2*xf,188.2*yf,271.6+188.2*z],
            size=[37.8,53.9,8.4],pitch=degrees(asin(z)),yaw=degrees(atan2(yf,xf)),roll=degrees(atan2(-sin(a)*sin(pitch),cos(pitch)))))
    return shapes

mat=build_material()
kit=json.loads((src/'kit.json').read_text())
name=kit['name'];path=folder+'/'+name
clean(path)
sm=must(path) if lib.does_asset_exist(path) else import_piece(name)
sm.modify()
if mesh_sub.get_num_uv_channels(sm,0)<3:raise RuntimeError('Missing HM36 finish or vein coordinates')
boxes=colliders()
apply_kbox_collisions(sm,boxes)
ns=sm.get_editor_property('nanite_settings')
ns.enabled=True;ns.explicit_tangents=True
ns.fallback_target=u.NaniteFallbackTarget.PERCENT_TRIANGLES
ns.fallback_percent_triangles=.36
sm.set_editor_property('nanite_settings',ns)
for i in range(len(sm.get_editor_property('static_materials'))):sm.set_material(i,mat)
save_part(sm)
bounds=sm.get_bounding_box()
receipt('settings',dict(mesh=path,source=kit,colliders=boxes,nanite=True,lo=[bounds.min.x,bounds.min.y,bounds.min.z],hi=[bounds.max.x,bounds.max.y,bounds.max.z]))
receipt('meshes',{'sundial_hero':path})
receipt('materials',{'sundial_finish':products[mat.get_name()]})
receipt('packages',products)
print('HM47 COMPLETE',len(products),flush=True)
