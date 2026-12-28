"""Join the prepared, cleaned parts. Input already contains all three seat morphs."""
import bpy

def batch(arm,save):
    parts=[o for o in bpy.context.scene.objects if 'atlas' in o]
    for o in parts:
        if o.data.shape_keys:
            dg=bpy.context.evaluated_depsgraph_get()
            ev=o.evaluated_get(dg).data
            normals=[n.vector.copy() for n in ev.corner_normals]
            o.modifiers.clear()
            o.data.normals_split_custom_set(normals)
        else:
            with bpy.context.temp_override(object=o,active_object=o):
                for mod in list(o.modifiers):
                    if mod.type=='WEIGHTED_NORMAL':bpy.ops.object.modifier_apply(modifier=mod.name)
                    else:o.modifiers.remove(mod)
    for kind in ('Body','Magazine'):
        obs=[o for o in bpy.context.scene.objects if 'atlas' in o and (o.get('joint')=='WPN_SOCKET_Magazine')==(kind=='Magazine')]
        bpy.ops.object.select_all(action='DESELECT')
        for o in obs:o.select_set(True)
        bpy.context.view_layer.objects.active=obs[0]
        if len(obs)>1:bpy.ops.object.join()
        o=bpy.context.object
        o.name='DE50 Ferro • '+kind
        dest=bpy.data.collections.new('Ferro / '+kind)
        bpy.context.scene.collection.children.link(dest)
        for c in list(o.users_collection):c.objects.unlink(o)
        dest.objects.link(o)
        o.modifiers.new('DE50 Original','ARMATURE').object=arm
        for key in list(o.keys()): del o[key]
    bpy.ops.object.select_all(action='DESELECT')
    for c in list(bpy.context.scene.collection.children):
        if not c.objects and not c.children:bpy.data.collections.remove(c)
    save('Batched')
