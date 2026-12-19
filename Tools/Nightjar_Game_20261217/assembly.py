"""Game crafting tiles in table coordinates, and a separate third-person prop at the magazine bone pivot."""
from pathlib import Path
import bpy,json,numpy as np
tool=Path(__file__).resolve().parent; job=tool.parents[1]/'Work'/tool.name
out=job/'Export'/'Assembly';out.mkdir(exist_ok=True)
m=np.load(job/'Mesh.npz');rig=np.load(job/'rig.npz')
v=m['co'];t=m['faces'];uv=m['uv'].reshape(-1,3,2);mt=m['material']
names=rig['names'].tolist();bones=m['weight'].argmax(1)[t[:,0]]
objects={};parts=[]
def make(key,bone,prop=False):
    keep=bones==names.index(bone)
    if key=='body':keep=np.isin(bones,[names.index(b) for b in ['WPN_root','WPN_Safety','WPN_MagRelease','N9_GripSafety']])
    if key=='slide':keep|=bones==names.index('WPN_Barrel')
    if key=='magazine' or prop:keep|=bones==names.index('WPN_Follower')
    ids,faces=np.unique(t[keep].ravel(),return_inverse=True)
    pts=v[ids].copy()
    if prop:pts-=rig['rest'][names.index(bone),:3,3]
    else:
        # Put the slide flat on the crafting table. Preserve the assembled common frame.
        pts=pts[:,[2,1,0]]*[-1,1,1]
        center=(pts.min(0)+pts.max(0))*.5
        pts-=center
        e=pts.max(0);target=(center*[1,-1,1]+[81.,-5.,99.]).round(4)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    label='SM_N9_'+key
    geo=bpy.data.meshes.new(label);obj=bpy.data.objects.new(label,geo)
    bpy.context.collection.objects.link(obj)
    obj.select_set(True);bpy.context.view_layer.objects.active=obj
    geo.from_pydata((pts*.01).tolist(),[],faces.reshape(-1,3).tolist());geo.update()
    geo.uv_layers.new(name='UV0').data.foreach_set('uv',np.ascontiguousarray(uv[keep],dtype='f').ravel())
    slots,indices=np.unique(mt[keep],return_inverse=True)
    for j in slots:geo.materials.append(bpy.data.materials.new(m['slots'][j].item()))
    geo.polygons.foreach_set('material_index',np.ascontiguousarray(indices,dtype='i'))
    geo.polygons.foreach_set('use_smooth',np.ones(len(indices),bool))
    geo.set_sharp_from_angle(angle=np.radians(42.))
    bpy.ops.export_scene.fbx(filepath=str(out/(label+'.fbx')),use_selection=True,object_types={'MESH'},axis_forward='-Y',axis_up='Z',mesh_smooth_type='FACE',bake_anim=False,path_mode='STRIP')
    objects[label]='/Game/Weapons/NightjarN9/R5/Assembly/'+label
    if not prop:return dict(id=key,mesh=objects[label],target=target.tolist(),extent=e.round(4).tolist())
body=make('body','WPN_root')
for key,bone,name,x,y,angle in [('slide','WPN_Slide','套筒',58,-12,24),('magazine','WPN_SOCKET_Magazine','弹匣',59,12,64),('hammer','WPN_Hammer','击锤',98,6,132),('trigger','WPN_Trigger','扳机',98,-6,80),('catch','WPN_SlideRelease','解脱杆',99,-18,151)]:
    o=make(key,bone)
    o.update(name=name,loose=[x,y,round(95.35+o['extent'][2],4)],angle=angle,radius=round(max(2.6,min(o['extent'][:2])+1.5),3))
    parts.append(o)
make('WorldMag','WPN_SOCKET_Magazine',True)
(out/'parts.json').write_text(json.dumps(dict(objects=objects,body=body,parts=parts),ensure_ascii=False,indent=2),encoding='utf8')
