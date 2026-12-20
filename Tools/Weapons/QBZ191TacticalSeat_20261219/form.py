"""QBZ191 contact revision. Authored in the game's WPN_root frame. Two fixed rails on Obsidian and one continuous bridge below the Argent plates."""
from pathlib import Path
import bpy,bmesh,numpy as np,math,sys,json
from math import sin,cos,pi,tau
from mathutils import Matrix,Vector
src,w,batch,base=map(lambda s:Path(s).resolve(),sys.argv[sys.argv.index('--')+1:][:4])
root=Path(__file__).resolve().parents[3];sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common import source,raw
bpy.context.preferences.filepaths.save_version=0
rigpath=root/'SourceAssets/PhantomRearGripIntegration20260913/QBZ191/QBZ191_RearGripSections_Editable.blend'
bpy.ops.wm.open_mainfile(filepath=str(rigpath),load_ui=False,use_scripts=False)
rig=bpy.data.objects['SK_M4_Infima'];rig.data.pose_position='REST';bpy.context.view_layer.update()
bind=np.array(rig.matrix_world@rig.data.bones['WPN_root'].matrix_local)
print('RIG BASIS',bind,flush=True)
(src/'bind.json').write_text(json.dumps(bind.tolist()))
def blank():bpy.ops.wm.read_factory_settings(use_empty=True);bpy.context.preferences.filepaths.save_version=0
def trim_material():
    m=bpy.data.materials.new('M_Q191_Seat');m.use_nodes=True;nodes=m.node_tree.nodes;link=m.node_tree.links.new;shader=nodes.get('Principled BSDF')
    for i,key in enumerate(('BC','ORM','N_OpenGL')):
        o=nodes.new('ShaderNodeTexImage');o.location=(-770,360-i*330);o.image=bpy.data.images.load(str(src/'Textures'/f'T_Q191_Seat_{key}.png'));o.image.colorspace_settings.name='sRGB' if not i else 'Non-Color'
        if i==0:link(o.outputs[0],shader.inputs['Base Color'])
        if i==1:
            sep=nodes.new('ShaderNodeSeparateColor');sep.location=(-395,-50);link(o.outputs[0],sep.inputs[0])
            link(sep.outputs[1],shader.inputs['Roughness']);link(sep.outputs[2],shader.inputs['Metallic'])
        if i==2:
            n=nodes.new('ShaderNodeNormalMap');n.location=(-391,-326);link(o.outputs[0],n.inputs[1]);link(n.outputs[0],shader.inputs['Normal'])
    return m
def poly(u,z,W,H,r):
    l=u-W/2;a=z-H/2;h=u+W/2;b=z+H/2
    return [(l+r,a),(h-r,a),(h,a+r),(h,b-r),(h-r,b),(l+r,b),(l,b-r),(l,a+r)]
def circ(u,z,r,k=20):return [(u+r*cos(tau*i/k),z+r*sin(tau*i/k)) for i in range(k)]
# d is the distance along the local outward direction, y increases toward the front.
def frame(d,u,v):
    if mount=='bottom':return (.688+v,-u,-d)
    if mount=='left':return (1.376-d,-u,79.15-v)
    if mount=='right':return (d,-u,79.15+v)
    return (d,-u,70.+v)
def form(name,rows,code,r=.10,along=False,loop=False):
    V=[];F=[];n=len(rows[0][1])
    for i,(z,P) in enumerate(rows):
        V.extend([frame(x,z,y) if along else frame(z,x,y) for x,y in P])
        if i or loop:
            a=(i-1)%len(rows)*n;b=i*n
            F.extend([(a+j,a+(j+1)%n,b+(j+1)%n,b+j) for j in range(n)])
    if not loop:F.extend([list(range(n))[::-1],list(range(len(V)-n,len(V)))])
    me=bpy.data.meshes.new(name);me.from_pydata(V,[],F);me.update()
    bm=bmesh.new();bm.from_mesh(me);bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
    if r:
        edges=[e for e in bm.edges if e.is_manifold and e.calc_face_angle(0)>.445]
        bmesh.ops.bevel(bm,geom=edges,offset=r,segments=1,clamp_overlap=True,affect='EDGES')
    bmesh.ops.triangulate(bm,faces=list(bm.faces));bm.to_mesh(me);bm.free()
    uv=me.uv_layers.new(name='UVMap')
    a=np.array([v.co[:] for v in me.vertices]);lo=a.min(0);D=np.maximum(.0001,np.ptp(a,0))
    for face in me.polygons:
        no=np.array(face.normal);j=int(abs(no).argmax());t,b=[(1,2),(2,0),(0,1)][j]
        for l in face.loop_indices:
            q=(a[me.loops[l].vertex_index]-lo)/D
            u=q[t] if no[j]>0 else 1-q[t]
            uv.data[l].uv=(.024+.952*u,(code+.057+.886*q[b])/8.)
    me.transform(Matrix.Scale(.001,4));me.update()
    ob=bpy.data.objects.new(name,me);bpy.context.collection.objects.link(ob);me.materials.append(mat)
    pieces.append(ob)
    return ob
