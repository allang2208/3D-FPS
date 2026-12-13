"""Derive static meshes in cm from the approved R2 master. Do not save the render scene."""
import sys, bpy, math, json, random
from pathlib import Path
out=Path(sys.argv[sys.argv.index('--')+1])
out.mkdir(parents=True, exist_ok=True)
scene=bpy.context.scene
refined='--amber-r4' in sys.argv[sys.argv.index('--')+2:]
amber=refined or '--amber' in sys.argv[sys.argv.index('--')+2:]
group_scale=1.5 if amber else 1.0
z_anchor=2.0*(1-group_scale)
bpy.ops.object.select_all(action='DESELECT')
# The approved master is in metres. Refit the two measurement datums separately,
# keeping the quartz and link wire isotropic. The common shrine stood 429 cm
# above ground with a 180 cm base radius. The runtime places the origin at -2 cm.
from mathutils import Matrix
sys.path.insert(0,str(Path(__file__).resolve().parent))
import sculpt, restraints
if refined:import amber_detail as detail
plate_xy=180./200.
plate_z=32./24.
quartz=1.16
shift=.32-.24*quartz
roles={s:[] for s in ('Stone','Harness','Crystal','Veins','Dust')}
source_parts=[ob for ob in scene.objects if ob.parent and ob.type in {'MESH','CURVE'}]
for ob in source_parts:
    key=int(ob.users_collection[0].name[:2])
    if key in (1,2):
        ob.matrix_world=Matrix.Translation((0,0,shift)) @ Matrix.Scale(quartz,4) @ ob.matrix_world
    elif key in (6,7):
        ob.matrix_world=Matrix.Diagonal((plate_xy,plate_xy,plate_z,1.)) @ ob.matrix_world
# Re-run the original restraint recipe with new end points, retaining circular links.
for token,label in [('leather','leather'),('dark','Black oxide'),('iron','Forged iron'),('bronze','Worn bronze')]:
    sculpt.MAT[token]=bpy.data.materials['TE • '+label]
restraints.MID=sculpt.MID*quartz+shift
restraints.TOP=.32
restraints.RAD=sculpt.RAD*quartz
rig=sculpt.layer('Game • refitted restraints')
restraints.restraints(rig,anchor_radius=1.644*plate_xy)
if amber:
    # One centred elongated ring. Local X follows each simulated segment.
    link_layer=sculpt.layer('09 • Dynamic tether prototype')
    link=sculpt.oval(link_layer,'Swept link',sculpt.ZERO,sculpt.X,sculpt.Y,.05145,.025,.00945,'iron',12,14)
    if refined:
        detail.forge_link(link)
        detail.fittings(rig,restraints.TOP,1.644*plate_xy,restraints.MID,restraints.RAD)
    roles['Link']=[(link,'Iron')]
