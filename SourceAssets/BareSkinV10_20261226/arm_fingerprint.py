"""Compare a saved, editable hand with its accepted reference using Blender's data model."""
from pathlib import Path
import hashlib,json,struct,sys,ctypes
import bpy,numpy as np

def digest(x):
    return hashlib.sha256(x).hexdigest()

def floats(items,field,length,fmt='f4'):
    data=np.empty(len(items)*length,dtype=fmt)
    items.foreach_get(field,data)
    return digest(data.tobytes())

def fingerprint(path):
    bpy.ops.wm.open_mainfile(filepath=str(path),load_ui=False,use_scripts=False)
    obj=bpy.data.objects['M4_BareArmsV6']
    mesh=obj.data
    rig=obj.parent
    if len(bpy.data.libraries) or len(bpy.data.objects)!=2 or len(mesh.vertices)!=20485 or len(mesh.polygons)!=37086:
        raise RuntimeError('Not the standalone M4 hand')
    weights=hashlib.sha256()
    for vertex in mesh.vertices:
        for v in vertex.groups:
            weights.update(struct.pack('<IIf',vertex.index,v.group,v.weight))
    sk=mesh.shape_keys.key_blocks
    if len(sk)!=17 or any(block.value for block in list(sk)[1:]):
        raise RuntimeError('Invalid neutral shape key state')
    faces=floats(mesh.polygons,'material_index',1,'i4')
    graph={}
    for mat in mesh.materials:
        nodes=mat.node_tree.nodes
        graph[mat.name]=dict(shaders=[t.type for t in nodes],
            uv=[node.uv_map for node in nodes if node.type=='NORMAL_MAP'],
            maps=[(node.image.name,node.image.colorspace_settings.name,digest(node.image.packed_file.data)) for node in nodes if node.type=='TEX_IMAGE'],
            links=sorted((l.from_node.name,l.from_socket.identifier,l.to_node.name,l.to_socket.identifier) for l in mat.node_tree.links))
    return dict(vertices=len(mesh.vertices),triangles=len(mesh.polygons),
        coords=floats(mesh.vertices,'co',3),topology=floats(mesh.loops,'vertex_index',1,'i4'),
        normals=floats(mesh.corner_normals,'vector',3),
        keys={k.name:floats(k.data,'co',3) for k in sk},materials=faces,shaders=graph,
        uv={u.name:floats(u.data,'uv',2) for u in mesh.uv_layers},
        groups=list(obj.vertex_groups.keys()),weights=weights.hexdigest(),
        rig=rig.name,bones=[(b.name,b.parent.name if b.parent else None,list(map(list,b.matrix_local)),b.use_deform,b.length) for b in rig.data.bones],
        world=list(map(list,obj.matrix_world)),bind=list(map(list,obj.matrix_parent_inverse)),arm_world=list(map(list,rig.matrix_world)),
        mods=[(m.name,m.type,m.object.name,m.use_deform_preserve_volume,m.use_vertex_groups,m.use_bone_envelopes) for m in obj.modifiers],
        props={k:str(v) for k,v in obj.items()})

if __name__=='__main__':
    ctypes.windll.kernel32.SetPriorityClass(ctypes.c_void_p(-1),0x40)
    src,output=sys.argv[sys.argv.index('--')+1:]
    result=fingerprint(Path(src))
    with Path(output).open('x',encoding='utf-8')as f:json.dump(result,f,ensure_ascii=False,sort_keys=True)
    print('REFERENCE',result['props'],len(result['bones']),len(result['groups']),list(result['shaders']))
