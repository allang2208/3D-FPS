"""Engineering Materials V2. Build in centimetres, write metric Blender and centimetre FBX."""
import bpy
import bmesh
from pathlib import Path
from math import pi, sin, cos, exp, dist, sqrt
from mathutils import Vector
import json
import sys

ROOT = Path(sys.argv[sys.argv.index('--')+1]).resolve()
FBX = ROOT/'FBX'
# Author only in a new workspace. Never save over a hand-corrected master.
if ROOT.is_relative_to(Path("F:/FPSGAMEData/ArtProduction/SourceAssets/Items/EngineeringMaterials").resolve()):
    raise ValueError("Select a separate candidate directory")
for name in ("EngineeringMaterials.blend","SM_EngineeringMaterials.glb","authoring.json"):
    if (ROOT/name).exists() or (ROOT/name).is_symlink():
        raise FileExistsError(ROOT/name)
for channel in ("BC", "ORM", "N"):
    texture = ROOT / "Textures" / f"T_EngineeringMaterials_{channel}.png"
    if not texture.is_file() or texture.resolve() != texture:
        raise ValueError(f"Missing or redirected input: {texture}")
FBX.mkdir(exist_ok=False)
KEY = 'EngineeringMaterials'
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.unit_settings.system = 'METRIC'
scene.unit_settings.scale_length = 1.0
bpy.context.preferences.filepaths.save_version = 0

def build_material():
    mat = bpy.data.materials.new('M_'+KEY)
    mat.use_nodes = True
    nt = mat.node_tree
    shader = nt.nodes.get('Principled BSDF')
    def node(kind,x,y):
        n = nt.nodes.new('ShaderNode'+kind)
        n.location = (x,y)
        return n
    def wire(a,output,b,socket):
        nt.links.new(a.outputs[output],b.inputs[socket])
    for channel, y in [('BC',380), ('ORM',40), ('N',-320)]:
        tex = node('TexImage',-820,y)
        img = bpy.data.images.load(str(ROOT/'Textures'/f'T_{KEY}_{channel}.png'))
        img.colorspace_settings.name = 'sRGB' if channel == 'BC' else 'Non-Color'
        tex.image = img
        tex.label = channel
        if channel=='BC':
            wire(tex,'Color',shader,'Base Color')
        if channel=='ORM':
            sep=node('SeparateColor',-445,y)
            wire(tex,'Color',sep,'Color')
            wire(sep,'Green',shader,'Roughness')
            wire(sep,'Blue',shader,'Metallic')
        if channel=='N':
            normal=node('NormalMap',-445,y)
            wire(tex,'Color',normal,'Color')
            wire(normal,'Normal',shader,'Normal')
    return mat

mat=build_material()

def gauss(x):
    return exp(-x*x)

def lin(start, end, n):
    return [start+(end-start)*i/n for i in range(n+1)]

def uvrect(x,y,u,v,w,h):
    return (u+x*w,v+y*h)

def edge_uv(a,b):
    return (80+1800*a,1610+48*b)

class Part:
    """Build each shell with per-corner UVs. Shared edges have one pair of vertices."""
    def __init__(self, name):
        self.name=name
        self.vertices=[]
        self.index={}
        self.faces=[]
        self.uv=[]
    def face(self, points, uvs):
        ids=[]
        for xyz in points:
            key=tuple(round(x,6) for x in xyz)
            if key not in self.index:
                self.index[key]=len(self.vertices)
                self.vertices.append(tuple(.01*x for x in xyz))
            ids.append(self.index[key])
        self.faces.append(ids)
        self.uv.extend([(u/2048,v/2048) for u,v in uvs])
    def grid(self, xs,ys, position, uv):
        for x,x1 in zip(xs,xs[1:]):
            for y,y1 in zip(ys,ys[1:]):
                quad=[(x,y),(x1,y),(x1,y1),(x,y1)]
                self.face([position(*p) for p in quad],[uv(*p) for p in quad])
    def finish(self):
        data=bpy.data.meshes.new(self.name)
        data.from_pydata(self.vertices,[],self.faces)
        layer=data.uv_layers.new(name='Atlas')
        layer.data.foreach_set('uv',[c for uv in self.uv for c in uv])
        bm=bmesh.new()
        bm.from_mesh(data)
        bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
        for f in bm.faces:
            f.smooth=True
        for e in bm.edges:
            if e.calc_face_angle(0)>.98:
                e.smooth=False
        bm.to_mesh(data)
        bm.free()
        data.update()
        ob=bpy.data.objects.new(self.name,data)
        collection.objects.link(ob)
        ob.data.materials.append(mat)
        return ob

