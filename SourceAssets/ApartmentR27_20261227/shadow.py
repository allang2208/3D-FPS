from kit import *
def install(lookup,gain,mode):
    zone=lookup['A23_Adaptation']
    if prop(zone,'unbound') or not prop(zone,'enabled'):raise RuntimeError('Cannot scope to interior')
    material=startmat('M_A27_QuietInterior')
    setp(material,material_domain=u.MaterialDomain.MD_POST_PROCESS,blendable_location=u.BlendableLocation.BL_SCENE_COLOR_AFTER_TONEMAPPING,blendable_priority=-3)
    scene=node(material,'SceneTexture',scene_texture_id=u.SceneTextureId.PPI_POST_PROCESS_INPUT0)
    depth=node(material,'SceneTexture',scene_texture_id=u.SceneTextureId.PPI_SCENE_DEPTH)
    channel=custom(material,(r/'shadow.hlsl').read_text('utf8'),{'Scene':scene,'Depth':depth,'Amount':param(material,'Amount',gain)})
    if not L.connect_material_property(channel,'',u.MaterialProperty.MP_EMISSIVE_COLOR):raise RuntimeError('Emissive')
    finish(material)
    post=instance(material,'MI_A27_QuietInterior',{'Amount':float(gain)})
    zone.modify()
    pp=prop(zone,'settings');blends=prop(pp,'weighted_blendables')
    keep=[q for q in prop(blends,'array')if not (package(prop(q,'object')) or '').startswith(out+'/')]
    b=u.WeightedBlendable();setp(b,weight=1.,object=post)
    setp(blends,array=keep+[b])
    setp(pp,weighted_blendables=blends)
    # Use the existing bounded volume. No unbound frame pass or change to external shots.
    setp(zone,settings=pp)
    return dict(name=zone.get_actor_label(),amount=gain,asset=package(post),original_blends=len(keep))
