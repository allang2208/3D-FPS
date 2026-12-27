"""Rebuild deployed AP meshes without touching donor packages. Units are Blender metres."""
from pathlib import Path
import bpy,bmesh,math,re,json,sys,traceback
from mathutils import Vector,Matrix
sys.path.insert(0,str(Path(__file__).resolve().parent))
from stage import base,write,read,r
from profiles import role,accents
dst=base/'Rooms';dst.mkdir(exist_ok=True)
inputs=read(base/'extract.json')
def total(bm):return sum(len(f.verts)-2 for f in bm.faces)
def hard(bm,edges,w,segments):
    if not edges:return []
    band=bmesh.ops.bevel(bm,geom=edges,affect='EDGES',offset=w,segments=segments,profile=.51,clamp_overlap=True,loop_slide=True,material=-1)
    for f in band['faces']:f.smooth=True
    return band['faces']
def detail_rail(bm,p,d,index,width):
    geo=bmesh.ops.create_cube(bm,size=1,matrix=Matrix.Translation(Vector(p)) @ Matrix.Diagonal((*d,1.)))
    vs=geo['verts'];faces={f for v in vs for f in v.link_faces}
    for f in faces:f.material_index=index
    hard(bm,[e for e in {e for v in vs for e in v.link_edges} if e.calc_length()>=max(d)*.975],width,1)
def stone_top(bm):
    # Rounded perimeter and true 5 mm double edge bevel, original 455 mm support plane.
    old=[f for f in bm.faces if f.material_index==0 and min(v.co.z for v in f.verts)>.403]
    bmesh.ops.delete(bm,geom=old,context='FACES')
    prev=None
    for z,inset in [(.405,.005),(.4065,.0015),(.410,0),(.450,0),(.4535,.0015),(.455,.005)]:
        loop=[]
        for i,(x,y) in enumerate([(.654,.244),(-.654,.244),(-.654,-.244),(.654,-.244)]):
            for j in range(11):
                a=(i+j/10)*math.pi/2
                loop.append(bm.verts.new((x+(.096-inset)*math.cos(a),y+(.096-inset)*math.sin(a),z)))
        if prev:
            for i in range(len(loop)):
                j=(i+1)%len(loop)
                bm.faces.new((prev[i],prev[j],loop[j],loop[i])).smooth=True
        else:bm.faces.new(loop[::-1])
        prev=loop
    bm.faces.new(prev)
def room_deck(bm,lo,hi):
    # Large-format, individually chamfered stone modules. No overlapping second grout grid.
    bmesh.ops.delete(bm,geom=list(bm.verts),context='VERTS')
    nx,ny=10,8
    for i in range(nx):
        for j in range(ny):
            w=(hi[0]-lo[0])/nx;d=(hi[1]-lo[1])/ny
            cx=lo[0]+(i+.5)*w;cy=lo[1]+(j+.5)*d
            loops=[]
            for z,gap in [(lo[2],.0008),(hi[2]-.0013,.0008),(hi[2],.0021)]:
                loops.append([bm.verts.new((cx+u*(w*.5-gap),cy+v*(d*.5-gap),z)) for u,v in [(-1,-1),(1,-1),(1,1),(-1,1)]])
            bm.faces.new(loops[2]);bm.faces.new(loops[0][::-1])
            for l,h in zip(loops,loops[1:]):
                for k in range(4):bm.faces.new([l[k-1],l[k],h[k],h[k-1]])
    # Recessed continuous bed prevents light leaks through joints.
    detail_rail(bm,((hi[0]+lo[0])/2,(hi[1]+lo[1])/2,lo[2]+.0002),(hi[0]-lo[0],hi[1]-lo[1],.0003),0,.00004)
def project(f,uv,finish):
    p=f.normal;k=max(range(3),key=lambda i:abs(p[i]))
    i,j=[(1,2),(2,0),(0,1)][k];sign=1 if p[k]>0 else -1
    for l in f.loops:
        a=l.vert.co
        # UV0 is in material metres, not unit-box coordinates.
        l[uv].uv=(sign*a[i],a[j])
