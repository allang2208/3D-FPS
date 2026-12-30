"""CAD -> non-destructive Blender solid master + Mikk-ready game mesh/atlas input."""
import bpy,bmesh,json,sys,math
from pathlib import Path
import numpy as np
from mathutils import Vector
sys.path.insert(0,str(Path(__file__).parent))
from paths import WORK,out
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.preferences.filepaths.save_version=0
sc=bpy.context.scene
sc.unit_settings.system='METRIC'
sc.unit_settings.length_unit='MILLIMETERS'
doc=json.loads((WORK/'solids.json').read_text())
MATS={};COLS={}; mm=.000218
for k,(hexcode,r,m,noise) in doc['materials'].items():
    col=tuple(((v/255+.055)/1.055)**2.4 for v in bytes.fromhex(hexcode))
    mat=bpy.data.materials.new(k)
    mat.diffuse_color=(*col,1)
    mat.use_nodes=True
    bs=mat.node_tree.nodes.get('Principled BSDF')
    bs.inputs['Base Color'].default_value=(*col,1)
    bs.inputs['Roughness'].default_value=r
    bs.inputs['Metallic'].default_value=m
    if k in ['SightCyan','CyanCore','RearGuide']:
        glow={'SightCyan':(0.,.301,.434,1.),'CyanCore':(0.,.545,.672,1.),'RearGuide':(.008,.03,.041,1.)}
        bs.inputs['Emission Color'].default_value=glow[k]
        bs.inputs['Emission Strength'].default_value=2.15
    if k in ['light','ruby','lensdot']:
        bs.inputs['Emission Color'].default_value=(*col,1)
        bs.inputs['Emission Strength'].default_value=2.0
    if k=='glass':
        bs.inputs['Alpha'].default_value=.18
        bs.inputs['Coat Weight'].default_value=.65
        bs.inputs['Coat Roughness'].default_value=.06
        mat.diffuse_color=(*col,.19)
        mat.surface_render_method='DITHERED'
    MATS[k]=mat
def W(p):x,y,d=p;return ((x-823.5)*mm,-d*mm,(300-y)*mm)
def source(i,p):
    k=p['group'];m=p['material']
    if k not in COLS:
        c=COLS[k]=bpy.data.collections.new(k)
        sc.collection.children.link(c)
    name='P18_%03d_'%i+p['name']
    mesh=bpy.data.meshes.new(name);mesh.from_pydata([W(x)for x in p['v']],[],p['f'])
    bm=bmesh.new();bm.from_mesh(mesh)
    bmesh.ops.remove_doubles(bm,verts=list(bm.verts),dist=.000001)
    bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
    if bm.calc_volume(signed=True)<0:bmesh.ops.reverse_faces(bm,faces=list(bm.faces))
    if p['axis']!='loft' and not p.get('silk'):
        bmesh.ops.dissolve_limit(bm,angle_limit=.0001,verts=list(bm.verts),edges=list(bm.edges),use_dissolve_boundaries=False)
    for e in bm.edges:e.smooth=e.is_manifold and e.calc_face_angle(0)<(1.05 if p.get("silk") else .65)
    for f in bm.faces:f.smooth=True
    bm.to_mesh(mesh);bm.free();mesh.update()
    mesh.materials.append(MATS[m])
    o=bpy.data.objects.new(name,mesh);COLS[k].objects.link(o)
    o['finish']=m;o['module']=k;o['bone']=p['bone'];o['detail']=p['level'];o['part_id']=i
    o['finish_zone']=p.get('finish_zone','Original')
    if p['bevel']>.02:
        b=o.modifiers.new('Edge break','BEVEL')
        b.width=mm*p['bevel'];b.segments=6 if p['bevel']>1.2 else 3
        b.limit_method='ANGLE';b.angle_limit=.48;b.harden_normals=True
        b.use_clamp_overlap=True
    if p.get('silk'): return o
    q=o.modifiers.new('Face weighting','WEIGHTED_NORMAL');q.keep_sharp=True;q.weight=65
    return o
obs=[source(i,p) for i,p in enumerate(doc['parts'])]
def view():
    # Store a useful left elevation as the initial workbench orientation, without opening a viewport.
    from mathutils import Euler
    for screen in bpy.data.screens:
        for a in screen.areas:
            if a.type=='VIEW_3D':
                sp=a.spaces.active
                sp.shading.type='SOLID';sp.shading.color_type='MATERIAL';sp.shading.show_cavity=True
                sp.clip_start=.0005;sp.overlay.show_overlays=False
                r=sp.region_3d;r.view_distance=.31;r.view_location=(-.032,0,-.017)
                r.view_rotation=Euler((math.pi/2,0,0)).to_quaternion();r.view_perspective='ORTHO'