bpy.context.view_layer.update()
parts=[ob for ob in source_parts if int(ob.users_collection[0].name[:2]) not in (3,4,5)]
for obj in parts+list(rig.all_objects):
    key=int(obj.users_collection[0].name[:2])
    if key==8:
        if not amber or obj.type!='MESH':continue
        # Each six-vertex grain in the master has a bevel for macro shots.
        # Keep whole grains instead of decimating a cloud of submillimetre bevels.
        spots=[]
        vv=obj.data.vertices
        for k in range(0,len(vv)-5,18):
            point=(vv[k].co+vv[k+2].co)*.5
            radius=(vv[k].co-vv[k+2].co).length*.5
            if radius<.005:continue
            spots.append((obj.matrix_world@point,(radius*1.35,radius*1.18,radius*1.14)))
        if spots:
            moss='moss' in obj.name.lower()
            aggregate=sculpt.facets(rig,'Weathered joints',spots,'leather')
            aggregate.data.polygons.foreach_set('use_smooth',[True]*len(aggregate.data.polygons))
            roles['Stone'].append((aggregate,'Moss' if moss else 'Rock'))
        continue
    if obj.name.startswith('Mineral specks'):
        if refined:detail.inclusion_geometry(obj,rig,roles)
        continue
    if obj.name.startswith('Graduation'):
        if not refined:continue
        # A flush, chisel-shaped inlay. Its hidden underside used to create
        # sub-mm slivers next to the shoulder of the central stone.
        verts=[obj.matrix_world@v.co for v in obj.data.vertices]
        top=sorted(verts,key=lambda p:p.z)[-4:]
        ctr=sum(top,sculpt.ZERO.copy())*.25
        top.sort(key=lambda p:math.atan2(p.y-ctr.y,p.x-ctr.x))
        inner=sorted(range(4),key=lambda i:top[i].length)[:2]
        mid=(top[inner[0]]+top[inner[1]])*.5
        for i in inner:top[i]=top[i].lerp(mid,.32)
        plate=sculpt.mesh(rig,'Brass rule mark',top,[(0,1,2,3)],'bronze')
        roles['Stone'].append((plate,'Bronze'))
        continue
    if amber and key==5:continue
    role='Crystal' if key==1 else 'Veins' if key==2 else 'Harness' if key in (3,4,5) else 'Stone'
    if amber and key==4 and obj.location.z<1.0:role='Stone'
    m=obj.data.materials[0].name
    mat={'Stone':'Rock','Harness':'Iron'}.get(role,role)
    if 'Worn bronze' in m: mat='Bronze'
    if amber and key==4 and 'Worn bronze' not in m: mat='Iron'
    # Ground hardware shares the foundation pivot.
    if 'receiver' in m: mat='Receiver'
    if refined and role=='Crystal':
        for mod in obj.modifiers:
            if mod.type=='BEVEL':
                mod.width=.0082
                mod.segments=4
                mod.profile=.56
    if role=='Veins':
        if obj.name.endswith('02') and not amber: continue
        obj.data.bevel_resolution=0
        obj.data.bevel_depth=(.00325 if obj.name.endswith('00') else .00288) if refined else .0037
    if role!='Crystal':
        for mod in obj.modifiers:
            if mod.type=='BEVEL':
                mod.segments=2 if refined and key==4 and obj.location.z>1. else 1
        if obj.type=='MESH' and len(obj.data.vertices)>100 and not (refined and key==4 and obj.users_collection[0].name.startswith('04.5')):
            dec=obj.modifiers.new('Game','DECIMATE')
            dec.ratio=(.30 if amber else .12) if key==6 else .26 if key==5 or key==3 else .41
            if refined and key==3:dec.ratio=.38
            if refined and key==4:dec.ratio=.61 if role=='Harness' else .41
            dec.use_collapse_triangulate=True
    roles[role].append((obj,mat))