def slab(label,P,start,end,code,r=.1):
    return form(label,[(start,P),(end,P)],code,r)
def screw(u,v,x,rad):
    slab('Screw • inset',circ(u,v,rad),x-.23,x+.29,4,.055)
    form('Screw • machined lip',[(x+d,circ(u,v,rad*rr)) for d,rr in [(.04,.99),(.37,.98),(.43,.84),(.287,.753),(.04,.752)]],7,.0,loop=True)
    form('Screw • key',[(x+d,circ(u,v,rad*rr,12)) for d,rr in [(.195,.716),(.329,.671),(.322,.346),(.185,.29)]],3,0,loop=True)
    slab('Dark hex drive',circ(u,v,rad*.356,6),x+.294,x+.304,4,0.)
def teeth(start,num,depth,step,hw):
    for j in range(num):
        Y=start+step*j
        band=[(depth-3.97,-hw+.82),(depth-2.73,-hw),(depth-1.99,-hw),(depth,-hw+1.98),(depth,hw-1.98),(depth-1.99,hw),(depth-2.73,hw),(depth-3.97,hw-.82)]
        form('Land %02d • '%(j+1)+mount,[(Y-2.68,band),(Y+2.68,band)],0,.142,along=True)
        if j<num-1 and (j%3==2):
            slab('Recess • witness',poly(Y+step*.5,0,.61,4.12,.17),depth-3.91,depth-3.726,5,.037)
def geom(o):
    m=o.data;m.calc_loop_triangles()
    a=np.empty(3*len(m.vertices),'f');m.vertices.foreach_get('co',a)
    t=np.empty(3*len(m.loop_triangles),'i');m.loop_triangles.foreach_get('vertices',t)
    T=np.array(o.matrix_world);return (a.reshape(-1,3)@T[:3,:3].T+T[:3,3])*1000,t.reshape(-1,3)
def save_rig(k,name):
    V=[];F=[];N=[];UV=[];offset=0
    for ob in pieces:
        me=ob.data;p,f=geom(ob);loops=np.array([list(t.loops) for t in me.loop_triangles])
        V.append(p);F.append(f+offset);offset+=len(p)
        n=np.array([v.vector[:] for v in me.corner_normals])[loops]
        N.append(n)
        uv=np.array([v.uv[:] for v in me.uv_layers[0].data])[loops];uv[:,:,1]=1.-uv[:,:,1]
        UV.append(uv)
    p=np.vstack(V);t=np.vstack(F);n=np.vstack(N);uv=np.vstack(UV)
    np.savez(w/f'rail{k}.npz',p=p,f=t)
    pos=(p*.001@bind[:3,:3].T+bind[:3,3])/[.01,-.01,.01]
    no=(n@bind[:3,:3].T)*[1,-1,1];no/=np.maximum(np.linalg.norm(no,axis=2,keepdims=True),1e-8)
    with (src/(name+'.bin')).open('wb') as h:
        h.write((json.dumps(dict(vertices=len(p),triangles=len(t),uv_sets=2,bone='WPN_root'))+'\n').encode())
        for data in [pos.astype('f'),t.astype('i'),no.astype('f'),uv.astype('f'),uv.astype('f')]:data.tofile(h)
    # Reference receives no export. Store in the same art frame so the rail can be edited in place.
    v,f=raw(source(base,k,1)/'receiver.bin');me=bpy.data.meshes.new('Current receiver LOD0');me.from_pydata((v*.001).tolist(),[],f.tolist());me.update()
    body=bpy.data.objects.new('Reference • equipped frame 0',me);bpy.context.collection.objects.link(body);body.hide_select=True
    bpy.ops.object.select_all(action='DESELECT')
    for ob in pieces:ob.select_set(True)
    bpy.context.view_layer.objects.active=pieces[0]
    for area in bpy.context.screen.areas:
        if area.type=='VIEW_3D':
            a=area.spaces.active;a.clip_start=.00012;a.clip_end=20.;a.region_3d.view_distance=.56;a.region_3d.view_location=(0,-.319,.054)
            a.region_3d.view_rotation=(-Vector((1.,-.29,-.39))).to_track_quat('-Z','Y')
            a.overlay.show_overlays=False
    bpy.ops.wm.save_as_mainfile(filepath=str(src/(name+'.blend')),compress=True,relative_remap=True)
    print(name,len(pieces),len(t),'tris',flush=True)