def surface(x,y,z):
    # Project a rectangular grid onto a rounded shell. Strap impressions and corner pleats
    # use the same 3D field on adjacent panels so all six faces stitch together.
    p=(x,y,z)
    c=[max(-a,min(a,t)) for t,a in zip(p,(10.85,10.85,4.85))]
    n=[p[i]-c[i] for i in range(3)]
    length=sqrt(sum(t*t for t in n))
    n=[t/length for t in n]
    dx,dy,dz=12-abs(x),12-abs(y),6-abs(z)
    belt = max(gauss((x/2.08)**4),gauss((y/2.08)**4))
    shoulder = (gauss((abs(x)-2.48)/.46)+gauss((abs(y)-2.48)/.46))
    wrinkle = .035*sin(1.24*x+.7*y+.33*z)*cos(1.7*z-.64*y)
    wrinkle += .052*sin(.74*x-.67*y-.16*z)*cos(.58*y+.82*z)
    for a,b,t in ((dx,dz,x+z),(dy,dz,y-z),(dx,dy,x-y)):
        wave=sin(4.3*b+1.93*a+.33*t+.44*sin(1.51*t))
        wrinkle += gauss(a/3.5)*gauss(b/2.85)*(.097*wave+.058*sin(4.9*a-b+.65*t))
    wrinkle += .062*shoulder * sin(.99*z+.9*y+1.05*x)
    relief=1.15-.148*belt+.088*shoulder+(1-.88*belt)*wrinkle
    if z < -5:
        relief=min(relief,1.15)
    return tuple(c[i]+relief*n[i] for i in range(3))

def coords(a,n):
    # Bias samples into the rolled corners.
    edge=[a-t for t in ([1.15,.79,.46,0] if level<=0 else [1.15,.56,0] if level==1 else [1.15,0])]
    return [-v for v in reversed(edge[1:])]+lin(-edge[0],edge[0],n)+edge[1:]

def bundle():
    ob=Part('Waxed linen • compressed pack')
    xy=coords(12,(44,18,10,6)[level+1])
    zs=coords(6,(20,8,4,2)[level+1])
    for side in (-1,1):
        ob.grid(xy,zs,lambda x,z:surface(x,side*12,z),
                lambda x,z:uvrect((x+12)/24,(z+6)/12,28,26 if side<0 else 578,1000,500))
        ob.grid(xy,zs,lambda y,z:surface(side*12,y,z),
                lambda y,z:uvrect((y+12)/24,(z+6)/12,28,578,1000,500))
        ob.grid(xy,xy,lambda x,y:surface(x,y,side*6),
                lambda x,y:uvrect((x+12)/24,(y+12)/24,1085,26,936,936))
    ob.finish()

def flaps(side,upper):
    # Two closed, thick, folded envelope flaps per side. The lower flap tucks under the upper.
    part=Part(('Right' if side==1 else 'Left')+(' top fold' if upper==1 else ' bottom fold'))
    xs=lin(-1,1,(42,18,10,6)[level+1])
    ts=([0,.055,.12,.24,.44,.69,.87,.94,1] if level<=0 else
        [0,.14,.58,.9,1] if level==1 else [0,.6,1])
    def yz(s,t):
        y=11.34*s
        corner=5.52-.19*abs(s)**9
        lip=-.50 + 5.25*abs(s) + .10*sin(4*s+.42*side) + .09*s*upper
        return y,upper*(corner*(1-t)+lip*t)
    def point(s,t,inner):
        y,z=yz(s,t)
        origin=surface(12*side,y,z)
        foot=.9*gauss(t/.095)+.85*abs(s)**19
        lift=.23+.07*sin(t*6.1+s*4.35)**2+.052*sin(22*s+4*t)*sin(pi*t)
        lift+=.072*gauss((t-.925)/.062)-.085*gauss((t-.765)/.09)
        lift+=.23*gauss(s/.21)*gauss((t-.97)/.24) if upper==1 else 0
        lift-=.055*gauss((1-t)/.036)
        return (origin[0]+side*(lift-.46*foot-(.48 if inner else 0)),origin[1],origin[2])
    def cloth(s,t):
        y,z=yz(s,t)
        return (528+y*41.3,828+z*41.3)
    for inner in (0,1):
        part.grid(xs,ts,lambda s,t:point(s,t,inner),cloth)
    for k in (0,1):
        part.grid(xs,[0,1],lambda s,i:point(s,k,i),
                  lambda s,i:(528+s*468,838+upper*118+i*9))
        part.grid(ts,[0,1],lambda t,i:point(2*k-1,t,i),lambda t,i:(356+t*86,670+i*10))
    part.finish()