view()
sc['asset']='G18 / PULSE-18 • exterior • Model R5'
bpy.context.view_layer.update()
bpy.ops.wm.save_as_mainfile(filepath=str(out()/'P18_CAD.blend'),compress=True)
for o in obs:
    b=o.modifiers.get('Edge break')
    if b:b.segments=(3 if o['finish_zone']=='Control' else (4 if b.width>=mm*2.1 else (3 if o['detail']>1 and b.width>=mm*.9 else (2 if b.width>=mm*.53 else 1))))
    t=o.modifiers.new('Export tessellation','TRIANGULATE');t.keep_custom_normals=True
bpy.context.view_layer.update()
dg=bpy.context.evaluated_depsgraph_get()
evaluated=[bpy.data.meshes.new_from_object(o.evaluated_get(dg),preserve_all_data_layers=True,depsgraph=dg) for o in obs]
for o,geo in zip(obs,evaluated):
    o.modifiers.clear();o.data=geo
    geo.uv_layers.new(name='UVMap')
    o.select_set(True)
bpy.context.view_layer.objects.active=obs[0]
bpy.ops.object.mode_set(mode='EDIT')
bpy.ops.mesh.select_all(action='SELECT')
bpy.ops.uv.smart_project(angle_limit=math.radians(64),island_margin=.00125,area_weight=.28,correct_aspect=True,
                         scale_to_bounds=False,margin_method='ADD',rotate_method='AXIS_ALIGNED')
bpy.ops.object.mode_set(mode='OBJECT')
attrs={k:[] for k in ('co','no','uv','mat','part','tri')}
vcount=0
for o in obs:
    me=o.data;v=len(me.vertices);n=len(me.loops)
    points=np.empty((v,3),'f');me.vertices.foreach_get('co',points.ravel())
    norm=np.empty((n,3),'f');me.corner_normals.foreach_get('vector',norm.ravel())
    uv=np.empty((n,2),'f');me.uv_layers.active.data.foreach_get('uv',uv.ravel())
    idx=np.empty(n,'i');me.loops.foreach_get('vertex_index',idx)
    # Reserve a high-density strip above the main pack for the hero stencils and OLED.
    raw=uv.copy();uv[:,0]=.002+raw[:,0]*.996;uv[:,1]=.002+raw[:,1]*(3210/4096)
    part=doc['parts'][o['part_id']]
    name=part['name'];f=part['material']
    if name.startswith(('Enamel foundation','OLED glass')):
        corners=points[idx]/mm
        x=corners[:,0]+823.5;y=300.-corners[:,2];d=abs(corners[:,1])
        is_screen=name.startswith('OLED')
        # Split at the cap, keeping the trim faces and all inside returns in the general pack.
        face=np.all(d.reshape(-1,3)>(54.23 if is_screen else 55.98),axis=1).repeat(3)
        right=name.endswith('_R')
        if is_screen:
            uv[face,0]=(3632.+(x[face]-808.)*5)/4096
            uv[face,1]=((3457 if not right else 3717)-(y[face]-160.)*5)/4096
        else:
            uv[face,0]=(16+(x[face]-359.)*5)/4096
            uv[face,1]=((3618 if not right else 4032)-(y[face]-143.)*5)/4096
    iron=['SightCyan','RearGuide','SightMatte','SightLip','LightTrap','CyanCore']
    if f in iron:
        i=iron.index(f)
        uv[:]=(raw*85+np.array([3651+142*(i%3),3840+137*(i//3)],'f'))/4096
    me.uv_layers.active.data.foreach_set('uv',np.ascontiguousarray(uv,'f').ravel())
    attrs['co'].append(points*1000);attrs['no'].append(norm.reshape(-1,3,3));attrs['uv'].append(uv.reshape(-1,3,2))
    attrs['mat'].append(np.full(n//3,list(MATS).index(o['finish']),'i'))
    attrs['part'].append(np.full(n//3,o['part_id'],'i'))
    attrs['tri'].append(idx.reshape(-1,3)+vcount);vcount+=v
    o.select_set(False)
np.savez(WORK/'bake.npz',**{k:np.concatenate(v)for k,v in attrs.items()})
print('FORM',len(obs),'SOLIDS',vcount,'VERTICES',sum(len(x) for x in attrs['tri']),'TRIANGLES',flush=True)
bpy.ops.wm.save_as_mainfile(filepath=str(WORK/'UV.blend'),compress=True)