blank();mat=trim_material();pieces=[]
for mount in ('right','left'):
    # Keep the central helix visible. The rail shoulder keys into the fixed upper frame.
    slab('Carbon seat • foundation',poly(340.5,0,75.,14.,3.9),17.9,22.56,1,.31)
    slab('Carbon seat • return line',poly(340.5,0,74.3,13.53,3.84),22.46,22.92,4,.132)
    slab('Carbon seat • continuous web',poly(340.5,0,73.8,15.8,3.92),22.82,24.67,0,.196)
    slab('Carbon seat • top inlay',poly(340.5,7.95,55.75,.66,.23),22.87,23.77,6,.088)
    teeth(315.5,6,28.45,10.,10.4)
    for y in (308.66,372.34):screw(y,0.,24.69,2.86)
save_rig(1,'ObsidianTwin')
blank();mat=trim_material();pieces=[];mount='bottom'
# The bridge bears on the fixed rear collar and lower prow only. All seven animated scales move above it.
slab('Argent bridge • rear anchor',poly(198.94,0,15.4,17.86,2.73),-43.6,-29.35,1,.287)
slab('Argent bridge • forward anchor',poly(450.5,0,37.7,17.,2.8),-41.3,-29.36,1,.316)
slab('Argent bridge • lower spine',poly(336.,0,288.8,16.27,3.41),-30.985,-29.26,1,.246)
slab('Argent bridge • dark seat',poly(336.,0,286.,15.19,2.91),-29.51,-28.87,0,.114)
for i in (-1,1):
    slab('Argent bridge • brushed edge',poly(334.,i*8.18,270.7,.88,.27),-30.20,-29.15,2,.113)
    for k in range(3):
        slab('Argent bridge • amber index',poly(394.+k*4.28,i*8.827,2.15,.52,.18),-30.21,-29.14,5,.063)
teeth(207.5,27,-25.1,10.,10.4)
for y in (198.68,475.68):screw(y,0.,-28.906,3.06)
save_rig(2,'ArgentBridge')
# Reuse the registered light and its two socket records. Remove the old contour-sampled pad only.
for side in (1,2):
    blank()
    native=root/'SourceAssets/DualTactical20261008/FitReview/Repaired'
    fn=native/f'QBZ191-flashlight-{side}.fbx'
    bpy.ops.import_scene.fbx(filepath=str(fn),use_anim=False)
    lamp=next(o for o in bpy.context.scene.objects if o.type=='MESH')
    me=lamp.data
    print('lamp slots',side,[(j,m.name) for j,m in enumerate(me.materials)],flush=True)
    M=lamp.matrix_world.copy();me.transform(M);lamp.parent=None;lamp.matrix_world=Matrix.Identity(4)
    bm=bmesh.new();bm.from_mesh(me)
    faces=[f for f in bm.faces if 'Fitted_Bearing' in me.materials[f.material_index].name]
    if not faces:raise RuntimeError('Native light binding differs')
    bmesh.ops.delete(bm,geom=faces,context='FACES')
    bmesh.ops.delete(bm,geom=[v for v in bm.verts if not v.link_faces],context='VERTS')
    bm.to_mesh(me);bm.free();me.update()
    mat=next(m for m in me.materials if 'Collar' in m.name)
    mount='device';pieces=[];sy=289.027 if side==1 else 293.027
    # Wide coplanar bearing, faceted shoulders, keyed into the original collar.
    slab('Light • bearing',poly(sy,0,38.4,15.12,1.31),20.,21.35,1,.135)
    slab('Light • saddle',poly(sy,0,36.9,16.24,1.48),21.27,22.71,3,.138)
    form('Light • rib',[(22.48,poly(sy,0,36.1,15.43,1.2)),(26.38,poly(sy,0,31.3,14.8,1.07)),(34.41,poly(sy,0,28.4,14.52,1.0))],0,.18)
    for z in (-7.82,7.82):
        slab('Light • lock',poly(sy,z,30.8,1.02,.42),21.66,26.71,0,.12)
    bpy.ops.object.select_all(action='DESELECT');bpy.context.view_layer.objects.active=lamp;lamp.select_set(True)
    for o in pieces:
        o.data.uv_layers[0].name=me.uv_layers[0].name;o.select_set(True)
    bpy.ops.object.join()
    bpy.ops.object.material_slot_remove_unused()
    lamp.name='SM_flashlight_'+str(side)
    bpy.ops.wm.save_as_mainfile(filepath=str(src/f'QBZ191_Light_{side}.blend'),compress=True,relative_remap=True)
    fbx=src/f'SM_flashlight_{side}.fbx'
    bpy.ops.export_scene.fbx(filepath=str(fbx),use_selection=True,object_types={'MESH'},axis_forward='-Y',axis_up='Z',add_leaf_bones=False,bake_anim=False,mesh_smooth_type='FACE',use_tspace=True)
    blank()
    bpy.ops.import_scene.fbx(filepath=str(fbx),use_anim=False)
    ob=next(o for o in bpy.context.scene.objects if o.type=='MESH')
    p,f=geom(ob)
    print('new lamp',side,len(f),p.min(0),p.max(0),flush=True)
    np.savez(w/f'lamp{side}.npz',p=p,f=f)
