"""Create rigid receiver and prop sections from the project triangle/UV stream."""
from materials import maps, mesh_list, DIR
import bpy,numpy as np

def shader(tag,paths):
    m=bpy.data.materials.new(tag);m.use_nodes=True
    nodes=m.node_tree.nodes; links=m.node_tree.links
    bs=next(n for n in nodes if n.type=='BSDF_PRINCIPLED')
    bs.location=(380,100)
    sockets=[]
    for i,path in enumerate(paths):
        n=nodes.new('ShaderNodeTexImage')
        n.location=(-800,600-350*i)
        im=bpy.data.images.load(str(path),check_existing=True)
        im.colorspace_settings.name='sRGB' if i in (0,3) else 'Non-Color'
        if not im.packed_file:im.pack()
        n.image=im
        sockets.append(n.outputs['Color'])
        if not i:nodes.active=n
    links.new(sockets[0],bs.inputs['Base Color'])
    separate=nodes.new('ShaderNodeSeparateColor');separate.location=(-210,-190)
    links.new(sockets[2],separate.inputs[0])
    links.new(separate.outputs[1],bs.inputs['Roughness']);links.new(separate.outputs[2],bs.inputs['Metallic'])
    normal=nodes.new('ShaderNodeNormalMap');normal.location=(-150,150)
    norm=sockets[1]
    if tag.startswith('ASH12'):
        invert=nodes.new('ShaderNodeVectorMath');invert.operation='MULTIPLY_ADD';invert.location=(-475,215)
        invert.inputs[1].default_value=(1,-1,1);invert.inputs[2].default_value=(0,1,0)
        links.new(norm,invert.inputs[0]);norm=invert.outputs[0]
    links.new(norm,normal.inputs['Color']);links.new(normal.outputs[0],bs.inputs['Normal'])
    links.new(sockets[3],bs.inputs['Emission Color']);bs.inputs['Emission Strength'].default_value=1.3
    if tag=='Glass_RL':
        bs.inputs['Alpha'].default_value=.16
        bs.inputs['Transmission Weight'].default_value=.5
        bs.inputs['Roughness'].default_value=.15
        m.surface_render_method='BLENDED'
    return m

def make_parts(variant):
    data=np.load(DIR/'body.npz')
    mats={};paths=maps();parts=[]
    for i,(v,name,bone,atlas,cap) in enumerate(mesh_list):
        if v!=variant: continue
        buf=data[str(i)]
        if atlas not in mats:mats[atlas]=shader(atlas,paths[atlas])
        geom=bpy.data.meshes.new(name)
        pos,ind=np.unique(buf[:,:3],axis=0,return_inverse=True)
        ind=ind.reshape(-1,3)
        good=(ind[:,0]!=ind[:,1])&(ind[:,1]!=ind[:,2])&(ind[:,2]!=ind[:,0])
        geom.from_pydata(pos.tolist(),[],ind[good].tolist())
        geom.update()
        buf=buf[good.repeat(3)]
        geom.uv_layers.new(name='UVMap').data.foreach_set('uv',np.ascontiguousarray(buf[:,6:8],'f').ravel())
        geom.polygons.foreach_set('use_smooth',np.ones(len(geom.polygons),bool))
        geom.normals_split_custom_set(buf[:,3:6].tolist())
        geom.materials.append(mats[atlas])
        for k in ([bone,'ASH12_MagazineB'] if bone=='WPN_SOCKET_Magazine' else [bone]):
            ob=bpy.data.objects.new(f'{v}_{i:02d}_{k}_{name}',geom)
            bpy.context.scene.collection.objects.link(ob)
            ob['bind']=k;ob['cap']=cap;ob['section']=name
            parts.append(ob)
    return parts
