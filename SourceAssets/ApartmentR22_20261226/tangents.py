"""Post-collapse UV/triangle audit and explicit Mikk frames for UE import."""
import bpy,sys,math,bmesh,re,importlib
import numpy as np
from mathutils import Matrix
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from stage import *
rows=read(base/'Rooms/index.json')
targets=set(read(r/'tangent_targets.json'))
outdir=base/'RoomsT'
outdir.mkdir(exist_ok=True)
def buffer(coll,k,shape,dtype=np.float32):
    v=np.empty(shape,dtype=dtype);coll.foreach_get(k,v.ravel());return v
def audit(k,row):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.wm.fbx_import(filepath=str(base/'Rooms'/(k+'.fbx')),use_custom_normals=True)
    o,=[x for x in bpy.context.scene.objects if x.type=='MESH']
    me=o.data;me.transform(o.matrix_world.copy());o.parent=None;o.matrix_world=Matrix.Identity(4)
    o.name=me.name=k
    layer=me.uv_layers[0]
    me.uv_layers.active_index=0
    tri=buffer(me.loops,'vertex_index',(len(me.loops),),np.int32)
    pos=buffer(me.vertices,'co',(len(me.vertices),3))[tri].reshape((-1,3,3)).astype(np.float64)
    p=buffer(layer.data,'uv',(len(me.loops),2)).reshape((-1,3,2))
    det=np.cross(pos[:,1]-pos[:,0],pos[:,2]-pos[:,0]);areas=np.linalg.norm(det,axis=1)
    a=p[:,1]-p[:,0];b=p[:,2]-p[:,0]
    uvarea=np.abs(a[:,0]*b[:,1]-a[:,1]*b[:,0])
    bad=np.where((uvarea<1e-11) | (uvarea<areas*.001))[0]
    span=np.max(np.linalg.norm(pos-np.roll(pos,1,axis=1),axis=2),axis=1)
    tiny=np.where(areas<np.maximum(2.e-11,span*4.e-6))[0]
    for i in bad:
        axis=int(np.argmax(abs(det[i])))
        if areas[i]<2.e-11:continue
        i0,i1=[(1,2),(2,0),(0,1)][axis]
        mid=p[i].mean(axis=0)
        pairs=pos[i][:,[i0,i1]]
        pairs[:,0]*=np.sign(det[i,axis])
        p[i]=mid+(pairs-pairs.mean(axis=0))*max(1.,.00015/math.sqrt(areas[i]))
    if len(bad):layer.data.foreach_set('uv',p.ravel());me.update()
    if len(tiny):
        bm=bmesh.new();bm.from_mesh(me)
        bm.faces.ensure_lookup_table()
        bmesh.ops.delete(bm,geom=[bm.faces[int(i)] for i in tiny],context='FACES')
        bm.to_mesh(me);bm.free();me.update()
    me.calc_tangents(uvmap=me.uv_layers[0].name)
    t=buffer(me.loops,'tangent',(len(me.loops),3));n=buffer(me.corner_normals,'vector',(len(me.loops),3))
    lengths=np.linalg.norm(np.cross(t,n),axis=1)
    deg=int((~np.isfinite(lengths)|(lengths<.5)).sum())
    initial_deg=deg
    for attempt in range(1):
        if deg==0:break
        loop_uv=me.uv_layers[0].data
        faces=np.unique(np.where(~np.isfinite(lengths)|(lengths<.5))[0]//3)
        me.free_tangents()
        for i in faces:
            face=me.polygons[int(i)]
            start=face.loop_start
            pts=[me.vertices[j].co.copy() for j in face.vertices]
            # Stable orthogonal chart per failed face with a local origin. Do not
            # average across mirrored bevels with incompatible tangent directions.
            xdir=max((pts[j]-pts[j-1] for j in range(3)),key=lambda v:v.length_squared).normalized()
            v0,v1,v2=[np.array(x[:],dtype=np.float64) for x in pts]
            g=np.cross(v1-v0,v2-v0);g/=np.linalg.norm(g)
            from mathutils import Vector
            ydir=Vector(g).cross(xdir).normalized()
            width=max((v-pts[0]).length for v in pts)
            minimum=max(1.e-12,2*face.area/width)
            su=max(1.,.002/width)
            sv=max(1.,.0003/minimum)
            if attempt%2:xdir,ydir=ydir,-xdir;su,sv=sv,su
            center=sum((loop_uv[j].uv.copy() for j in face.loop_indices),loop_uv[start].uv.copy()*0)/3.
            centroid=sum(pts,pts[0]*0)/3
            for j,v in zip(face.loop_indices,pts):
                n[j]=g
                loop_uv[j].uv=(center.x+.00021+(v-centroid).dot(xdir)*su,center.y+.00013+(v-centroid).dot(ydir)*sv)
        me.normals_split_custom_set(n.tolist())
        me.update()
        me.calc_tangents(uvmap=me.uv_layers[0].name)
        t=buffer(me.loops,'tangent',(len(me.loops),3));n=buffer(me.corner_normals,'vector',(len(me.loops),3))
        lengths=np.linalg.norm(np.cross(t,n),axis=1)
        deg=int((~np.isfinite(lengths)|(lengths<.5)).sum())
    # At very acute corners angle weighting can round to zero even on a large, valid
    # triangle. Derive the limiting frame from its two UV gradients in float64.
    mask=np.where(~np.isfinite(lengths)|(lengths<.5))[0]
    tb=buffer(me.loops,'bitangent',(len(me.loops),3))
    for li in mask:
        i=int(li//3)
        f=me.polygons[i]
        q=np.array([me.vertices[j].co[:] for j in f.vertices],dtype=np.float64)
        st=np.array([me.uv_layers[0].data[j].uv[:] for j in f.loop_indices],dtype=np.float64)
        grad=np.linalg.pinv(st[1:]-st[0])@(q[1:]-q[0])
        normal=n[li].astype(np.float64)
        if np.linalg.norm(normal)<.6:raise RuntimeError((k,li,normal,q))
        normal/=np.linalg.norm(normal)
        u=np.cross(normal,np.cross(grad[0],normal))
        if np.linalg.norm(u)<1.e-10:u=np.cross(grad[1],normal)
        if np.linalg.norm(u)<1.e-10:u=np.cross(normal,np.eye(3)[np.argmin(np.abs(normal))])
        u/=np.linalg.norm(u)
        v=np.cross(normal,u)
        t[li]=u;tb[li]=v if np.dot(v,grad[1])>0 else -v
    lengths=np.linalg.norm(np.cross(t,n),axis=1)
    if not np.isfinite(lengths).all() or lengths.min()<.5:raise RuntimeError('Invalid basis '+k)
    changed=k in targets or len(bad)>0 or len(tiny)>0 or initial_deg
    if changed:
        for i,mat in enumerate(me.materials):
            match=re.fullmatch(r'S(\d{3})(?:\.\d+)?',mat.name)
            if not match:raise ValueError((k,mat.name))
            mat.name='S%03d'%int(match.group(1))
        bpy.ops.object.select_all(action='DESELECT');o.select_set(True);bpy.context.view_layer.objects.active=o
        exporter=importlib.import_module('io_scene_fbx.export_fbx_bin')
        standard=exporter.elem_data_single_float64_array
        written=set()
        def emit(element,field,array):
            if field in (b'Tangents',b'Binormals') and field not in written and len(mask):
                written.add(field)
                updated=array.copy().reshape((-1,3))
                ref=t if field==b'Tangents' else tb
                valid=np.flatnonzero(lengths>.99)[::50]
                valid=valid[np.linalg.norm(updated[valid],axis=1)>.9]
                if len(valid) and np.median(np.sum(updated[valid]*ref[valid],axis=1))<.99:raise ValueError('FBX coordinate convention changed')
                updated[mask]=ref[mask]
                array=updated.ravel()
            return standard(element,field,array)
        exporter.elem_data_single_float64_array=emit
        try:
            bpy.ops.export_scene.fbx(filepath=str(outdir/(k+'.fbx')),use_selection=True,object_types={'MESH'},axis_forward='-Y',axis_up='Z',bake_anim=False,mesh_smooth_type='FACE',use_tspace=True,add_leaf_bones=False)
        finally:exporter.elem_data_single_float64_array=standard
        if len(mask) and len(written)!=2:raise RuntimeError('Missing FBX tangent pair')
    return dict(triangles=len(me.polygons),uv_reprojected=len(bad),tiny_removed=len(tiny),basis_fixed=initial_deg,gradient_corners=len(mask),min_frame=float(lengths.min()),explicit=bool(changed))
report={}
for k,row in rows.items():
    report[k]=audit(k,row)
    if len(report)%25==0:write(base/'uv_audit_partial.json',report)
write(base/('uv_audit.json' if min(row['min_frame'] for row in report.values())>=.5 else 'uv_audit_partial.json'),report)
print('AP22 UV',len(report),sum(x['explicit'] for x in report.values()),sum(x['uv_reprojected'] for x in report.values()),flush=True)