def loop_path(axis):
    # q points outward from the centre towards the buckle or the right-hand fold.
    path=[]
    def add(q,z,nq,nz):
        if axis==1: # cross strap must rise over both folded ends and over the longitudinal belt
            under=gauss((q/2.67)**4) if abs(q)<4.6 else 0
            lift=.39*under*nz*nz+.392*nq*nq
        else:
            lift=0
        r=lift-.132
        point=(q+nq*r,z+nz*r,nq,nz)
        if not path or dist(path[-1][:2],point[:2])>.00001:
            path.append(point)
    holes=[-3.88,-.08,3.73]
    steps=(9,5,3,2)[level+1]
    r=1.15
    for i,(q0,z0) in enumerate(((10.85,4.85),(-10.85,4.85),(-10.85,-4.85),(10.85,-4.85))):
        a=pi*i/2
        if i==0 or i==2:
            breaks=[-4.85,4.85]
            if axis==0 and i==0 and level<2:
                breaks=sorted(breaks+[h+j for h in holes for j in (-.43,.43)])
            for z in breaks:
                add(12 if i==0 else -12,z if i==0 else -z,cos(a),sin(a))
        else:
            for q in ([10.85,4.6,3.45,2.65,2.15,1.5,0,-1.5,-2.15,-2.65,-3.45,-4.6,-10.85] if axis else [10.85,-10.85]):
                add(q if i==1 else -q,6 if i==1 else -6,cos(a),sin(a))
        for a1 in lin(a,a+pi/2,steps)[1:]:
            add(q0+r*cos(a1),z0+r*sin(a1),cos(a1),sin(a1))
    return path,holes