graph=bpy.context.evaluated_depsgraph_get()
# Coordinates below are explicitly converted to centimetres. FBX must therefore
# treat one Blender unit as one centimetre, never another 100x multiplier.
scene.unit_settings.system='METRIC'
scene.unit_settings.scale_length=.01
mats={m:bpy.data.materials.new('TE_'+m) for m in ('Rock','Receiver','Bronze','Iron','Crystal','Veins','Dust','Moss')}
record={}
for role,selection in roles.items():
    verts=[];faces=[];slots=[];normals=[];metadata=[]
    name='SM_TE_'+role
    for src,mat in selection:
        ob=src.evaluated_get(graph)
        me=ob.to_mesh()
        start=len(verts)
        for v in me.vertices:
            x,y,z=ob.matrix_world@v.co
            verts.append((100*x,100*y,100*z))
            if refined:
                if mat in ('Iron','Bronze'):
                    metadata.append(detail.metal_vertex(src,me,v.index,v.normal))
                elif mat=='Veins':
                    strength=(.95 if src.name.endswith('00') else .69 if src.name.endswith('01') else .44)
                    if src.name.startswith('Integral flecks'):strength=.20
                    metadata.append((strength,((v.index//6)*.64173)%1.))
                else:metadata.append((0.,0.))
        matrix=ob.matrix_world.to_3x3().inverted_safe().transposed()
        me.calc_loop_triangles()
        ns=me.corner_normals
        for tri in me.loop_triangles:
            if tri.area<(1.e-8 if amber and role=='Stone' else 1.e-10):continue
            if refined and role=='Stone':
                pts=[me.vertices[k].co for k in tri.vertices]
                longest=max((pts[i]-pts[i-1]).length for i in range(3))
                if 2.*tri.area<.00012*longest:continue
            faces.append(tuple(start+i for i in tri.vertices))
            slots.append(mat)
            for i in tri.loops:
                n=ns[i].vector
                if n.length_squared<1.e-6 or (refined and role=='Stone' and n.dot(tri.normal)<.21):n=tri.normal
                normals.append(tuple((matrix@n).normalized()))
        ob.to_mesh_clear()
    if role=='Dust':
        g=random.Random(852)
        for j in range(58):
            a=g.random()*math.tau
            r=g.uniform(57,104)
            x,y,z=r*math.cos(a),r*math.sin(a),g.uniform(51,318)
            x,y,z=x*quartz,y*quartz,z*quartz+shift*100.
            w=g.uniform(.20,.62)
            k=len(verts)
            verts.extend([(x+w,y,z),(x,y+w,z),(x-w,y,z),(x,y-w,z),(x,y,z+w*1.62),(x,y,z-w*1.62)])
            for h in range(4):
                faces.extend([(k+h,k+(h+1)%4,k+4),(k+(h+1)%4,k+h,k+5)])
                slots.extend(['Dust']*2)
    if amber:
        verts=[(x*group_scale,y*group_scale,z*group_scale+(0 if role=='Link' else z_anchor)) for x,y,z in verts]
    me=bpy.data.meshes.new(name)
    me.from_pydata(verts,[],faces)
    used=sorted(set(slots))
    for m in used:me.materials.append(mats[m])
    me.polygons.foreach_set('material_index',[used.index(m) for m in slots])
    me.update()
    if normals:
        me.polygons.foreach_set('use_smooth',[True]*len(slots))
        me.normals_split_custom_set(normals)
    uv=me.uv_layers.new(name='Metres')
    for p in me.polygons:
        a=max(range(3),key=lambda k:abs(p.normal[k]))
        for idx in p.loop_indices:
            v=me.vertices[me.loops[idx].vertex_index].co
            if role=='Dust':
                mote=me.loops[idx].vertex_index//6
                uv.data[idx].uv=((mote*.61803399)%1.,(mote*.35791)%1.)
            elif amber and role in ('Crystal','Veins'):
                uv.data[idx].uv=((v.x+.52*v.y)/288.,v.z/296.)
            elif amber and role=='Stone' and slots[p.index]=='Receiver' and a==2:
                uv.data[idx].uv=(v.x/202.+.5,v.y/202.+.5)
            else:
                uv.data[idx].uv=(v[(a+1)%3]/100,v[(a+2)%3]/100)
    if refined and role!='Dust':
        detail.finish_uv(me,role,metadata)
    ob=bpy.data.objects.new(name,me)
    scene.collection.objects.link(ob)
    ob.select_set(True)
    bpy.context.view_layer.objects.active=ob
    bpy.ops.export_scene.fbx(filepath=str(out/(name+'.fbx')),use_selection=True,axis_forward='-Y',
        axis_up='Z',use_space_transform=False,apply_unit_scale=True,add_leaf_bones=False,bake_anim=False,mesh_smooth_type='FACE',use_tspace=True)
    ob.select_set(False)
    record[name]={'faces':len(faces),'materials':used}
    print('TE_EXPORTED',name,len(faces),flush=True)
(out/'parts.json').write_text(json.dumps(record,indent=2),encoding='utf8')
(out/'placement.json').write_text(json.dumps(dict(unit='cm',plate_xy=plate_xy,plate_z=plate_z,
    quartz=quartz,shift_cm=shift*100,group_scale=group_scale,z_anchor=z_anchor,
    ground_inset_cm=2,version='AmberR4' if refined else 'AmberR3' if amber else 'ShrineFitR2'),indent=2),encoding='utf8')
