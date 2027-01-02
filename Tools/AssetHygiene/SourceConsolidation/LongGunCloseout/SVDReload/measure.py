"""Cold-read each isolated file. No rendering, autoexecution or asset edits."""
from pathlib import Path
import sys,bpy,json,os,hashlib,struct,numpy as np
root=Path.cwd()
manifest=json.loads((root/'cases.json').read_bytes())
def checksum(data):return hashlib.sha256(data).hexdigest()
def signature(x):return checksum(json.dumps(x,sort_keys=True).encode())
def fill(items,attr,n,fmt='<f4'):
    a=np.empty(len(items)*n,dtype=fmt)
    items.foreach_get(attr,a)
    if not np.isfinite(a).all():raise ValueError(attr)
    return a.tobytes()
def mat(m):return [list(row)for row in m]
def mesh(ob):
    m=ob.data;d=hashlib.sha256()
    for items,field,dim,fmt in [(m.vertices,'co',3,'f4'),(m.loops,'vertex_index',1,'i4'),(m.polygons,'loop_start',1,'i4'),(m.polygons,'material_index',1,'i4'),(m.polygons,'use_smooth',1,'?'),(m.edges,'vertices',2,'i4')]:d.update(fill(items,field,dim,fmt))
    for layer in m.uv_layers:
        d.update(layer.name.encode())
        d.update(fill(layer.data,'uv',2))
    if m.shape_keys:
        for v in m.shape_keys.key_blocks:d.update(v.name.encode());d.update(fill(v.data,'co',3))
    weights=hashlib.sha256()
    for vg in ob.vertex_groups:weights.update(vg.name.encode()+b'\0')
    for v in m.vertices:
        for a in v.groups:weights.update(struct.pack('<IIf',v.index,a.group,a.weight))
    return dict(vertices=len(m.vertices),faces=len(m.polygons),uv=len(m.uv_layers),geometry=d.hexdigest(),weights=weights.hexdigest(),
        modifiers=[(x.type,x.name,getattr(getattr(x,'object',None),'name',None))for x in ob.modifiers],
        materials=[s.material.name if s.material else None for s in ob.material_slots])
def motion(a):
    d=hashlib.sha256();k=0;count=0
    for slot in a.slots:d.update(slot.identifier.encode()+b'\0')
    for layer in a.layers:
        d.update(layer.name.encode())
        for strip in layer.strips:
            for bag in strip.channelbags:
                for c in bag.fcurves:
                    keys=c.keyframe_points
                    count+=1;k+=len(keys)
                    d.update(c.data_path.encode()+struct.pack('<I?',c.array_index,c.mute))
                    for attr in ('co','handle_left','handle_right'):d.update(fill(keys,attr,2))
                    d.update(fill(keys,'interpolation',1,'i4'))
    return dict(tracks=count,keys=k,curves=d.hexdigest(),range=list(a.frame_range))
def pose(r,sc,end):
    d=hashlib.sha256()
    for frame in range(end+1):
        sc.frame_set(frame)
        d.update(fill(r.pose.bones,'matrix',16))
    return d.hexdigest()
def read_one(path,row):
    p=root/path
    if p.resolve()!=p or 'FINISHED' not in bpy.ops.wm.open_mainfile(filepath=str(p),load_ui=False,use_scripts=False):raise ValueError(path)
    if bpy.data.libraries or bpy.data.sounds or bpy.data.movieclips or bpy.data.cache_files or bpy.data.volumes:raise ValueError(path)
    rig=bpy.data.objects['SK_M4_Infima'];sc=bpy.context.scene
    if sc.frame_start!=0 or sc.frame_end!=row['end'] or sc.render.fps!=120 or sc.render.fps_base!=1. or rig.animation_data.action.name!=row['action']:raise ValueError((path,rig.animation_data.action.name))
    images={};outside={}
    for x in bpy.data.images:
        if x.source in ('GENERATED','VIEWER'):continue
        data=x.packed_file
        filename=Path(x.filepath).name
        images[x.name]=dict(users=x.users,colorspace=x.colorspace_settings.name,role=x.source,name=filename,packed=checksum(data.data)if data else None)
        if not data:
            path2=Path(bpy.path.abspath(x.filepath)).resolve()
            outside[x.name]=x.filepath
            if manifest['mode']=='current':
                if not path2.is_relative_to(root) or not x.filepath.startswith('//'):raise ValueError((x.name,path2))
                rel=path2.relative_to(root).as_posix()
                if rel not in manifest['inputs'] or checksum(path2.read_bytes())!=manifest['inputs'][rel]:raise ValueError((x.name,rel))
                x.reload()
                if x.size[0]<1 or x.size[1]<1:raise ValueError(x.name)
    nodes={}
    for m in bpy.data.materials:
        if not m.node_tree:continue
        t=m.node_tree
        nodes[m.name]=signature(([(x.name,x.type,getattr(getattr(x,'image',None),'name',None))for x in t.nodes],
            [(x.from_node.name,x.from_socket.identifier,x.to_node.name,x.to_socket.identifier)for x in t.links]))
    bones={x.name:[x.parent.name if x.parent else None,mat(x.matrix_local),x.length,x.use_deform,x.inherit_scale]for x in rig.data.bones}
    objects={x.name:[x.type,x.parent.name if x.parent else None,x.parent_bone,mat(x.matrix_basis),x.hide_viewport,x.hide_render]for x in bpy.data.objects}
    obj=dict(actions={a.name:motion(a)for a in bpy.data.actions},active=rig.animation_data.action.name,bind=signature(bones),bone_count=len(bones),objects=signature(objects),
        meshes={x.name:mesh(x)for x in bpy.data.objects if x.type=='MESH'},material_nodes=nodes,images=images,clock=[sc.frame_start,sc.frame_end,sc.render.fps,sc.render.fps_base])
    obj['poses']=pose(rig,sc,row['end'])
    return dict(content=obj,external=outside,path=path)
for code,row in manifest['cases'].items():
    info=read_one(row['file'],row)
    (root/('read_'+code+'.json')).write_text(json.dumps(info,indent=1))
    print('READ_OK',code,flush=True)
