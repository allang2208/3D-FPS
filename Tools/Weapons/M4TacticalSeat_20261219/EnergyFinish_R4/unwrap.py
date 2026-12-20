"""Freeze the edit stack into a second, per-piece texture master. Collect smooth loop normals for object-space AO and microfinish."""
import sys,math
from pathlib import Path
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from views import *
sc=open_file(dest/'EA_R4_Construction.blend')
groups=json.loads(sc['mapset']);palette=json.loads(sc['palette'])
dg=bpy.context.evaluated_depsgraph_get()
for key,names in groups.items():
    objs=[o for name in names for o in bpy.data.collections[name].all_objects if o.type=='MESH']
    bpy.ops.object.select_all(action='DESELECT')
    print('UNWRAP',key,len(objs),flush=True)
    for ob in objs:
        m=bpy.data.meshes.new_from_object(ob.evaluated_get(dg),preserve_all_data_layers=True,depsgraph=dg)
        ob.modifiers.clear();ob.data=m
        for layer in list(m.uv_layers):m.uv_layers.remove(layer)
        m.uv_layers.new(name='UV0')
        if 'relief_side' not in ob:ob.select_set(True)
    bpy.context.view_layer.objects.active=next(o for o in objs if o.select_get())
    bpy.ops.object.mode_set(mode='EDIT');bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=math.radians(55),margin_method='FRACTION',island_margin=.00083,rotate_method='AXIS_ALIGNED',scale_to_bounds=False,area_weight=.08)
    bpy.ops.object.mode_set(mode='OBJECT')
    print('MAPPED',key,flush=True)
    def read(seq,attr,c,ty='f'):
        arr=np.empty(len(seq)*c,ty);seq.foreach_get(attr,arr)
        return arr.reshape(len(seq),c)
    pts=[];nm=[];uv=[];material=[];parts=[];tags=[]
    for index,ob in enumerate(objs):
        m=ob.data;m.calc_loop_triangles();tri=m.loop_triangles
        v=read(m.vertices,'co',3)
        p=(v+np.array(ob.location,dtype='f'))*np.array([-1000,-1000,1000],dtype='f')
        if key=='Receiver':
            layer=m.uv_layers[0]
            coords=read(layer.data,'uv',2)
            if 'relief_side' in ob:
                side=ob['relief_side']
                q=p[read(m.loops,'vertex_index',1,'i')[:,0]]
                coords[:,0]=(.249 if side>0 else .751)+side*(q[:,1]-17.25)*.00881
                coords[:,1]=.936+(q[:,2]-70.54)*.00881
            else:
                coords[:,1]*=.872
            layer.data.foreach_set('uv',coords.ravel())
        nn=read(m.corner_normals,'vector',3)*np.array([-1,-1,1],dtype='f')
        fid=read(tri,'vertices',3,'i');loops=read(tri,'loops',3,'i')
        pts.append(p[fid]);nm.append(nn[loops]);uv.append(read(m.uv_layers[0].data,'uv',2)[loops])
        idx=np.array([palette.index((mat or m.materials[0]).name)+1 for mat in m.materials],dtype='i')
        material.append(idx[read(tri,'material_index',1,'i')[:,0]])
        parts.append(np.full(len(tri),index,'i'))
        tags.append(ob.name)
    np.savez(work/(key+'.npz'),p=np.vstack(pts),n=np.vstack(nm),uv=np.vstack(uv),m=np.concatenate(material),part=np.concatenate(parts),names=tags)
    print('SAVED',key,sum(map(len,pts)),flush=True)
    bpy.ops.object.select_all(action='DESELECT')
bpy.ops.wm.save_as_mainfile(filepath=str(work/'EA_UV.blend'),relative_remap=True,compress=True)
