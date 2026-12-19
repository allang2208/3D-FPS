import bpy
ob=bpy.data.objects['V9_Surface']
for m in ob.data.materials:
    print('MAT',m.name)
    for n in m.node_tree.nodes:
        if n.type=='TEX_IMAGE':print('image',n.name,n.image.name,n.image.size[:],n.image.colorspace_settings.name)
        elif n.type in ('BSDF_PRINCIPLED','NORMAL_MAP','BUMP'):
            print(n.name,[(v.name,v.links[0].from_node.name) for v in n.inputs if v.is_linked])
print('uv',[(u.name,u.active) for u in ob.data.uv_layers])
