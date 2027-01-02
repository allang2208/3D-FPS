"""Build the twelve-cell R3 game geometry from the approved editable master. Blender 5.1."""
from pathlib import Path
from mathutils import Vector as V
from mathutils.bvhtree import BVHTree
from collections import Counter
import bpy, sys, os, json, math, hashlib, re

here=Path(__file__).resolve().parent
out=Path(sys.argv[sys.argv.index('--')+1]).absolute()
if out.exists() or out.resolve()!=out:
    raise ValueError('A new unlinked output directory is required')
spec=json.loads((here/'recipe.json').read_bytes())
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
if sha(Path(bpy.data.filepath))!=spec['master'] or bpy.app.version_string!=spec['blender']:
    raise ValueError('Use the registered Master.blend and Blender release')
out.mkdir(parents=True)
scene=bpy.context.scene
scene.frame_set(1)
parts={s:[] for s in ('Base','Yoke','Head')}
slots=['Black','Graphite','Steel','Mirror','Emitter','Cover']
kinds={1:'Graphite',2:'Black',3:'Graphite',4:'Black',5:'Black',6:'Black',7:'Steel',
       8:'Steel',9:'Mirror',10:'Steel',11:'Emitter',12:'Mirror',13:'Mirror',14:'Steel',
       15:'Black',16:'Graphite',17:'Cover'}
for obj in list(scene.objects):
    if not obj.parent or obj.type not in ('MESH','CURVE','FONT'):continue
    part={'SL12':'Base','PAN':'Yoke','TILT':'Head'}.get(obj.parent.name.split()[0])
    if not part:continue
    if obj.name.startswith(('Diamond cut','Silicone','Die contact','Gold contact')) or '交织股' in obj.name:continue
    if obj.type=='CURVE':
        obj.data.bevel_resolution=1
        if '绝缘层' in obj.name:obj.data.bevel_depth=.0063
    for mod in obj.modifiers:
        if mod.type=='BEVEL':mod.segments=1
    if obj.type=='MESH' and len(obj.data.vertices)>64 and not obj.name.startswith('AR '):
        dec=obj.modifiers.new('R2 density','DECIMATE')
        dec.ratio=.21 if len(obj.data.vertices)>500 else .36
        dec.use_collapse_triangulate=True
    parts[part].append(obj)
graph=bpy.context.evaluated_depsgraph_get()
def point(p):return (-100*p.y,100*p.x,100*p.z)
def vector(p):return (-p.y,p.x,p.z)

def evaluate(src):
    obj=src.evaluated_get(graph)
    me=obj.to_mesh()
    if me is None:return [],[],[],[]
    mat=[kinds[int(m.name.split()[0])] for m in me.materials if m]
    if '绝缘层' in src.name:mat=['Steel']
    matrix=obj.matrix_world.to_3x3().inverted_safe().transposed()
    me.calc_loop_triangles()
    cn=me.corner_normals
    verts=[point(obj.matrix_world@v.co) for v in me.vertices]
    faces=[];channels=[];normals=[]
    for tri in me.loop_triangles:
        if tri.area<1.e-8:continue
        faces.append(tuple(tri.vertices))
        channels.append(mat[tri.material_index] if mat else 'Black')
        normals.extend(vector((matrix@cn[i].vector).normalized()) for i in tri.loops)
    obj.to_mesh_clear()
    return verts,faces,channels,normals