def belt(axis, selvage=False):
    path,holes=loop_path(axis)
    part=Part('Ochre selvage' if selvage else ('Cross belt' if axis else 'Front belt'))
    w=.29 if selvage else (1.97 if axis else 2.11)
    center=-2.08 if selvage else 0.
    thick=.073 if selvage else .292
    base=-.015 if selvage else 0.
    bevel=.022 if selvage else .081
    punch=not axis and not selvage and level<2
    top=[(-w+bevel,thick)]
    if punch:
        top.extend([(-.43,thick),(.43,thick)])
    top.append((w-bevel,thick))
    bottom=[(x,0) for x,z in reversed(top)]
    sides=[(w,thick-bevel),(w,bevel)] if level<2 and not selvage else [(w,.52*thick)]
    outline=top+sides+bottom+[(-x,z) for x,z in reversed(sides)]
    def at(pos,x,d):
        q,z,nq,nz=pos
        q+=nq*(base+d)
        z+=nz*(base+d)
        return (q,x+center,z) if axis else (x+center,-q,z)
    def uv(s,x):
        return (1112+s*12,1038+120*x) if selvage else ((s/34.4)*2048,1262+116*x/w)
    def eyelet(h,offset):
        # Stitch circular holes directly into the centre strip on both surfaces.
        # A narrow chamfer and an interior wall remain even at LOD1.
        count=(20,12,8)[level+1]
        angles=lin(-pi*.75,pi*1.25,count)
        def p(x,z,d):
            return (x,-(11.868+d),h+z)
        def t(x,z):
            return uv(offset+z,x)
        rings=[(0,.177),(.05,.15),(thick-.06,.154),(thick,.203)]
        for d,rad in (rings[0], rings[-1]):
            for j in range(4):
                a,b=angles[j*count//4:(j+1)*count//4+1],.43
                corners=[(-b,-b),(b,-b),(b,b),(-b,b),(-b,-b)]
                edge=[(rad*cos(k),rad*sin(k)) for k in a]
                mid=len(edge)//2
                for k in range(len(edge)-1):
                    tri=[corners[j+int(k>=mid)],edge[k],edge[k+1]]
                    part.face([p(x,z,d) for x,z in tri],[t(x,z) for x,z in tri])
                tri=[corners[j],corners[j+1],edge[mid]]
                part.face([p(x,z,d) for x,z in tri],[t(x,z) for x,z in tri])
        part.grid(angles,range(len(rings)),
            lambda a,i:p(rings[i][1]*cos(a),rings[i][1]*sin(a),rings[i][0]),
            lambda a,i:edge_uv((a+pi*.75)/(2*pi)*.15,i/3))
    s=0.
    for a,b in zip(path,path[1:]):
        length=dist(a[:2],b[:2])
        punch_here=(punch and abs(a[0]-11.868)<.00001 and abs(b[0]-11.868)<.00001
                    and any(abs(.5*(a[1]+b[1])-h)<.001 for h in holes))
        if punch_here:
            eyelet((a[1]+b[1])/2,s+.5*length)
        for (x,d),(u,e) in zip(outline, outline[1:]+outline[:1]):
            if punch_here and abs(x+u)<.001 and abs(x)<.45:
                continue
            points=[at(a,x,d),at(b,x,d),at(b,u,e),at(a,u,e)]
            if abs(d-e)<.0001 or selvage:
                tex=[uv(s,x),uv(s+length,x),uv(s+length,u),uv(s,u)]
            else:
                tex=[(k/34.4*2048,1610+v/thick*46) for k,v in
                     ((s,d),(s+length,d),(s+length,e),(s,e))]
            part.face(points,tex)
        s+=length
    part.finish()

def rounded_frame(cx,cz,width,height,r,steps):
    points=[]
    for i,(sx,sy) in enumerate(((1,1),(-1,1),(-1,-1),(1,-1))):
        for a in lin(i*pi/2,(i+1)*pi/2,steps):
            points.append((cx+sx*(width*.5-r)+r*cos(a),cz+sy*(height*.5-r)+r*sin(a),
                           cos(a),sin(a)))
    points.append(points[0])
    return points

def hardware():
    def iron_uv(s,t):
        return (100+s*109,1720+t*274)
    steps=(7,4,2,1)[level+1]
    slices=(16,10,7,5)[level+1]
    # Frame: slightly flattened oval forged section swept round a rectangular rail.
    frame=Part('Forged iron buckle')
    outline=rounded_frame(0,.34,5.18,3.06,.48,steps)
    frame.grid(range(len(outline)),lin(0,2*pi,slices),
        lambda i,a:(outline[i][0]+outline[i][2]*.275*cos(a),-12.38-.305*sin(a),
                    outline[i][1]+outline[i][3]*.275*cos(a)),lambda i,a:iron_uv(i*.82,a/(2*pi)))
    frame.finish()

    def spindle(name, rows, angles, coord):
        part=Part(name)
        for k in range(len(rows)-1):
            part.grid([k,k+1],angles,lambda i,a:coord(*rows[i],a),
                      lambda i,a:iron_uv(.52*i,a/(2*pi)))
        for i in (0,len(rows)-1):
            part.face([coord(*rows[i],a) for a in angles[:-1]],
                      [(735+51*cos(a),1810+51*sin(a)) for a in angles[:-1]])
        part.finish()

    angles=lin(0,2*pi,slices)
    # Sliding barrel, hinge knuckles and thumb tab.
    for name,lo,hi,rad in [('Roller L',-2.05,-.19,.355),('Roller R',.19,2.05,.355),
                           ('Pin eye',-.181,.181,.385)]:
        spindle(name,[(lo,rad-.05),(lo+.067,rad),(hi-.067,rad),(hi,rad-.05)],angles,
                lambda x,r,a:(x,-12.38-r*cos(a),1.87+r*sin(a)))
    spindle('Buckle tongue',[(1.97,12.60,.13),(1.68,12.67,.16),(.51,12.61,.162),
                             (.23,12.5,.158),(.022,12.25,.133),(-.08,11.951,.104)],
            angles,lambda z,q,r,a:(r*cos(a),-q-r*sin(a),z+.076*sin(a)))
    # Small loop enclosing the lower front belt. Long edges have burnished roundovers.
    keeper=Part('Leather keeper')
    outline=rounded_frame(0,12.015,4.6,.744,.32,steps)
    shape=rounded_frame(0,0,.228,.825,.094,max(1,steps//2))
    keeper.grid(range(len(outline)),range(len(shape)),
        lambda i,j:(outline[i][0]+outline[i][2]*shape[j][0],
                    -outline[i][1]-outline[i][3]*shape[j][0],-1.91+shape[j][1]),
        lambda i,j:(68+1840*i/(len(outline)-1),1420+155*j/(len(shape)-1)))
    keeper.finish()

def create_part_set():
    bundle()
    for side in (-1,1):
        for fold in (-1,1):
            flaps(side,fold)
    belt(0)
    belt(0,True)
    belt(1)
    hardware()

def activate(objects):
    bpy.ops.object.select_all(action='DESELECT')
    for ob in objects:
        ob.select_set(True)
    bpy.context.view_layer.objects.active=objects[0]

def make_lod():
    activate(list(collection.objects))
    bpy.ops.object.join()
    ob=bpy.context.object
    ob.name=f'SM_{KEY}_LOD{level}'
    ob.data.name=ob.name
    bm=bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.triangulate(bm, faces=list(bm.faces),quad_method='BEAUTY')
    bm.to_mesh(ob.data)
    bm.free()
    ob.data.update()
    return ob

def export_fbx(ob):
    # Copy only the final triangles into centimetres. Leave the authored objects in metres.
    export=ob.copy()
    export.data=ob.data.copy()
    collection.objects.link(export)
    export.data.materials.clear()
    export.data.materials.append(slot)
    for v in export.data.vertices:
        v.co *= 100.0
    export.data.update()
    activate([export])
    scene.unit_settings.scale_length=.01
    try:
        dest=FBX/(ob.name+'.fbx')
        bpy.ops.export_scene.fbx(filepath=str(dest),use_selection=True,object_types={'MESH'},
            global_scale=1,apply_unit_scale=True,apply_scale_options='FBX_SCALE_NONE',
            axis_forward='-Y',axis_up='Z',mesh_smooth_type='FACE',use_tspace=True,
            use_mesh_modifiers=True,bake_anim=False,path_mode='STRIP')
    finally:
        scene.unit_settings.scale_length=1
        tmp=export.data
        bpy.data.objects.remove(export,do_unlink=True)
        bpy.data.meshes.remove(tmp)

slot=bpy.data.materials.new('EngineeringMaterials')
parts={}
record=dict(feature=KEY,source_design='20261212-V2',body_cm=[24,24,12],
            grid_w=2,grid_h=2,normal='OpenGL',orm='AO, Roughness, Metallic',lods=[])
for level in (-1,0,1,2):
    collection=bpy.data.collections.new('MASTER | folded linen and tack' if level==-1 else f'LOD{level}')
    scene.collection.children.link(collection)
    parts[level]=collection
    create_part_set()
    if level==-1:
        base=min(v.co.z for obj in collection.objects for v in obj.data.vertices)
    for obj in collection.objects:
        for v in obj.data.vertices:
            v.co.z-=base
        obj.data.update()
    if level==-1:
        record['master_triangles']=sum(len(p.vertices)-2 for obj in collection.objects for p in obj.data.polygons)
    else:
        obj=make_lod()
        export_fbx(obj)
        if level==0:
            activate([obj])
            bpy.ops.export_scene.gltf(filepath=str(ROOT/f'SM_{KEY}.glb'),export_format='GLB',
                use_selection=True,export_yup=True,export_materials='EXPORT',export_animations=False,
                export_tangents=True,export_image_format='AUTO')
        record['lods'].append(dict(fbx='FBX/'+obj.name+'.fbx',triangles=len(obj.data.polygons)))
    collection.hide_viewport=True
    collection.hide_render=True

parts[-1].hide_viewport=False
parts[-1].hide_render=False
bpy.context.view_layer.update()
bpy.ops.object.select_all(action='DESELECT')
bpy.context.view_layer.objects.active=parts[-1].objects[0]
for img in bpy.data.images:
    if img.source=='FILE' and img.filepath:
        img.filepath='//Textures/'+Path(img.filepath).name
for screen in bpy.data.screens:
    for area in screen.areas:
        if area.type=='VIEW_3D':
            space=area.spaces.active
            space.region_3d.view_location=(0,0,.065)
            space.region_3d.view_distance=.56
            space.region_3d.view_rotation=Vector((-.48,1,-.44)).to_track_quat('-Z','Y')
            space.clip_start=.001
            space.shading.color_type='TEXTURE'
            space.overlay.show_floor=False
            space.overlay.show_axis_x=False
            space.overlay.show_axis_y=False
bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/f'{KEY}.blend'),relative_remap=False,compress=True)
(ROOT/'authoring.json').write_text(json.dumps(record,indent=2), encoding='utf-8')
print('ENGINEERING_MATERIALS_AUTHORED',record,flush=True)
