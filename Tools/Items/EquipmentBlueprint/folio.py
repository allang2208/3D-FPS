"""Bound equipment/armament sketchbook. Model in cm, X right, -Y front, Z head."""
import bpy,bmesh,sys,json
from math import sqrt,radians,cos,sin,pi,exp
from pathlib import Path
from mathutils import Matrix,Vector
root=Path(sys.argv[sys.argv.index('--')+1])
afternoon='--afternoon' in sys.argv
book='AfternoonNotebook' if afternoon else 'EquipmentBlueprint'
fbx=root/'FBX'
fbx.mkdir(exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.preferences.filepaths.save_version=0
scene=bpy.context.scene
scene.unit_settings.system='METRIC'
scene.unit_settings.scale_length=1
tau=2*pi
def steps(x,y,n):
    return [x+(y-x)*i/n for i in range(n+1)]
def bell(x):
    return exp(-x*x)

def material(name,art):
    mat=bpy.data.materials.new(name)
    mat.use_nodes=True
    nt=mat.node_tree
    bs=nt.nodes.get('Principled BSDF')
    bs.inputs['Specular IOR Level'].default_value=.205 if art else .33
    def node(kind,x,y):
        n=nt.nodes.new('ShaderNode'+kind)
        n.location=(x,y)
        return n
    def link(a,at,b,to):
        nt.links.new(a.outputs[at],b.inputs[to])
    def texture(fp,channel,y):
        tex=node('TexImage',-700,y)
        tex.image=bpy.data.images.load(str(fp),check_existing=True)
        tex.image.colorspace_settings.name='sRGB' if channel=='BC' else 'Non-Color'
        return tex
    def stock(k,y):
        return texture(root/'Textures'/f'T_EquipmentDraft_{k}.png',k,y)
    color=texture(root/'Artwork/Cover.png','BC',290) if art else stock('BC',290)
    normal=stock('N',-295)
    link(color,'Color',bs,'Base Color')
    if art:
        mapuv=node('Mapping',-991,-295)
        mapuv.inputs['Scale'].default_value=(.33,.46,1.)
        link(node('TexCoord',-1230,-290),'UV',mapuv,'Vector')
        link(mapuv,'Vector',normal,'Vector')
        bs.inputs['Roughness'].default_value=.60
    else:
        sep=node('SeparateColor',-339,0)
        link(stock('ORM',0),'Color',sep,'Color')
        link(sep,'Green',bs,'Roughness')
        link(sep,'Blue',bs,'Metallic')
    nm=node('NormalMap',-339,-298)
    link(normal,'Color',nm,'Color')
    link(nm,'Normal',bs,'Normal')
    return mat

body=material('M_EquipmentDraft_Binding',False)
picture=material('M_EquipmentDraft_Plate',True)
slots=[bpy.data.materials.new('Binding'),bpy.data.materials.new('Plate')]
class Shell:
    """UVs are attached to loops so the binding and turned corners remain welded."""
    def __init__(self,name):
        self.name=name
        self.verts=[]
        self.faces=[]
        self.coords=[]
        self.indices={}
    def poly(self,vertices,uv):
        f=[]
        for v in vertices:
            key=tuple(round(a,6) for a in v)
            if key not in self.indices:
                self.indices[key]=len(self.verts)
                self.verts.append(tuple(.01*a for a in v))
            f.append(self.indices[key])
        self.faces.append(f)
        self.coords.extend([(s/2048,t/2048) for s,t in uv])
    def grid(self,us,vs,point,uv):
        for a,b in zip(us,us[1:]):
            for i,j in zip(vs,vs[1:]):
                corners=[(a,i),(b,i),(b,j),(a,j)]
                self.poly([point(*p) for p in corners],[uv(*p) for p in corners])
    def finish(self,sharp=1.17):
        data=bpy.data.meshes.new(self.name)
        data.from_pydata(self.verts,[],self.faces)
        uv=data.uv_layers.new(name='Atlas')
        uv.data.foreach_set('uv',[f for p in self.coords for f in p])
        bm=bmesh.new()
        bm.from_mesh(data)
        bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
        for f in bm.faces:
            f.smooth=True
        for edge in bm.edges:
            if edge.calc_face_angle(0)>sharp:
                edge.smooth=False
        bm.to_mesh(data)
        bm.free()
        data.update()
        ob=bpy.data.objects.new(self.name,data)
        group.objects.link(ob)
        data.materials.append(body)
        return ob


def leather(a,b):
    return (39+514*a,1044+985*b)
def brass(a,b):
    return (743+254*a,16+357*b)
def edge(a,b):
    return (751+233*a,869+126*b)
def pages(a,b):
    return (605+178*a,1050+961*b)
def red(a,b):
    return (754+234*a,424+405*b)
def gold(a,b):
    return (825+173*a,1044+968*b)
def board(a,b):
    return (1040+988*a,298+1428*b)

def solid(name,outline,front,back,uv,bevel=.025,face_uv=None):
    # Rounded board and furniture edges with planar UVs on each bevel strip.
    mesh=bpy.data.meshes.new(name)
    bm=bmesh.new()
    l=len(outline)
    a=[bm.verts.new((x,front,z)) for x,z in outline]
    b=[bm.verts.new((x,back,z)) for x,z in outline]
    bm.faces.new(a)
    bm.faces.new(b[::-1])
    for i in range(l):
        j=(i+1)%l
        bm.faces.new([a[i],b[i],b[j],a[j]])
    bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
    if bevel and grade<3:
        bmesh.ops.bevel(bm,geom=list(bm.verts)+list(bm.edges),offset=bevel,segments=[4,2,1,0][grade],
                        affect='EDGES',profile=.5,clamp_overlap=True)
        bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
    bm.normal_update()
    tex=bm.loops.layers.uv.new('Atlas')
    lo=[min(v.co[i] for v in bm.verts) for i in range(3)]
    span=[max(v.co[i] for v in bm.verts)-lo[i] for i in range(3)]
    for f in bm.faces:
        idx=max(range(3),key=lambda k:abs(f.normal[k]))
        axes=[(1,2),(0,2),(0,1)][idx]
        fn=face_uv if face_uv and f.normal.y<-.90 else uv
        f.smooth=abs(f.normal[idx])<.992
        for loop in f.loops:
            p=loop.vert.co
            coords=fn(*[(p[k]-lo[k])/span[k] for k in axes])
            loop[tex].uv=tuple(t/2048 for t in coords)
    for v in bm.verts:
        v.co*=.01
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    ob=bpy.data.objects.new(name,mesh)
    group.objects.link(ob)
    mesh.materials.append(body)
    return ob

def rectangle(name,x0,x1,z0,z1,front,back,uv,b=.025,face=None):
    return solid(name,[(x0,z0),(x1,z0),(x1,z1),(x0,z1)],front,back,uv,b,face)

def stud(name,x,z,front,r):
    ob=Shell(name)
    profile=[(.21,-.37),(.76,-.27),(1,-.1),(1,.05)]
    n=(16,10,7,5)[grade]
    def p(i,j):
        size,d=profile[i]
        return (x+size*r*cos(tau*j/n),front+r*d,z+size*r*sin(tau*j/n))
    ob.grid(range(len(profile)),range(n+1),p,lambda i,j:brass(.4*j/n,i*.14))
    for i in (0,len(profile)-1):
        ob.poly([p(i,j) for j in range(n)],
            [brass(.5+.17*cos(j*tau/n),.5+.17*sin(j*tau/n)) for j in range(n)])
    ob.finish()

def spine():
    ob=Shell('Rounded spine and raised cords')
    ns=[36,18,10,7][grade]
    zs=[-13.09,13.09]
    for z in [-10.14,-5.13,0,5.13,10.14]:
        offsets=([-.62,-.46,-.36,-.25,0,.25,.36,.46,.62] if grade<=1 else
                 [-.56,-.25,.25,.56] if grade==2 else [-.57,0,.57])
        zs.extend(z+k for k in offsets)
    zs.sort()
    def surface(j,z):
        a=pi*(j/ns)
        r=2.235+.179*sum(bell((z-center)/.34) for center in [-10.14,-5.13,0,5.13,10.14])
        return (-8.01-r*sin(a),-r*cos(a),z)
    for i,z in enumerate(zs[:-1]):
        z1=zs[i+1]
        ridge=abs((z+z1)*.5)
        region=brass if any(.32<abs(ridge-abs(v))<.47 for v in (0,5.13,10.14)) else leather
        ob.grid(range(ns+1),[z,z1],surface,lambda j,k:region(j/ns,.06+.88*(k+13.1)/26.2))
    ob.grid([0,ns],zs,surface,lambda j,k:leather(.65*j/ns,.06+.88*(k+13.1)/26.2))
    for z in (zs[0],zs[-1]):
        ob.poly([surface(j,z) for j in range(ns+1)],
                [leather(.51-.44*sin(pi*j/ns),.5-.4*cos(pi*j/ns)) for j in range(ns+1)])
    ob.finish()

def binding():
    rectangle('Indigo leather case',-8.82,9.27,-13.1,13.1,-2.215,-1.82,leather,.107,board)
    rectangle('Leather lower board',-8.82,9.27,-13.1,13.1,1.82,2.215,leather,.106)
    spine()
    for sign in [-1,1]:
        rectangle('Turned hinge '+str(sign),-8.35,-8.04,-12.93,12.93,
                  min(2.18*sign,2.28*sign),max(2.18*sign,2.28*sign),leather,.042)
    # A flat printed panel is recessed between raised gold fillets.
    rect=(.39,-1.77,15.04,18.80)
    x,z,w,h=rect
    rectangle('Inset surround',x-w/2-.085,x+w/2+.085,z-h/2-.085,z+h/2+.085,
              -2.263,-2.202,brass,.022)
    plate=Shell('White dragon and paper boat' if afternoon else 'Cuirass and gilt star | cover illustration')
    plate.poly([(x-w/2,-2.268,z-h/2),(x+w/2,-2.268,z-h/2),
                (x+w/2,-2.268,z+h/2),(x-w/2,-2.268,z+h/2)],
                [(0,0),(2048,0),(2048,2048),(0,2048)])
    cover=plate.finish()
    cover.data.materials[0]=picture
    # Cast L-shaped brass guards. The lower leg of each wraps around the edge.
    for xdir in (-1,1):
        for zdir in (-1,1):
            xc=9.31 if xdir>0 else -8.82
            zc=zdir*13.135
            points=[(0,.12),(.12,0),(2.56,0),(2.56,.56),(2.24,.72),
                    (.94,.72),(.73,.97),(.73,2.46),(.52,2.72),(0,2.72)]
            outline=[(xc-xdir*a,zc-zdir*b) for a,b in points]
            label=f'Guard {xdir} {zdir}'
            solid(label,outline,-2.344,-2.153,brass,.056)
            if grade<3:
                solid(label+' back',outline,2.153,2.293,brass,.03)
            if grade<3:
                for a,b in [(1.98,.33),(.365,.37),(.346,2.12)]:
                    stud('Rivet',xc-xdir*a,zc-zdir*b,-2.337,.142 if a<.5 and b<1 else .104)
    packets=[13,10,6,3][grade]
    for k in range(packets):
        f=-1.83+k*3.66/packets
        rectangle('Sewn gathering %02d'%k,-8.38,8.88+.088*sin(7.3*k),
            -12.67+.065*sin(k*2.38),12.67+.055*cos(k*4.6),f,f+3.66/packets, pages,.042)

def slips():
    # The free ends tilt away from one another, with separate creases and turned edges.
    def leaf(index,z0,width,ht,depth,angle):
        paper=Shell('Fore edge memorandum %02d'%index)
        u=steps(0,1,[14,8,5,3][grade])
        v=steps(-1,1,[8,5,3,1][grade])
        def point(s,t,back):
            dx=width*s
            dh=t*ht*.5
            trim=(.18*bell((t+.78)/.23)+.045*sin(18*t))*(s**8)
            x=8.0+dx*cos(angle)-dh*sin(angle)-trim
            z=z0+dx*sin(angle)+dh*cos(angle)+.067*s*s*sin(13*s+index)
            y=depth-.31*sin(s*pi*.74)+.15*s*t+.3*s**4*cos(3*t+index)
            return (x,y+back*.08,z)
        for side in (0,1):
            paper.grid(u,v,lambda s,t:point(s,t,side),
                       lambda s,t:(351+343*s,818-index*283+106*t))
        for t in (-1,1):
            paper.grid(u,[0,1],lambda s,b:point(s,t,b),lambda s,b:edge(s,b))
        for s in (0,1):
            paper.grid(v,[0,1],lambda t,b:point(s,t,b),lambda t,b:edge(.5*t+.5,b))
        paper.finish()
    leaf(0,8.31,5.07,3.37,-1.05,.128)
    leaf(1,2.23,4.81,3.53,.25,-.086)
    leaf(2,-6.32,5.18,3.21,-.43,-.165)
    # Extra tracing leaves under the protruding notes at the fore edge.
    for count,(cx,z,dy,tilt) in enumerate([(11.52,7.91,.67,-.085),(11.88,1.25,1.22,.16),
                                            (11.8,-6.9,1.15,.08)]):
        pts=[(8.08,z+1.9),(cx,z+1.47+tilt*3),(cx-.29,z-1.45+tilt*3),(8.1,z-1.7)]
        solid('Underlying drawing %02d'%count,pts,dy,dy+.089,edge,.018,
              lambda s,t:(49+s*179,53+t*201))
    rectangle('Index card at head',-1.8,3.1,12.32,14.59,.68,.755,edge,.018,
              lambda s,t:(32+289*s,792+204*t))

def streamers():
    for name,cx,depth,width,drop,drift,fn in [
            ('Vermilion marker',-3.42,-1.28,1.53,4.28,-.58,red),
            ('Saffron marker',2.48,-.75,1.39,3.41,.37,gold)]:
        strip=Shell(name)
        u=steps(-1,1,(10,6,4,2)[grade])
        v=steps(0,1,(15,9,6,3)[grade])
        def p(s,t,b):
            x=cx+drift*t+.23*sin(3.2*t+cx)+width*s*.5
            y=depth-.62*t+.33*sin(4.78*t+.3)+.14*t*s
            z=-12.24-drop*t+.56*(1-abs(s))*t**3+.095*s
            return (x,y+.084*b,z)
        for side in (0,1):
            strip.grid(u,v,lambda s,t:p(s,t,side),lambda s,t:fn(s*.5+.5,t))
            strip.grid(u,[0,1],lambda s,b:p(s,side,b),lambda s,b:fn(.5*s+.5,b*.1))
        for s in (-1,1):
            strip.grid(v,[0,1],lambda t,b:p(s,t,b),lambda t,b:fn(.18*b,t))
        strip.finish()
    # A third short silk tab on the opening edge.
    solid('Red fore-edge bookmark',[(8.1,-2.11),(11.74,-2.7),(11.21,-3.32),(11.63,-4.14),(8.12,-3.64)],
          -1.09,-1.,red,.016,lambda a,b:red(b,a))

def activate(obs):
    bpy.ops.object.select_all(action='DESELECT')
    for ob in obs: ob.select_set(True)
    bpy.context.view_layer.objects.active=obs[0]

def combine(lod):
    activate(list(group.objects))
    bpy.ops.object.join()
    ob=bpy.context.object
    ob.name=f'SM_{book}_LOD{lod}'
    ob.data.name=ob.name
    bm=bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.triangulate(bm,faces=list(bm.faces),quad_method='BEAUTY')
    bm.to_mesh(ob.data)
    bm.free()
    ob.data.update()
    return ob

def export(ob,lod):
    obj=ob.copy()
    obj.data=ob.data.copy()
    group.objects.link(obj)
    # Put the closed book on its back for world placement, using the same axes as the manual.
    for i,mat in enumerate(obj.data.materials):
        obj.data.materials[i]=slots[int(mat==picture)]
    obj.data.transform(Matrix.Rotation(-pi/2,4,'X'))
    floor=min(v.co.z for v in obj.data.vertices)
    for v in obj.data.vertices:
        v.co.z-=floor
        v.co*=100.0
    obj.data.update()
    scene.unit_settings.scale_length=.01
    activate([obj])
    name='SM_'+book+(f'_LOD{lod}' if lod else '')+'.fbx'
    try:
        bpy.ops.export_scene.fbx(filepath=str(fbx/name),use_selection=True,object_types={'MESH'},
          apply_unit_scale=True,apply_scale_options='FBX_SCALE_NONE',axis_forward='-Y',axis_up='Z',
          mesh_smooth_type='FACE',use_tspace=True,bake_anim=False,path_mode='STRIP')
    finally:
        scene.unit_settings.scale_length=1
        m=obj.data
        bpy.data.objects.remove(obj,do_unlink=True)
        bpy.data.meshes.remove(m)
    return dict(file='FBX/'+name,triangles=len(ob.data.polygons))

groups=[]
info=dict(item='afternoon_notebook' if afternoon else 'equipment_blueprint_book',grid_w=2,grid_h=2,lods=[])
for grade in range(4):
    group=bpy.data.collections.new('MASTER | indigo design folio' if not grade else f'LOD{grade-1}')
    scene.collection.children.link(group)
    groups.append(group)
    binding()
    slips()
    streamers()
    if grade:
        obj=combine(grade-1)
        info['lods'].append(export(obj,grade-1))
    else:
        info['master_triangles']=sum(len(p.vertices)-2 for ob in group.objects for p in ob.data.polygons)
    group.hide_viewport=group.hide_render=True

groups[0].hide_viewport=groups[0].hide_render=False
bpy.context.view_layer.update()
bpy.ops.object.select_all(action='DESELECT')
bpy.context.view_layer.objects.active=groups[0].objects[0]
for screen in bpy.data.screens:
    for area in screen.areas:
        if area.type=='VIEW_3D':
            sp=area.spaces.active
            sp.region_3d.view_location=(.013,0,-.009)
            sp.region_3d.view_distance=.536
            sp.region_3d.view_rotation=Vector((.3,1,-.08)).to_track_quat('-Z','Y')
            sp.clip_start=.001
            sp.overlay.show_floor=False
            sp.overlay.show_axis_x=False
            sp.overlay.show_axis_y=False
            sp.shading.type='MATERIAL'
bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=str(root/(book+'.blend')),compress=True)
(root/'geometry.json').write_text(json.dumps(info,indent=2),encoding='utf8')
print('FOLIO_GEOMETRY',info,flush=True)