def corner(path,central=False):
    # Protect all four cardinal directions plus clipped junctions on the cup boundary.
    n=len(path)
    marks=set()
    def split(a,b):
        if b-a<=1:return
        start=path[a%n]; d=path[b%n]-start
        dist2,k=max((((path[i%n]-start).cross(d)).length_squared/d.length_squared,i) for i in range(a+1,b))
        if central and b-a>4 and dist2<0.000115**2:k=(a+b)//2
        if (central and b-a>4) or dist2>(0.000115**2):
            marks.add(k%n)
            split(a,k);split(k,b)
    for k in range(0,n,n//4):
        marks.add(k);split(k,k+n//4)
    return sorted(marks)

def patch_loop(src, original_count, levels, ray_indices):
    # Local grid remeshing. For each retained corner take its own quadrant's
    # normal from the high surface, preserving the existing hard optical edges.
    data=src.data
    graphmat=src.matrix_world
    normal=graphmat.to_3x3().inverted_safe().transposed()
    donor=data.corner_normals
    n=original_count
    source_rows=len(data.vertices)//n
    assert source_rows*n==len(data.vertices)
    verts=[point(graphmat@data.vertices[r*n+j].co) for r in levels for j in ray_indices]
    faces=[]; channels=[]; normals=[]
    stride=len(ray_indices)
    for i,r in enumerate(levels):
        k=(i+1)%len(levels)
        prev=(levels[k]-1)%source_rows
        for t,j in enumerate(ray_indices):
            last=(t+1)%stride
            right=(ray_indices[last]-1)%n
            ids=(i*stride+t,i*stride+last,k*stride+last,k*stride+t)
            cs=[(r,j,0),(r,right,1),(prev,right,2),(prev,j,3)]
            ns=[vector((normal@donor[(a*n+b)*4+c].vector).normalized())for a,b,c in cs]
            material=kinds[int(data.materials[data.polygons[r*n+j].material_index].name.split()[0])]
            for f in ((0,1,2),(0,2,3)):
                faces.append(tuple(ids[p] for p in f));channels.append(material)
                normals.extend(ns[p]for p in f)
    return verts,faces,channels,normals

def grille(src):
    # Each wire is seen from +X through the retained bars. A shallow two-slope
    # sweep preserves the actual hexagonal openings, gauge and metal highlights.
    verts=[];faces=[];channels=[];normals=[]
    assert len(src.data.splines)==320
    x=V((1,0,0))
    for spline in src.data.splines:
        coord=[src.matrix_world@p.co.xyz for p in spline.points]
        center=sum(coord,V())/len(coord)
        off=len(verts)
        ns=[]
        for p in coord:
            d=(p-center).normalized()
            r=src.data.bevel_depth
            verts.extend([point(p-r*d),point(p+r*x),point(p+r*d)])
            ns.extend([vector((.23*x-d).normalized()),vector(x),vector((.23*x+d).normalized())])
        for i in range(6):
            j=(i+1)%6
            for r in range(2):
                a=i*3+r;b=j*3+r
                for f in ((a,b,b+1),(a,b+1,a+1)):
                    u,v,w=[V(verts[off+p])for p in f]
                    if (v-u).cross(w-u).y<0:f=f[::-1]
                    faces.append(tuple(off+p for p in f));channels.append(kinds[int(src.data.materials[0].name.split()[0])])
                    normals.extend(ns[p] for p in f)
    return verts,faces,channels,normals

def error_mm(a,b):
    # Two-way source-to-candidate sampling, tied to each independent mechanical part.
    def directed(x,y):
        tree=BVHTree.FromPolygons(y[0],y[1],all_triangles=True)
        return [tree.find_nearest(p)[3]*10 for p in x[0]]
    vals=sorted(directed(a,b)+directed(b,a))
    return vals[-1],vals[int((len(vals)-1)*.99)]

def merge(dest,src):
    off=len(dest[0]);dest[0].extend(src[0])
    dest[1].extend(tuple(off+i for i in f)for f in src[1])
    dest[2].extend(src[2]);dest[3].extend(src[3])

def rebuild(o,original):
    name=o.name
    if name.startswith('REF ') and 'Truncated dish'in name:
        indices=corner([p.co for p in list(o.data.vertices)[288:432]],True)
        return 'cup-profile',patch_loop(o,144,[0,1,2,4,5,6,7,11,15,19,23,27,31,35,36],indices)
    if name.startswith('REF ')and 'Turned seam'in name:
        curve=o.data
        s=curve.splines[0];points=[x.co.copy()for x in s.points]
        keep=corner([x.xyz for x in points])
        curve.splines.remove(s)
        s=curve.splines.new('POLY');s.use_cyclic_u=True;s.points.add(len(keep)-1)
        for target,index in zip(s.points,keep):target.co=points[index]
        curve.bevel_resolution=0;graph.update()
        return 'rim-rail',evaluate(o)
    if '蜂窝隔网'in name:return 'hex-channel',grille(o)
    if name.startswith(('AR ','Sleeve','Six scallops','Bail ','Top  /  薄盖','Power  /  I','LED ','COB ','Guard rail','Reflective floor')):
        return 'retain',original
    for tag,n,q,target in [('Fine dark seal',72,10,20),('Tube  /  合模圈',72,10,24),('Guard  /',192,10,64),
                          ('Seal ',192,10,72),('Hub / draw line',128,10,32),('Outer witness line',256,10,88),
                          ('Rebate  /',240,10,80),('Back  /  合壳密封',224,10,80),('Back  /  抛边',224,10,80)]:
        if name.startswith(tag)and o.type=='MESH' and len(o.data.vertices)==n*q:
            if tag=='Guard  /' and max(o.dimensions)>.215:target=80
            ray_indices=[round(i*n/target)%n for i in range(target)]
            return 'turned-wire',patch_loop(o,n,[0,2,4,6,8],ray_indices)
    if o.type=='CURVE':
        if len(o.data.splines)!=1 or len(o.data.splines[0].points)<10:return 'retain',original
        s=o.data.splines[0]
        raw=[q.co.copy() for q in s.points]
        if s.use_cyclic_u and len(raw)%4==0:
            keep=corner([p.xyz for p in raw])
            o.data.splines.remove(s)
            s=o.data.splines.new('POLY');s.use_cyclic_u=True
            s.points.add(len(keep)-1)
            for v,j in zip(s.points,keep):v.co=raw[j]
        o.data.bevel_resolution=0
        graph.update()
        return 'bead',evaluate(o)
    if o.type=='FONT':
        o.data.resolution_u=4
        o.data.bevel_resolution=0
        graph.update()
        return 'engraving',evaluate(o)
    dec=o.modifiers.get('R2 density')
    if dec is None or len(original[1])<36:return 'retain',original
    initial=dec.ratio
    cap=.41 if name.startswith(('Rear heat','Heat sink','Head lock','Pressure casting','Optical tray','Rear taper'))else .28
    if name.startswith(('Chip frame','Emitter seat','Retainer pin','Vent fastener','Handle lock','Top bracket')):cap=.33
    for ratio in (.32,.48,.67,.82):
        dec.ratio=initial*ratio;graph.update()
        cand=evaluate(o)
        if len(cand[1])<12 or set(cand[2])!=set(original[2]):continue
        err,p99=error_mm(original,cand)
        if err<=cap and p99<=cap*.8:return 'local-collapse',cand
    return 'retain',original

results=[];buffers={}
for part,objects in parts.items():
    group=([],[],[],[])
    for obj in objects:
        old=evaluate(obj)
        if part!='Head':
            merge(group,old);continue
        label,geo=rebuild(obj,old)
        if not old[1] and not geo[1]:continue
        if not geo[1]:raise ValueError(obj.name)
        d,p99=error_mm(old,geo) if label!='retain'else (0,0)
        if d>0.41:
            label,geo,d,p99='retain-precision',old,0.,0.
        results.append(dict(name=obj.name,mode=label,old=len(old[1]),triangles=len(geo[1]),max_mm=d,p99_mm=p99))
        merge(group,geo)
    buffers[part]=group
    print('PART',part,len(group[1]),flush=True)
if len(buffers['Base'][1])!=9850 or len(buffers['Yoke'][1])!=46674:raise RuntimeError('Assembly input changed')
if sum(x['old']for x in results)!=202063:raise RuntimeError('Head edition changed')
if len([t for t in results if t['mode']=='cup-profile'])!=12:raise ValueError('expected 12 optical cells')
(out/'components.json').write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding='utf8')
# Keep the original R2 deck and trunnion triangulation. The head geometry is shared
# between the pivoted moving piece and the world-aligned placement mesh.
bpy.ops.wm.read_factory_settings(use_empty=True)
scene=bpy.context.scene
scene.unit_settings.system='METRIC'
scene.unit_settings.scale_length=.01
bpy.context.preferences.filepaths.save_version=0
materials={key:bpy.data.materials.new('SL12_'+key)for key in slots}
records={}
for role in ('Head','Preview'):
    name='SM_SL12_'+role
    pv=spec['parts'][name]['pivot']
    verts,faces,channels,ns=[],[],[],[]
    for section in (('Head',) if role=='Head'else ('Base','Yoke','Head')):
        src=buffers[section]
        offset=len(verts)
        verts.extend((x,y,z-pv)for x,y,z in src[0])
        faces.extend(tuple(i+offset for i in tri)for tri in src[1])
        channels.extend(src[2]);ns.extend(src[3])
    mesh=bpy.data.meshes.new(name)
    mesh.from_pydata(verts,[],faces)
    for slot in slots:mesh.materials.append(materials[slot])
    mesh.polygons.foreach_set('material_index',[slots.index(k)for k in channels])
    mesh.polygons.foreach_set('use_smooth',[True]*len(faces))
    mesh.normals_split_custom_set(ns)
    # R2 convention: local dominant projection, with no shared texture atlas.
    # Keep its handedness and triangle-local parameterization even for new panels.
    layer=mesh.uv_layers.new(name='Surface')
    for face in mesh.polygons:
        a=max(range(3),key=lambda i:abs(face.normal[i]))
        start=mesh.vertices[face.vertices[0]].co
        width=max((mesh.vertices[k].co-start).length for k in face.vertices)
        for k in face.loop_indices:
            p=(mesh.vertices[mesh.loops[k].vertex_index].co-start)/max(.00001,width)
            layer.data[k].uv=(.5+p[(a+1)%3]*.49,.5+p[(a+2)%3]*.49)
    ob=bpy.data.objects.new(name,mesh);scene.collection.objects.link(ob)
    ob['PivotCm']=pv;ob['Edition']=spec['edition'];ob['LodScreens']=spec['screens']
    bpy.context.view_layer.objects.active=ob;ob.select_set(True)
    target=out/(name+'.fbx')
    bpy.ops.export_scene.fbx(filepath=str(target),use_selection=True,axis_forward='-Y',axis_up='Z',
        use_space_transform=False,apply_unit_scale=True,add_leaf_bones=False,bake_anim=False,
        mesh_smooth_type='FACE',use_tspace=True)
    ob.select_set(False);ob.hide_set(role=='Preview')
    low=[min(axis)for axis in zip(*verts)];high=[max(axis)for axis in zip(*verts)]
    records[role]=dict(name=name,faces=len(faces),pivot=pv,low=low,high=high,sections=dict(Counter(channels)),fbx=sha(target))
    print('SL12',role,len(faces),low,high,flush=True)
if records['Preview']['faces']-records['Head']['faces']!=spec['baseFaces']:raise ValueError('unpaired head')
if bpy.ops.wm.save_as_mainfile(filepath=str(out/'SL12Game.blend'),compress=True)!={'FINISHED'}:raise RuntimeError('Save failed')
manifest=dict(models=records,author=sha(Path(__file__)),settings=sha(here/'recipe.json'),blend=sha(out/'SL12Game.blend'),
              components=sha(out/'components.json'),version=bpy.app.version_string)
(out/'edition.json').write_text(json.dumps(manifest,indent=2),encoding='utf8')
