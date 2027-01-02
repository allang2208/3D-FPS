# Injected into the private recipe only. No vertices, UVs, faces or
# coordinates are copied from the approved editable files.
ORDERS = {}


def order_for(tier):
    ORDERS.clear()
    source = OUT.parent/'Input'/'LiveBase'/('Potion_'+tier['name']+'_editable.blend')
    bpy.ops.wm.open_mainfile(filepath=str(source), load_ui=False, use_scripts=False)
    if bpy.data.libraries or any(i.source=='FILE' and not i.packed_file for i in bpy.data.images):
        raise RuntimeError('External dependency in V1')
    for c in bpy.data.collections:
        for obj in c.objects:
            if obj.type == 'MESH':
                ORDERS[c.name, obj.name.split('.')[0]] = [tuple(e.vertices) for e in obj.data.edges]


def ordered_edges(collection, name, faces):
    edges = ORDERS.pop((collection, name))
    expected = {tuple(sorted((i,j))) for f in faces for i,j in zip(f,f[1:]+f[:1])}
    if len(edges) != len(expected) or {tuple(sorted(e)) for e in edges} != expected:
        raise RuntimeError('Parameter design differs from accepted topology: ' + name)
    return edges