def build(key,row):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.wm.fbx_import(filepath=str(base/'Input'/(key+'.fbx')),use_custom_normals=True)
    ob,=[o for o in bpy.context.scene.objects if o.type=='MESH']
    bpy.context.view_layer.objects.active=ob
    ob.select_set(True)
    me=ob.data;me.transform(ob.matrix_world.copy());ob.parent=None;ob.matrix_world=Matrix.Identity(4)
    if me.has_custom_normals:bpy.ops.mesh.customdata_custom_splitnormals_clear()
    src=row['slots'];roles=[role(key,n) for n in src]
    if 'KP_Dishes' in key and len(me.materials)==2 and [m.name for m in me.materials]==['M_KP_Graphite','M_KP_Porcelain']:
        me.materials.append(bpy.data.materials.new('M_KP_Steel'))
    if len(me.materials)!=len(src):raise ValueError(('slots',len(me.materials),len(src),[m.name for m in me.materials],src))
    for i,mat in enumerate(me.materials):mat.name='S%03d'%i
    ob.name=me.name=key
    bm=bmesh.new();bm.from_mesh(me);bm.normal_update()
    start=total(bm)
    if not start:raise ValueError('empty input')
    lo,hi=[[fn(v.co[i] for v in bm.verts) for i in range(3)] for fn in (min,max)]
    bmesh.ops.remove_doubles(bm,verts=list(bm.verts),dist=.000003)
    bmesh.ops.dissolve_degenerate(bm,edges=list(bm.edges),dist=.0000008)
    bm.normal_update()
    for e in bm.edges:
        if e.is_contiguous and e.calc_face_angle(0)>.70:e.smooth=False
    # Retain atlas seams and separate functional shader areas.
    bmesh.ops.dissolve_limit(bm,angle_limit=math.radians(.18),verts=list(bm.verts),edges=list(bm.edges),delimit={'MATERIAL','UV','SHARP','NORMAL'},use_dissolve_boundaries=False)
    bm.normal_update()
    flat=total(bm)
    leaf='tropicalPlant' in key
    if leaf:
        # Curve long atlas spans into a lightly cupped blade. Hold root sockets fixed.
        bmesh.ops.subdivide_edges(bm,edges=list(bm.edges),cuts=1,use_grid_fill=True)
        bm.normal_update()
        for v in bm.verts:
            t=max(0.,min(1.,(v.co.z-.12)/max(.001,hi[2]-.12)))
            rad=math.hypot(v.co.x,v.co.y)
            a=math.atan2(v.co.y,v.co.x)
            curl=math.sin(rad*8.4+a*3.)*.0065*min(1.,rad*5.)*t
            v.co+=v.normal*curl
            v.co.z-=min(.006,rad*rad*.018)*t
        for f in bm.faces:f.smooth=True
        bm.normal_update()
    details=[]
    def add(p,d,i,width):
        detail_rail(bm,p,d,i,width);details.append((p,d,i))
    proxy='Collision' in roles or ('Collision' in key and 'KR_' not in key)
    text=bool(re.search('KeyboardLegends|WeightMarks|TVDisplay|DeskSeams|OfficeSeams',key))
    if 'Staff_CoffeeTable' in key:stone_top(bm)
    if 'AP_Floor_Living' in key:room_deck(bm,lo,hi)
    bm.normal_update()
    width=.00135
    if re.search(r'AP14_Sofa|Chair|Bench|Towels|Headwall|FoldedLinen|Slippers',key):width=.0046
    if re.search('Door_|Window|Cabinet|Archive|Wardrobe|Front|Console|Vanity|Belt|TVBody|Fixture|PCPorts|Dish|Coffee|Contact|Dressing|Lamp|Hardware|DeskLife|Socket|Workstation|Reading|Routing|Rotor',key):width=.00078
    if 'Glass' in key:width=.00054
    if re.search('Floor|Threshold|Rug|Drapes',key):width=.00086
    if re.search('Wall_|Ceiling_|Slab|Facade|Foundation|Outer|Corner|Landing',key):width=.002
    edges=[]
    if not(proxy or text or leaf or 'AP_Floor_Living' in key):
        for e in bm.edges:
            if not e.is_contiguous or not e.is_manifold or not .72<e.calc_face_angle(0)<2.3:continue
            if e.calc_length()<max(.008,width*5) or any(not v.is_manifold or any(x.calc_length()<width*2.7 for x in v.link_edges) for v in e.verts):continue
            if any(re.search('UI|Display|Clock|Screen|Indicator|Cyan|Guide|Diffuser|Warm|EdgeLight',src[f.material_index]) for f in e.link_faces):continue
            edges.append(e)
    edges=sorted(edges,key=lambda e:-e.calc_length())[:(88 if start>5000 else 54)]
    count=len(edges)
    hard(bm,edges,width,2 if start<10000 else 1)
    if not proxy:accents(key,lo,hi,add)
    # Return edges of frameless glass terminate inside the existing gaskets. No second pane.
    if re.search('AP5_BathShowerGlass|AP7_WindowGlass',key):
        contour=[e for e in bm.edges if e.is_boundary]
        if contour:
            directions={v:v.normal.copy() for e in contour for v in e.verts}
            for e in contour:
                for v in e.verts:
                    if directions[v].length<.8:directions[v]=e.link_faces[0].normal.copy()
            op=bmesh.ops.extrude_edge_only(bm,edges=contour)
            for v in [v for v in op['geom'] if isinstance(v,bmesh.types.BMVert)]:
                source=next((e.other_vert(v) for e in v.link_edges if e.other_vert(v) in directions),None)
                if source:v.co-=directions[source]*.005
    if not proxy and not text and not count and not details and not re.search('Glass|Belt',key):
        # Suppress oversampling in pre-rounded casings while retaining material borders.
        bmesh.ops.dissolve_limit(bm,angle_limit=math.radians(2.1),verts=list(bm.verts),edges=list(bm.edges),delimit={'MATERIAL','UV','SHARP','NORMAL'},use_dissolve_boundaries=False)
    bm.normal_update()
    layer=bm.loops.layers.uv.active or bm.loops.layers.uv.new('UVMap')
    for f in bm.faces:
        slot=roles[f.material_index]
        if slot not in ['Original','Collision'] or all((l[layer].uv-f.loops[0][layer].uv).length_squared<1e-14 for l in f.loops):project(f,layer,slot)
    bmesh.ops.triangulate(bm,faces=list(bm.faces),quad_method='BEAUTY',ngon_method='BEAUTY')
    bm.normal_update()
    # Avoid zero UV area at curved bevel junctions. Keep mapped screen art intact.
    for f in bm.faces:
        a,b,c=[l[layer].uv for l in f.loops]
        if abs((b-a).cross(c-a))<1e-11:project(f,layer,'fallback')
    bmesh.ops.dissolve_degenerate(bm,edges=list(bm.edges),dist=.0000006)
    high=total(bm);bm.to_mesh(me);bm.free();me.update()
    if (high>=8000 or (not count and not details and high>=600)) and not text and not proxy:
        mod=ob.modifiers.new('Contour reduction','DECIMATE');mod.decimate_type='COLLAPSE'
        mod.ratio=.62 if high>100000 else .77 if high>35000 else .88 if high>18000 else .94
        if 'BedRefined' in key:mod.ratio=.90
        if 'Rotor' in key:mod.ratio=.96
        if leaf:mod.ratio=.85
        mod.use_collapse_triangulate=True
        bpy.ops.object.modifier_apply(modifier=mod.name)
    if not proxy:
        norm=ob.modifiers.new('Area normals','WEIGHTED_NORMAL');norm.keep_sharp=True;norm.weight=52
        bpy.ops.object.modifier_apply(modifier=norm.name)
    tri=ob.modifiers.new('Triangulate','TRIANGULATE');tri.keep_custom_normals=True
    bpy.ops.object.modifier_apply(modifier=tri.name)
    ob.data.calc_loop_triangles()
    final=len(ob.data.loop_triangles)
    used=sorted(set(p.material_index for p in me.polygons))
    if min(used)<0 or max(used)>=len(src):raise ValueError('slot overflow')
    for mat in me.materials:mat.use_nodes=False
    bpy.ops.object.select_all(action='DESELECT');ob.select_set(True)
    bpy.ops.export_scene.fbx(filepath=str(dst/(key+'.fbx')),use_selection=True,object_types={'MESH'},axis_forward='-Y',axis_up='Z',bake_anim=False,mesh_smooth_type='FACE',use_tspace=True,add_leaf_bones=False)
    return dict(path=row['path'],slots=src,used=used,roles=roles,source_triangles=row['triangles'],source_export=start,after_dissolve=flat,edge_count=count,radius_mm=1000*width,added=len(details),before_reduction=high,triangles=final,uv=len(me.uv_layers),proxy=proxy,atlas=text)
records={};errors={}
target=dst/'index.json'
if target.exists():records=read(target)
for k,v in inputs.items():
    if k in records:continue
    try:
        rec=build(k,v)
        records[k]=rec
        if len(records)%10==0:write(target,records)
    except Exception:
        errors[k]=traceback.format_exc();write(dst/'fail.json',errors)
        if len(errors)>=8:break
write(target,records);write(dst/'fail.json',errors)
print('AP22 remeshed',len(records),'errors',len(errors),flush=True)
if errors:raise RuntimeError(next(iter(errors.values())))
