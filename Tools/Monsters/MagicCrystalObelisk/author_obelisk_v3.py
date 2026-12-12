"""White Cliffs / Magic Crystal Obelisk. Blender 5.1, background authoring.
Coordinates in cm while modeling. Final .blend and glTF use meters, front -Y.
"""
import ast, sys, json, math, random, time
from pathlib import Path
from math import sin, cos, pi, exp, sqrt, radians, atan2, tau
import bpy, bmesh
import numpy as np
from mathutils import Vector, Matrix, Euler, Quaternion
from mathutils.bvhtree import BVHTree
from mathutils import noise

HERE = Path(__file__).resolve().parent
PROJ = HERE.parents[2]
ART = (PROJ/'Content').resolve().parent/'ArtProduction'
MON = ART/'SourceAssets/Monsters'
HOME = MON/'MagicCrystalObelisk/GhostV3_20261212'
TEX, EXP, MASTER = (HOME/k for k in ('Textures','Exports','BlenderMaster'))
LOG = ART/'MagicCrystalObelisk/GhostV3_20261212'
for folder in (TEX,EXP,MASTER,LOG): folder.mkdir(exist_ok=True,parents=True)
random.seed(120612)
R=random.uniform
V=Vector
Z=V((0,0,1))
Y=V((0,1,0))
X=V((1,0,0))
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.preferences.edit.use_global_undo=False
bpy.context.preferences.filepaths.save_version=0
scene=bpy.context.scene
scene.name='White Cliffs | The Wailing Obelisk'
scene.unit_settings.system='METRIC'
scene.unit_settings.scale_length=1.
scene.render.engine='CYCLES'
scene.cycles.samples=96
scene.cycles.use_denoising=True
scene.cycles.transparent_max_bounces=20
scene.view_settings.view_transform='AgX'
def clamp(x,lo=0.,hi=1.): return min(hi,max(lo,x))
def smooth(a,b,x):
    t=clamp((x-a)/(b-a))
    return t*t*(3-2*t)
def new_collection(name):
    col=bpy.data.collections.new(name)
    scene.collection.children.link(col)
    return col
parts={}
centers={}
def part(name,origin=(0,0,0)):
    if name not in parts:
        parts[name]=new_collection(name)
        centers[name]=V(origin)
    return parts[name]
base=part('01 Basalt | ground')
talons=part('02 Basalt | hooked restraints')
tips=part('03 Sapphire | foot clusters')
lower=part('04 Monolith | lower', (0,0,120))
upper=part('05 Monolith | crown', (0,0,233))
socket=part('06 Rift | geode teeth', (0,-22,240))
iris=part('07 Iris | accretion', (0,-13,240))
hole=part('08 Pupil | eclipse',(0,-13,240))
drift=part('09 Fragments | gravity', (0,0,46))
souls=[part('10 Echo | foreman',(-21,-16,184)),part('11 Echo | miner',(21,-16,146))]
palm=part('12 Echo | palm',(-24,-21,125))
vapor=part('13 Echo | trailing vapor',(0,-15,144))
def put(o,col):
    col.objects.link(o)
    return o
def select(items):
    bpy.ops.object.select_all(action='DESELECT')
    for o in items: o.select_set(True)
    bpy.context.view_layer.objects.active=items[0]
def tex(name,cs='Non-Color'):
    im=bpy.data.images.load(str(name),check_existing=True)
    im.colorspace_settings.name=cs
    return im
def shader(name,color,rough,metal=.0,glow=None,amount=0,trans=False,vc=False,maps=None,coat=0):
    mat=bpy.data.materials.new(name)
    mat.use_nodes=True
    mat.diffuse_color=(*color, .57 if trans else 1)
    mat.roughness=rough; mat.metallic=metal
    if trans:
        mat.surface_render_method='DITHERED'
        mat.use_transparency_overlap=True
    nt=mat.node_tree
    def node(id,pos):
        x=nt.nodes.new(id); x.location=pos; return x
    def link(s,op,d,ip): nt.links.new(s.outputs[op],d.inputs[ip])
    bs=nt.nodes.get('Principled BSDF'); bs.location=(400,160)
    nt.nodes.get('Material Output').location=(770,145)
    b=bs.inputs
    b['Base Color'].default_value=(*color,1.)
    b['Roughness'].default_value=rough
    b['Metallic'].default_value=metal
    b['Coat Weight'].default_value=coat
    b['Coat Roughness'].default_value=.16
    b['IOR'].default_value=1.51
    if glow:
        b['Emission Color'].default_value=(*glow,1.)
        b['Emission Strength'].default_value=amount
    def texture(im,h):
        n=node('ShaderNodeTexImage',(-600,h)); n.image=im
        return n
    if maps:
        bc,nrm,orm=maps
        base_node=texture(bc,400)
        link(base_node,'Color',bs,'Base Color')
        if nrm:
            no=node('ShaderNodeNormalMap',(-190,-300))
            no.inputs['Strength'].default_value=.77
            link(texture(nrm,-300),'Color',no,'Color')
            link(no,'Normal',bs,'Normal')
        if orm:
            ch=node('ShaderNodeSeparateColor',(-195,35))
            link(texture(orm,45),'Color',ch,'Color')
            link(ch,'Green',bs,'Roughness'); link(ch,'Blue',bs,'Metallic')
    if vc:
        col=node('ShaderNodeVertexColor',(-194,670)); col.layer_name='Tint'
        if not maps: link(col,'Color',bs,'Base Color')
        if trans: link(col,'Alpha',bs,'Alpha')
    return mat

rockmaps=tuple(tex(TEX/f'T_Obelisk_Shale_{key}.png','sRGB' if key=='BC' else 'Non-Color') for key in ('BC','NormalGL','ORM'))
gemmaps=tuple(tex(TEX/f'T_Obelisk_Sapphire_{key}.png','sRGB' if key=='BC' else 'Non-Color') for key in ('BC','NormalGL','ORM'))
rock=shader('M_Obelisk_Basalt',(.049,.054,.062),.66,maps=rockmaps,coat=.033)
gem=shader('M_Deep_Sapphire',(.029,.061,.15),.33,maps=gemmaps,coat=.154)
pane=shader('M_Sapphire_SoulWindow',(.017,.064,.18),.32,maps=gemmaps,trans=True,vc=True,coat=.085)
cleft=shader('M_Cold_Fault',(.007,.012,.027),.68,.063)
frost=shader('M_Chipped_SilverEdge',(.098,.181,.317),.37,.19,coat=.23)
core=shader('M_Eclipse_Absolute',(.00042,.00089,.0024),.98)
core.node_tree.nodes.get('Principled BSDF').inputs['Specular IOR Level'].default_value=.004
def emission_map(name,path,tint,amount):
    mat=shader(name,tint,.97,glow=tint,amount=amount,trans=True)
    nt=mat.node_tree;bs=nt.nodes.get('Principled BSDF')
    bs.inputs['Specular IOR Level'].default_value=0.
    tx=nt.nodes.new('ShaderNodeTexImage');tx.location=(-180,52)
    tx.image=tex(path,'sRGB');tx.extension='CLIP'
    nt.links.new(tx.outputs['Color'],bs.inputs['Emission Color'])
    nt.links.new(tx.outputs['Alpha'],bs.inputs['Alpha'])
    return mat
vort=emission_map('M_Iris_PhaseDust',TEX/'T_Obelisk_Vortex_EM.png',(.001,.002,.006),1.61)
mists=[emission_map(f'M_Wraith_Mist_{i}',TEX/f'T_Obelisk_Veil_{i}_RGBA.png',(.014,.047,.105),1.03) for i in range(3)]
soul=shader('M_Miner_TidalGlass',(.12,.29,.52),.54,glow=(.016,.068,.14),amount=.4,trans=True,vc=True)
shadow=shader('M_Socket_Depth',(.004,.011,.026),.75)
lamp=shader('M_Miner_Optic',(.10,.32,.56),.33,.11,glow=(.08,.27,.48),amount=.84)
wisp=shader('M_Phantom_Rim',(.23,.43,.8),.47,glow=(.14,.42,.91),amount=.71,trans=True,vc=True)
hat=shader('M_Miner_HelmetPatina',(.046,.095,.164),.39,.41,glow=(.009,.058,.11),amount=.42,trans=True,vc=True)
brim=shader('M_Miner_CapTrim',(.22,.45,.6),.31,.61,glow=(.064,.19,.36),amount=.87)
spark=shader('M_Iris_Embers',(.25,.62,.95),.38,glow=(.32,.74,1.),amount=2.03)
glass=shader('M_CatEye',(.15,.65,1.),.24,glow=(.17,.58,.95),amount=1.24,vc=True)
def uv_project(me,tile=65):
    uv=me.uv_layers.get('UVMap') or me.uv_layers.new(name='UVMap')
    for f in me.polygons:
        axis=max(range(3),key=lambda j:abs(f.normal[j]))
        a,b=((1,2),(0,2),(0,1))[axis]
        for lp in f.loop_indices:
            co=me.vertices[me.loops[lp].vertex_index].co
            uv.data[lp].uv=(co[a]/tile+.4,co[b]/tile+.04)
def tint(me,fn):
    layer=me.color_attributes.new(name='Tint',type='FLOAT_COLOR',domain='POINT')
    for v in me.vertices: layer.data[v.index].color=fn(v.co,v.normal)
    me.color_attributes.active_color=layer
def geom(col,name,vs,fs,mats,ids=None,smooth_faces=False,uv=None):
    me=bpy.data.meshes.new(name)
    me.from_pydata(vs,[],fs)
    for m in mats: me.materials.append(m)
    if ids is not None: me.polygons.foreach_set('material_index',np.array(ids,dtype='i'))
    if smooth_faces: me.polygons.foreach_set('use_smooth',np.ones(len(fs),dtype=bool))
    if uv is not None:
        ll=me.uv_layers.new(name='UVMap')
        for l in me.loops: ll.data[l.index].uv=uv[l.vertex_index]
    me.update()
    return put(bpy.data.objects.new(name,me),col)
def finish(o,width=0,segs=1,angle=18,tile=85,edge=-1,do_uv=True):
    bm=bmesh.new();bm.from_mesh(o.data)
    bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
    bm.normal_update()
    if width>0:
        hard=[e for e in bm.edges if e.is_manifold and e.calc_face_angle(0)>radians(angle)]
        if hard:
            bmesh.ops.bevel(bm,geom=hard,offset=width,segments=segs,affect='EDGES',
                            clamp_overlap=True,profile=.52,material=edge)
    bmesh.ops.triangulate(bm,faces=[f for f in bm.faces if len(f.verts)>4])
    bm.to_mesh(o.data);bm.free();o.data.update()
    if do_uv: uv_project(o.data,tile)
    return o
def ring_faces(n,levels,caps=True):
    faces=[]
    for j in range(levels-1):
        for i in range(n):
            a=j*n+i; b=j*n+(i+1)%n
            faces.append((a,b,b+n,a+n))
    if caps: faces.extend([tuple(reversed(range(n))),tuple(range((levels-1)*n,levels*n))])
    return faces
def sphere(col,name,center,scale,mat,res=24):
    bm=bmesh.new()
    bmesh.ops.create_uvsphere(bm,u_segments=res,v_segments=max(8,res//2),radius=1.,calc_uvs=True)
    for v in bm.verts: v.co=V(center)+V(tuple(v.co[i]*scale[i] for i in range(3)))
    me=bpy.data.meshes.new(name);bm.to_mesh(me);bm.free()
    me.materials.append(mat)
    for f in me.polygons: f.use_smooth=True
    return put(bpy.data.objects.new(name,me),col)

def curve(points,t):
    # Catmull-Rom interpolation. Endpoints are clamped.
    s=t*(len(points)-1);i=min(len(points)-2,int(s));u=s-i
    a,b,c,d=[V(points[min(len(points)-1,max(0,i+j))]) for j in (-1,0,1,2)]
    return .5*(2*b+(c-a)*u+(2*a-5*b+4*c-d)*u*u+(-a+3*b-3*c+d)*u*u*u)
def limb(col,name,points,radii,mat,segs=22,sides=9,sculpt=0.,flat=1.,glimmer=0.):
    vs=[];uv=[];colors=[];u=None
    seed=R(0,30)
    for i in range(segs+1):
        t=i/segs;pos=curve(points,t)
        tangent=(curve(points,min(1,t+.0005))-curve(points,max(0,t-.0005))).normalized()
        if u is None: u=tangent.orthogonal()
        u=(u-u.dot(tangent)*tangent).normalized()
        v=tangent.cross(u)
        radius=max(.012,curve([(r,0,0) for r in radii],t).x)
        for j in range(sides):
            ang=tau*j/sides
            ph=ang+sculpt*(t*1.45+.33*sin(t*6+seed))
            rr=radius*(1+sculpt*(.13*cos(5*ang+seed)+.07*sin(9*ang+t*4)+.06*sin(t*33+ang*2)+.04*sin(62*t+ang*9)))
            pt=pos+rr*(cos(ph)*u+flat*sin(ph)*v)
            vs.append(pt)
            uv.append((j/sides,t))
            if glimmer: colors.append((.27,.54,.92,glimmer*max(.0,sin(t*pi))**.66))
    o=geom(col,name,vs,ring_faces(sides,segs+1),[mat],smooth_faces=True,uv=uv)
    if glimmer:
        la=o.data.color_attributes.new(name='Tint',type='FLOAT_COLOR',domain='POINT')
        for i,c in enumerate(colors):la.data[i].color=c
    if sculpt:
        # Project across the wrap seam instead of smearing the last segment.
        for face in o.data.polygons:
            if face.index%sides==sides-1:
                for l in face.loop_indices:
                    if o.data.loops[l].vertex_index%sides==0:o.data.uv_layers.active.data[l].uv.x=1.
    return o

def strata(col,foot,axis,u,v,height,radius,flat,detail):
    # Convex slate spalls with a gently inclined bedding plane and an
    # asymmetric chiseled heel. Fracture edges pick up a narrow worn lip.
    bm=bmesh.new()
    end=R(.58,.99);lean=R(-.29,.31)
    slope=R(-.2,.28)
    corners=[(-.81,-.70),(-.26,-1.),(.76,-.84),(1,.1),(.83,.89),(-.34,1.),(-.92,.52)]
    for h,scale in [(0.,.76),(.24,1.),(.78,.96),(1.,end)]:
        for a,b in corners:
            x=a*scale*R(.79,1.18);y=b*scale*R(.77,1.18)
            depth=h+R(-.06,.05)+(x*slope if h>.6 else 0.)
            p=V(foot)+axis*(height*depth)+radius*((x+h*lean)*u+flat*y*v)
            bm.verts.new(p)
    out=bmesh.ops.convex_hull(bm,input=list(bm.verts),use_existing_faces=False)
    free=[v for v in bm.verts if not v.link_faces]
    if free:bmesh.ops.delete(bm,geom=free,context='VERTS')
    bm.normal_update()
    if detail and radius>2.2:
        bmesh.ops.dissolve_limit(bm,angle_limit=radians(8.),verts=list(bm.verts),edges=list(bm.edges))
        bm.normal_update()
        hard=[e for e in bm.edges if e.calc_face_angle(0.)>radians(26.)]
        if hard:
            bmesh.ops.bevel(bm,geom=hard,offset=min(.33,radius*.033),segments=1,clamp_overlap=True,affect='EDGES')
        bmesh.ops.triangulate(bm,faces=list(bm.faces))
        if radius>7.1:
            bmesh.ops.subdivide_edges(bm,edges=list(bm.edges),cuts=1,use_grid_fill=True)
            bm.normal_update()
            for p in bm.verts:
                val=noise.noise(p.co*.24,noise_basis='PERLIN_NEW')*.64+noise.noise(p.co*.89)*.25
                p.co+=p.normal*val
    bm.normal_update()
    bmesh.ops.triangulate(bm,faces=[f for f in bm.faces if len(f.verts)>4])
    me=bpy.data.meshes.new('Laminated hornfels')
    bm.to_mesh(me);bm.free();me.update()
    me.materials.append(rock)
    ob=put(bpy.data.objects.new('Rift | shale',me),col)
    uv_project(me,R(28,44))
    return ob

def shard(col,foot,direction,length,radius,stone=False,flat=.86,wear=1.,lod=1):
    axis=V(direction).normalized()
    u=axis.orthogonal().normalized()
    u=Quaternion(axis,R(0,tau))@u
    v=axis.cross(u)
    if stone:return strata(col,foot,axis,u,v,length,radius,flat,lod)
    sides=random.randint(5,7)
    angles=[(j+R(-.17,.17))*tau/sides for j in range(sides)]
    multipliers=[R(.75,1.21) if stone else R(.92,1.08) for _ in angles]
    profile=[(0,.53),(.18,1.),(.69,.89),(.93,.57),(1.,.16)] if stone else [(0,.63),(.16,.98),(.73,1.),(.9,.58),(1,.033)]
    if col==socket and length>5:profile=[(0,.79),(.19,1.),(.68,.77),(.87,.36),(1,.025)]
    if lod==0: profile=[(0,.64),(.49,1.),(1,.14)]
    lean=R(-.12,.17)
    verts=[]
    for j,(t,sz) in enumerate(profile):
        for i,a in enumerate(angles):
            var=.21 if stone else .042
            r=radius*sz*multipliers[i]*R(1-var,1+var)
            ht=t + (.0 if j in (0,len(profile)-1) else (R(-.078,.078)+.06*sin(a+.5)))
            verts.append(V(foot)+u*(r*cos(a)+radius*t*lean)+v*(r*flat*sin(a))+axis*(ht*length))
    me=geom(col,'Basalt.spall' if stone else 'Blue.corundum',verts,ring_faces(sides,len(profile)),[rock if stone else gem,frost])
    return finish(me,min(radius*.021,.165)*wear if lod else 0,2 if radius>6 else 1,25,61,
                  1 if not stone and radius>1.5 else -1)
def width(z):
    if z<119: return max(.16,(z-45)*.738)
    if z<320: return 54.612-(z-119)*.153
    return max(.13,(360-z)*.5965)
def front(x,z):
    w=width(z)
    u=abs(x)/w
    return -.925*w+.355*abs(x)+max(0.,u-.73)*.94*w
def seam(x,y):
    return 170+.48*x+.057*y+1.8*sin(x*.21+y*.17)+.65*sin(.53*x-.25*y)
def skinline():
    # The shoulder planes on both sides are continuous from the tip to the eye.
    anchors=[(0,-.925),(.73,-.666),(.93,-.407),(1,-.109),(.83,.28),
             (.57,.57),(.075,.855),(-.195,.81),(-.79,.426),(-.973,-.08),(-.92,-.418),(-.73,-.666)]
    pts=[]
    for k,(x,y) in enumerate(anchors):
        b=anchors[(k+1)%len(anchors)]
        for i in range(6):
            t=i/6
            pts.append((x*(1-t)+b[0]*t,y*(1-t)+b[1]*t))
    return pts
prof=skinline()
def fissure(t):
    cs=cos(t);sn=sin(t)
    r=(abs(cs)**1.12+abs(sn)**1.12)**(-1/1.12)
    flake=1+.036*sin(t*11)+.049*sin(t*6+.8)+.036*sin(27*t+.3)+.025*sin(48*t-5.4)
    x=cs*r*26*flake+1.2*sn
    z=240+sn*r*(57 if sn>=0 else 49)*(1+.018*sin(t*9))
    return V((x,0,z))
def eye_cut(o):
    # Diamond bore with a real rear wall, flared throat, and jagged rim.
    steps=128; verts=[]
    for y,scale in [(-69,1.15),(-29,1.),(-18,.925),(-7,.848),(3.4,.7)]:
        for i in range(steps):
            v=fissure(i*tau/steps)
            verts.append((v.x*scale,y,240+(v.z-240)*scale))
    cutter=geom(socket,'Rift negative',verts,ring_faces(steps,5),[cleft])
    finish(cutter)
    select([o])
    mod=o.modifiers.new('Carve deep ocular vault','BOOLEAN')
    mod.solver='EXACT'; mod.operation='DIFFERENCE';mod.object=cutter
    mod.material_mode='TRANSFER'
    bpy.ops.object.modifier_apply(modifier=mod.name)
    bpy.data.objects.remove(cutter,do_unlink=True)

def monolith(top):
    verts=[];n=len(prof); faces=[];ids=[]
    def add(v): verts.append(tuple(v)); return len(verts)-1
    def poly(idx,m): faces.append(idx);ids.append(m)
    sections=['fault','rim',.14,.34,.54,.78,1.,1.7,1.99] if top else [-1.,-.65,-.29,0.,.39,.68,.86,'rim','fault']
    for i,s in enumerate(sections):
        for j,(fx,fy) in enumerate(prof):
            zp=170.
            for _ in range(4): zp=seam(fx*width(zp),fy*width(zp))
            gap=(1.74+.82*sin(7*tau*j/n)+.44*cos(17*tau*j/n))*(1 if top else -1)
            if s=='fault': z=zp+gap; size=.934+R(-.034,.025)
            elif s=='rim': z=zp+gap*2.18;size=.99+R(-.018,.013)
            elif top: z=zp+(320-zp)*s if s<=1 else 320+40*(s-1); size=1
            else: z=119+74*s if s<=0 else 119+(zp-119)*s;size=1
            big=(j%6==0)
            delta=R(-.59,.41) if not big else R(-.97,.75)
            radius=max(.11,(width(z)+delta*.64)*size)
            ox=(1.85*(z-240)/120 if z>240 else -.024*max(119-z,0))
            add((fx*radius+ox,fy*radius,z))
    for i in range(len(sections)-1):
        for j in range(n):
            a=i*n+j;b=i*n+(j+1)%n
            # The frontal ghost window fades to opaque sapphire at its upper
            # and lateral edges. The back and the stone fracture stay solid.
            mid=(verts[a][2]+verts[a+n][2])*.5
            side=(j<12 or j>=n-12)
            mt=1 if side and mid<231 and mid>70 else 0
            if (top and i==0) or (not top and i==len(sections)-2):mt=2
            poly((a,b,b+n,a+n),mt)
    for end in (0,1):
        j=0 if not end else len(sections)-1
        broken=(top and not end) or (not top and end)
        loop=[j*n+q for q in range(n)]
        if broken:
            for t in (.85,.64,.37):
                inner=[]
                for a in range(n):
                    v=verts[j*n+a];x=v[0]*t;y=v[1]*t
                    inner.append(add((x,y,seam(x,y)+(1 if top else -1)*R(1.9,3.35))))
                for q in range(n):
                    r=(q+1)%n
                    poly((loop[q],loop[r],inner[r],inner[q]),3 if t>.8 and random.random()<.3 else 2)
                loop=inner
        center=add((0,0,170+(2.74 if top else -2.74)) if broken else ((1.85,0,360) if top else (-1.78,0,44.7)))
        for q in range(n):poly((loop[q],loop[(q+1)%n],center),2 if broken else 0)
    mesh=geom(upper if top else lower,'Pyramidion' if top else 'Suspended keel',verts,faces,[gem,pane,cleft,rock,frost],ids)
    finish(mesh,tile=174)
    if top: eye_cut(mesh)
    finish(mesh,.184,2,29,149,4)
    def density(p,no):
        x,y,z=p; cut=smooth(.54,.86,abs(x)/width(z))
        opaque=max(cut,smooth(191,217,z),1-smooth(77,102,z))
        return (1.,1.,1.,.424+.57*opaque)
    tint(mesh.data,density)
    return mesh

print('Sculpting the sapphire and its ocular vault',flush=True)
hull_b=monolith(False)
hull_a=monolith(True)
# A recessed dark lining behind the window gives the ghosts an interior,
# with no direct line through the other side.
rows=[(57,5),(87,24),(118,49),(166,42),(193,37),(211,30)]
verts=[]
for z,w in rows:
    for j in range(15):
        f=j/7.-1
        verts.append((w*f,.10*w-.14*w*f*f,z))
inner=geom(lower,'Back of the vein',verts,[(15*i+j,15*i+j+1,15*i+j+16,15*i+j+15)
    for i in range(len(rows)-1) for j in range(14)],[gem])
uv_project(inner.data,115)

def stone_lip():
    # Split, layered lamellae follow the natural diamond fault. Large pieces
    # grow from behind the opening, with smaller transverse shear chips.
    random.seed(933)
    for side in (-1,1):
        for passnum in range(3):
            for j in range(14):
                phase=(j+.45+R(-.36,.36))/14
                a=pi*.5+side*pi*phase
                p=fissure(a)
                dist=min(phase,1.-phase)
                off=(p-V((0,0,240))).normalized()
                root=p+off*(.32+passnum*.68)
                root.y=front(root.x,root.z)+(.22,3.4,7.8)[passnum]
                direction=V((-p.x*.84, R(-9,5), (240-p.z)*.62)).normalized()
                size=R(4.8,10.6) if j%3==0 else R(3.0,6.3)
                if passnum==0:
                    # Dark blades aligned with the aperture.
                    v=(fissure(a+side*.12)-fissure(a-side*.12)).normalized()
                    v.y=.19
                    shard(socket,root,v,R(7,15),R(1.6,3.3),True,.53,1.2)
                else:
                    s=size*(1.2 if passnum==1 else .82)*(.64+.47*abs(sin(a)))
                    if dist<.07:s*=1.55
                    shard(socket,root,direction,s,s*R(.18,.34),stone=(passnum==2 and j%3==0),flat=.72)
                for _ in range(2):
                    q=root+V((R(-1.,1.),R(-1,1),R(-2.2,2.2)))
                    shard(socket,q,direction,R(1.,3.6),R(.3,1.05),random.random()<.7,.66,lod=0)
        # Converging spears to interrupt the long black recess above/below.
        for h in (1,-1):
            for j in range(8):
                a=h*pi*.5+side*(.065+j*.061)
                p=fissure(a)
                pos=V((p.x*.98,front(p.x,p.z)+R(6,19),p.z))
                shard(socket,pos,(-.05*p.x,-.18,-h),R(8,17),R(1.7,3.5),stone=j%4==1,flat=.61)
    # Broken laminae along three discrete pockets in the fault. Preserve open
    # recesses between them instead of lining the entire cut with little blocks.
    for side in (-1,1):
        for cx,sigma,count in ((-40,4.5,12),(-12,3.9,7),(14,6,9),(38,4,9)):
            for _ in range(count):
                x=random.gauss(cx,sigma)
                y=front(x,170+.48*x)+R(1.5,4.1)
                z=seam(x,y)+side*R(1.6,3.85)
                if abs(x)>width(z)*.925:continue
                size=R(.13,.76)*(1.34 if abs(cx)>30 else .7)
                shard(upper if side>0 else lower,(x,y,z),
                      (R(.4,1.2)*side,R(-.46,.56),-side),
                      size*R(2.3,5.2),size,random.random()<.16,.5,lod=0)
        # Short blue microscopic veins run diagonally across the recessed wall.
        for a,b in [(-39,-27),(-16,-5),(2,19),(27,41)]:
            ps=[]
            for i in range(18):
                x=a+(b-a)*i/17
                y=front(x,168+.48*x)+R(3.2,4.1)
                ps.append((x,y,seam(x,y)+side*(1.4+.23*sin(i*2.3))))
            limb(upper if side>0 else lower,'Cleave | vein',ps,[.02,.139,.062,.009],frost,19,5)
stone_lip()

def event_horizon():
    # A deep open funnel whose feathered perimeter runs behind the
    # outer geode. Outer UVs clamp to zero opacity, never a solid disk.
    vs=[];uv=[];faces=[]
    nr,nt=38,112
    for j in range(nr+1):
        t=j/nr
        for kx in range(nt):
            a=tau*kx/nt
            limit=31.2+9.55*(abs(sin(a))**2)
            r=1.+(limit-1.)*t
            y=-9.-6.2*sin(t*pi*.9)**.83+1.5*sin(a*3+t*8)*t
            vs.append((r*cos(a),y,240+r*sin(a)))
            uv.append((.5+.5*r/31.4*cos(a),.5+.5*r/39.5*sin(a)))
    for i in range(nr):
        for j in range(nt):
            a=i*nt+j;b=i*nt+(j+1)%nt
            faces.append((a,a+nt,b+nt,b))
    geom(iris,'Vortex | open funnel',vs,faces,[vort],smooth_faces=True,uv=uv)
    sphere(hole,'Eclipse | umbra',(0,-15.55,240),(5.05,4.49,5.05),core,64)
    # A handful of free spiral wisps and icy grit at distinct depths.
    for i in range(12):
        start=R(6.9,13.85);theta=tau*i/12
        path=[];span=R(6.2,11.4)
        for j in range(21):
            t=j/20;r=start+span*t
            a=theta-2.36*math.log(r/start)
            path.append((r*cos(a),-15.68-1.2*sin(t*pi),240+r*sin(a)))
        limb(iris,'Orbital dust',path,[.009,.036,.024,.007],wisp,28,5,glimmer=R(.19,.42))
    for i in range(72):
        a=R(0,tau);r=R(8.4,22.8);s=R(.018,.154)
        p=V((r*cos(a),R(-23,-16),240+1.21*r*sin(a)))
        if abs(p.x)+abs(p.z-240)*.43>21:continue
        ob=shard(iris,p,(sin(a),R(-.3,.3),-cos(a)),s*R(1.5,3.6),s,False,lod=0)
        ob.data.materials[0]=brim if i%4 else spark
event_horizon()

print('Carving split basalt roots and bedding stones',flush=True)
def raft():
    count=80;vs=[];fs=[]
    for j in range(11):
        frac=.998-j*.095
        for i in range(count):
            a=i*tau/count
            r=frac*(1+.055*sin(7*a)+.034*cos(15*a)+.027*sin(19*a))
            z=(1.0-frac)**.65*14 + R(-1.1,1.4)*min(1.,j*.85) + .94*cos(a*7)*j/10
            vs.append((78*r*cos(a),54*r*sin(a),max(.02,z)))
    fs=ring_faces(count,11)
    o=geom(base,'Broken shelf',vs,fs,[rock])
    finish(o,tile=64)
raft()
random.seed(120617)
# Interlocked major slabs with tilted bedding faces. Maintain a field of
# smaller fragments and a clear air gap below the lower sharp point.
for i in range(17):
    a=tau*i/17+R(-.086,.086);rr=R(31,58);sz=R(9.5,17.6)
    pos=V((rr*cos(a),rr*.68*sin(a),.8))
    for k in range(2):
        vec=V((cos(a+.32)*R(.21,.87),sin(a+.32)*.42,1))
        h=sz*R(.8,1.53)
        slab=shard(base,pos+V((R(-3,3),R(-2,2),.8*k)),vec,h,sz,True,R(.53,.96))
        sz*=.64
        pos+=V((R(-4,4),R(-3,4),h*.58))
for count,rr0,rr1,d0,d1 in [(54,18,68,3.0,8.2),(128,21,76,.68,3.45),(106,50,81,.31,1.46)]:
    for j in range(count):
        a=tau*(j+R(-.34,.34))/count
        dist=R(rr0,rr1)
        x=dist*cos(a);y=.704*dist*sin(a); sz=R(d0,d1)
        h=sz*R(.61,1.63)
        direction=(cos(a)*R(.26,.82),sin(a)*R(.18,.74),1.)
        floor=clamp((1-dist/78),0,1)**.65*10.
        shard(base,(x,y,max(.06,floor-.35*h)),direction,h,sz,True,R(.43,.94),lod=1 if sz>4.2 else 0)
for ob in base.objects:
    for vert in ob.data.vertices:
        if vert.co.z<.06:vert.co.z=.055
for side in (-1,1):
    for facing in (-1,1):
        pts=[(side*54,facing*23,3),(side*46,facing*22,21),
             (side*36,facing*16,40),(side*40,facing*14,55),
             (side*45,facing*15,68),(side*40,facing*12,80),
             (side*44,facing*12,95),(side*41,facing*11,107)]
        if facing>0:pts=[(x*.9,y+11,z*.84) for x,y,z in pts]
        if side>0:pts=[(x+3.5*sin(i*1.4),y-4,z*(.92 if facing>0 else .96)) for i,(x,y,z) in enumerate(pts)]
        fat=[16,12.4,7.2,5.86,5.3,3.41,2.37,.12]
        limb(talons,'Basalt talon',pts,fat,rock,53,19,1.12,.86)
        for tip in range(4):
            strands=[]
            a=tip*tau*.25
            for j,p in enumerate(pts):
                ph=a+j*.61+sin(a+j*.47)*.22
                strands.append(V(p)+V((cos(ph),sin(ph),.03))*(fat[j]*.93))
            limb(talons,'Ridged claw',strands,[4.9,3.34,1.73,1.5,1.1,.76,.45,.04],rock,36,8,.76)
        for i in range(21):
            t=R(.12,.91)
            cen=curve(pts,t);dir=(curve(pts,t+.04)-cen).normalized()
            rad=curve([(r,0,0) for r in fat],t).x
            a=t*5.2+i*2.39
            normal=V((cos(a),sin(a),0))
            s=R(.16,.53)*rad
            shard(talons,cen+normal*rad*.85,dir+normal*.32,s*R(1.63,3.8),s,True,R(.28,.58),lod=0)
        for j in range(3):
            p=V(pts[2+j])
            branch=[p,p+V((-side*7,facing*3,9)),p+V((-side*9,facing*5,16)),p+V((-side*5,facing*3,23))]
            if j==2:
                branch=[p,p+V((side*6,facing*3,7)),p+V((side*7,facing*4,15)),p+V((side*4,facing*3,19))]
            limb(talons,'Sheared spur',branch,[3.9,2.54,1.45,.105],rock,18,8,.91)
        for j in range(3):
            limb(talons,'Rootlet',[(side*(63+5*j),facing*(15+6*j),1.8),
                 (side*(55+3*j),facing*24,9),(side*41,facing*19,24),V(pts[2])],
                 [1.1,5.82,3.6,.18],rock,15,8,.91)
for x,y,h in [(-53,-11,42),(50,-1,47),(-18,34,34),(22,-35,27),(-53,18,25),(40,19,36),(-37,-28,22)]:
    for j in range(7):
        offset=V((R(-7,7),R(-6,6),R(4,8)))
        l=h*(1 if not j else R(.35,.81))
        shard(tips,V((x,y,0))+offset,(x*.007+R(-.31,.24),y*.008+R(-.28,.26),1),l,l*R(.168,.222))
# Concretions break only the outside ridges and continue onto the back.
for sx,sign,zc,length in [(-1,-1,108,37),(1,1,293,31),(-1,-1,218,27),(1,-1,185,23),(-1,1,275,22),(1,1,131,34)]:
    for j in range(21):
        z=zc+R(-.56,.41)*length
        sz=R(.88,4.1) if j>1 else R(4.6,6.1)
        x=width(z)*sx*R(.91,.962)
        shard(upper if z>seam(x,0) else lower,(x,sign*width(z)*.17,z),
              (sx*R(-.13,.27),sign*.19,1),sz*R(1.8,3.77),sz,True,.52,lod=(1 if j<5 else 0))
for i in range(36):
    a=R(0,tau); z=R(15,63)
    r=R(4,24) if z<45 else R(width(z)+3,width(z)+14)
    sz=R(.24,2.4)*(1.25 if i%6==0 else .74)
    shard(drift,(cos(a)*r,sin(a)*r*.85,z),(R(-1,1),R(-1,1),1),sz*R(1.6,2.7),sz,i%5!=0,lod=0)
for s in (-1,1):
    for j in range(15):
        z=R(157,276);r=R(.2,1.37)
        shard(drift,(s*(width(z)+R(2,7)),R(-12,8),z),(.23,s*.47,1),r*1.95,r,j%3!=0,lod=0)

# Crumbly weathering masks the cut at the ends of the restraining talons.
old_seed=random.getstate()
random.seed(77151)
for obj in talons.objects:
    for vert in obj.data.vertices:
        p=vert.co
        if p.z<14:
            amount=1.-smooth(.12,14.,p.z)
            p.z=max(.035,p.z-4.8*amount)
            p.x*=1.+.085*amount
            p.y*=1.+.09*amount
        if 'Basalt talon' in obj.name or 'Rootlet' in obj.name or 'Ridged claw' in obj.name:
            scar=noise.noise(p*.429)*.21+noise.noise(p*.139)*.49+noise.noise(p*.83)*.066
            p+=vert.normal*scar*(1.-smooth(45.,100.,p.z))
        if p.z<.024:p.z=.024
    obj.data.update()
for side in (-1,1):
    for facing in (-1,1):
        for j in range(39):
            d=R(-15,15)
            x=(55+d)*side; y=facing*(R(28,39)-.32*d)
            sz=R(1.19,6.65) if j<14 else R(.45,2.3)
            z=R(.08,.55)+max(0,9-abs(d))*.16
            t=shard(base,(x,y,z),(R(-.4,.4),R(-.4,.4),1),sz*R(.76,1.8),sz,True,.57,lod=0)
            for vert in t.data.vertices:vert.co.z=max(.034,vert.co.z)
        for j in range(13):
            alpha=R(.0,1.); z=R(8.4,32.4)
            x=side*(58.-z*.52+R(-6.,5.))
            y=facing*(30.-z*.22+R(-3.,3.))
            sz=R(1.4,3.4)
            shard(talons,(x,y,z),(-side*.67,facing*.14,1.),R(3.9,9.8),sz,True,.41,lod=1)
random.setstate(old_seed)

def from_source(blend,name):
    with bpy.data.libraries.load(str(blend),link=False) as (_,data):
        data.objects=[name]
    return data.objects[0]

print('Reworking the mine characters into two spectral figures',flush=True)
miner=from_source(MON/'MineZombies/BlenderMaster/MinerZombie_Master_V2.blend','SK_MinerZombie_Base')
helmet=from_source(MON/'MineZombies/Props/MineProps_Master.blend','SM_MinerHelmet')
def ghost_head():
    bm=bmesh.new();bm.from_mesh(miner.data);bm.verts.ensure_lookup_table()
    bone_ids={g.index for g in miner.vertex_groups if g.name in {'Head','head_end','headfront','neck'}}
    ids={v.index for v in miner.data.vertices if v.co.z>153.9 and sum(g.weight for g in v.groups if g.group in bone_ids)>.34}
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if sum(v.index in ids for v in f.verts)<2],context='FACES')
    loose=[v for v in bm.verts if not v.link_faces]
    if loose:bmesh.ops.delete(bm,geom=loose,context='VERTS')
    # Subdivide the face where the new eyelid, nasal cavity and throat
    # contours will be sculpted. Keep the actual miner cranium and ears.
    detail=[e for e in bm.edges if all(v.co.y<4.3 and 154<v.co.z<171 for v in e.verts)]
    bmesh.ops.subdivide_edges(bm,edges=detail,cuts=1,use_grid_fill=True)
    for vert in bm.verts:vert.co-=V((.01,3.52,163.50))
    bmesh.ops.holes_fill(bm,edges=[e for e in bm.edges if e.is_boundary],sides=0)
    bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
    me=bpy.data.meshes.new('Echo.cranium')
    bm.to_mesh(me);bm.free()
    return me
headmaster=ghost_head()
def under_glass(x,y,z):
    # Optional wisps are always under the glass, never painted on its surface.
    return V((x,front(x,z)+y,z))

def ribbon(name,pts,widths,phase):
    vs=[];uv=[];fs=[];n=41;m=8
    for j in range(n+1):
        t=j/n;p=curve(pts,t);w=curve([(r,0,0) for r in widths],t).x
        tangent=curve(pts,min(1,t+.001))-curve(pts,max(0,t-.001))
        basis=V((-tangent.z,0,tangent.x)).normalized()
        for kx in range(m):
            u=kx/(m-1);a=2*u-1
            b=p+basis*(a*w*(.94+.21*sin(t*17+phase+a)))
            b.y+=sin(t*10+phase)*a*w*.235+w*a*a*.08
            b.x+=1.38*sin(phase+t*12+1.72*a)*sin(pi*t)
            b.z+=1.57*cos(phase*.74+t*14+3*a)*sin(pi*t)
            # Taper and dissipate before reaching the face of the keel.
            b.x=clamp(b.x,-width(b.z)*.837,width(b.z)*.837)
            b.y=clamp(b.y,2.1,max(3,abs(front(b.x,b.z))-.8))
            vs.append(under_glass(*b));uv.append(((u if int(phase*10)%2 else 1-u),1.-t))
            if j>0 and kx>0:
                idx=j*m+kx;fs.append((idx-m-1,idx-m,idx,idx-1))
    geom(vapor,name,vs,fs,[mists[int(phase*7.12)%3]],smooth_faces=True,uv=uv)
def tendrils(x,z,d,s):
    # Broad wind-swept eddies, crossing at different depths under the facets.
    for i in range(7):
        depth=6.6+i*1.55
        arc=1 if i%2 else -.68
        l=R(56,88)
        y0=z+R(3,9)
        end=max(70.,z-l)
        def at(t):return y0+(end-y0)*t
        if i!=6:
            dx=R(-5.,5.);xx=x+dx
            pts=[(xx,depth,at(0)),(xx+s*arc*3.4,depth-.4,at(.13)),
                 (xx+s*(7*arc+2),depth+1.45,at(.25)),
                 (x*.71+s*R(-6.,6.),depth+.16,at(.46)),
                 (x*.34+s*R(-5.,10.),depth+2,at(.68)),(x*.42+R(-6,7),depth-.5,at(.87)),
                 (x*.22+R(-5,5),depth,at(1))]
        else:
            pts=[(x,depth,y0),(x-s*6,depth-2,at(.24)),(x-s*8,depth,at(.33)),
                 (x-s*5,depth-2,at(.42)),(x+s*4,depth-3,at(.49)),(x+s*8,depth-1,at(.66))]
        ribbon('Soul | cold eddy',pts,[2.9,8.15,9.33,7.,6.1,4.7,.34],.44+i*.745*s)
    for i in range(2):
        # Upper mist diffuses the cut from the chin into the lower stream.
        ribbon('Soul | breath',[(x+2*i,d,z+14),(x-3*s,d-1,z+4),
            (x+3*s,d-2,z-7),(x+9*s,d-1,z-14),(x+7*s,d-1,z-24)],
            [4.2,11.,9.0,6.,.02],.28+i*1.7)
    # Tiny mineral motes trapped in the wake.
    for i in range(41):
        r=R(.022,.18);v=R(0,1);x0=x*(1-v*.62)+R(-10,10)
        z0=z+7-v*50
        pos=under_glass(x0,R(4.5,11),z0)
        if abs(x0)<width(z0)*.79:
            shard(vapor,pos,(s*.2,0,1),r*R(1.5,3),r,False,lod=0).data.materials[0]=brim

def echo(col,idx,xc,zc,lean,yaw,tilt,sz):
    rot=Euler(tuple(map(radians,(tilt,lean,yaw))),'XYZ').to_matrix()
    def into(v):
        p=rot@(V(v)*sz);x=xc+p.x;z=zc+p.z
        # Nonplanar crystal exterior, with several cm of polished surface in front.
        return under_glass(x,15.74+.59*p.y,z)
    hdata=headmaster.copy()
    hdata.materials.clear();hdata.materials.append(soul)
    for f in hdata.polygons:
        f.material_index=0;f.use_smooth=True
    for attr in list(hdata.color_attributes):hdata.color_attributes.remove(attr)
    hdata.update()
    shades=[]
    for vert in hdata.vertices:
        x,y,z=vert.co
        ax=abs(x)
        left=1 if x>0 else -1
        gate=smooth(.55,-4.0,y)
        ex=(ax-(3.12 if idx==1 else 3.24))/2.12
        ez=(z-(3.02-.31*ex+.16*left+.09*sin(x*2.6)))/(1.48 if idx==1 else 1.28)
        # Different brow arches and jaw breadths for each ghost, no solid eyeballs.
        orbit=sqrt(ex*ex+ez*ez)
        eye=1.-smooth(.61,1.18,orbit)
        brow=exp(-((orbit-1.21)/.27)**2)
        nose=exp(-((ax-.54)/.42)**2-((z-.12+.23*x)/.79)**2)
        hollow=exp(-((ax-4.33)/1.51)**2-((z+2.9)/2.1)**2)
        malar=exp(-((ax-4.62)/1.53)**2-((z-.65)/.94)**2)
        mz=(z+4.81)/3.08
        mx=(x+left*.05+.21*sin(z*.74+idx))/(2.29 if idx==1 else 2.12)
        mouth=sqrt((mx*(1.-.075*mz))**2+(mz+.065*cos(x*1.3))**2)
        gap=1-smooth(.77,1.08,mouth)
        rim=exp(-((mouth-1.12)/.12)**2)
        tendon=exp(-((ax-2.98-.17*mz)/.26)**2)*exp(-mz*mz*.47)
        tear=exp(-((ax-3.08-.09*sin(2.1*z))/.19)**2)*exp(-((z+.58)/2.71)**2)
        y+=gate*(2.01*eye-.59*brow+1.20*nose+1.04*hollow-.62*malar+3.26*gap-.41*rim-.28*tendon)
        t=smooth(-1.5,-9.7,z)
        xx=x*(1.-.19*t)+.43*t*sin(.9*z+idx)
        zz=z-(7.4 if idx==1 else 6.0)*t
        edge=1-abs(vert.normal.y)
        sockets=clamp((eye*1.16+gap*1.36+nose*1.4+hollow*.52+tear*.44)*gate)
        light=clamp(.17+.25*edge**1.52+.16*vert.normal.z+.049*sin(2.34*z+.99*x)
                   +gate*(.39*brow+.29*rim+.21*tendon+.18*malar))
        light*=1-.999*sockets
        alpha=(.63+.29*edge)*smooth(-17,-5,zz)*smooth(8.,1.,y)
        alpha=clamp(alpha+.995*sockets*smooth(-14,-8,zz))
        shades.append((.001+light*.35,.005+light*.69,.017+light*.98,alpha))
        vert.co=into((xx,y,zz))
    colors=hdata.color_attributes.new(name='Tint',type='FLOAT_COLOR',domain='POINT')
    for i,c in enumerate(shades):colors.data[i].color=c
    hdata.update()
    head=put(bpy.data.objects.new('Echo.%d | hollow cry'%idx,hdata),col)
    hm=helmet.data.copy()
    hm.materials.clear()
    for mat in (hat,brim,brim,lamp):hm.materials.append(mat)
    # Reassign the four original imported indices after clearing slots.
    for a,b in zip(hm.polygons,helmet.data.polygons):a.material_index=b.material_index
    for attr in list(hm.color_attributes):hm.color_attributes.remove(attr)
    mat=Matrix.Translation((.0,.35,4.51)) @ Matrix.Rotation(-pi/2,4,'Z') @ Matrix.Rotation(radians(-6),4,'Y') @ Matrix.Scale(100.,4)
    for vert in hm.vertices:vert.co=into(mat@vert.co)
    hm.update()
    tint(hm,lambda p,n: (.031+.23*(1-abs(n.y))**3,.11+.36*(1-abs(n.y))**3,.204+.54*(1-abs(n.y))**3,.785+.2*abs(n.z)))
    put(bpy.data.objects.new('Echo.%d | lamp, rivets, bezel and crown'%idx,hm),col)
    def oncap(x,y,z):
        return into(mat@V((x*.01,y*.01,z*.01)))
    # Distinctive stepped rim, retaining tabs and Fresnel lens, following
    # the same deformation as the original helmet and its electrode cable.
    def lens(x,y,z):
        return oncap(13.6+.99255*z-.12187*x,y,4.2-.12187*z-.99255*x)
    def edge_loop(r,h,th,material):
        p=[lens(r*cos(i*tau/48),r*sin(i*tau/48),h) for i in range(49)]
        limb(col,'Lamp | rolled lip',p,[th]*3,material,48,6)
    edge_loop(2.69,2.65,.13,brim)
    edge_loop(2.26,2.79,.109,shadow)
    edge_loop(2.03,2.85,.057,brim)
    for j in range(8):
        a=j*pi/4
        sphere(col,'Lamp | pin',lens(2.47*cos(a),2.47*sin(a),2.84),(.10,.10,.10),brim,10)
    vv=[lens(0,0,3.52)];faces=[];clr=[(.84,1.,1.,1)]
    for j in range(1,12):
        r=j/11
        for k in range(36):
            a=tau*k/36
            c=(.13+.86*exp(-11*r*r)+.20*sin(r*15)**12+.09*cos(a*18)**2)
            vv.append(lens(2.18*r*cos(a),2.18*r*sin(a),2.84+.68*(1.-r*r)))
            clr.append((.51*c,.90*c,c,1.))
            v0=(j-1)*36+1+k;v1=(j-1)*36+1+(k+1)%36
            faces.append((0,v0,v1) if j==1 else (v0-36,v0,v1,v1-36))
    opt=geom(col,'Lamp | prismatic lens',vv,faces,[glass],smooth_faces=True)
    la=opt.data.color_attributes.new(name='Tint',type='FLOAT_COLOR',domain='POINT')
    for i,c in enumerate(clr):la.data[i].color=c
    # Sparse highlights near the front lip of the actual curved brim.
    for side in (-1,1):
        outline=[]
        for i in range(21):
            a=side*(pi*.22+i*.056)
            outline.append(oncap(cos(a)*12.23,sin(a)*11.21,2.02-.53*abs(sin(a))))
        limb(col,'Head band | wear',outline,[.01,.086,.1,.02],brim,22,6)
    tendrils(xc,zc-9,12.,1 if xc<0 else -1)
echo(souls[0],1,-20.58,184.6,-14,21,-17,1.17)
echo(souls[1],2,20.65,145.7,18,-6,-13,1.10)

def miner_hand():
    # Import only the pure anatomy builder; do not execute the original
    # character production or its posing and rendering steps.
    path=HERE.parent/'MineZombies/rebuild_miner_master_v2.py'
    tree=ast.parse(path.read_text(encoding='utf-8-sig'))
    fn=next(f for f in tree.body if isinstance(f,ast.FunctionDef) and f.name=='build_sculpted_zombie_hand_into_bm')
    env=dict(globals())
    exec(compile(ast.Module(body=[fn],type_ignores=[]),str(path),'exec'),env)
    bm=bmesh.new()
    cuff,spec,weights=env[fn.name](bm,bm.loops.layers.uv.verify(),'Right',V((0,0,0)),Z,0)
    bmesh.ops.holes_fill(bm,edges=cuff,sides=0)
    bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
    # Abduct individual fingers from the base of each knuckle around the palm.
    for v,skin in weights:
        pos=Matrix.Rotation(pi*.5,3,'Z')@v.co
        for key,angle in [('Thumb',24),('Index',16),('Middle',3),('Ring',-11),('Pinky',-25)]:
            if any(key in g for g in skin):
                root=Matrix.Rotation(pi*.5,3,'Z')@spec['fingers'][key]['joints'][0]
                pos=root+Matrix.Rotation(radians(angle),3,'Y')@(pos-root)
                break
        if pos.y<-1.25:pos.y=-1.25+(pos.y+1.25)*.16
        v.co=pos
    me=bpy.data.meshes.new('Palm and splayed fingers')
    bm.to_mesh(me);bm.free()
    # Fuse the roots of the fingers into the palm. Sculpt three tiny
    # creases into its inside surface before curving it against the glass.
    me.update()
    obj=put(bpy.data.objects.new('Imprint | hand',me),palm)
    select([obj])
    me.remesh_voxel_size=.137
    me.remesh_voxel_adaptivity=.0
    bpy.ops.object.voxel_remesh()
    mod=obj.modifiers.new('Smooth knuckles','SMOOTH')
    mod.iterations=4;mod.factor=.58
    bpy.ops.object.modifier_apply(modifier=mod.name)
    mod=obj.modifiers.new('Palm detail','DECIMATE')
    mod.ratio=.256
    bpy.ops.object.modifier_apply(modifier=mod.name)
    me=obj.data
    me.materials.clear();me.materials.append(soul)
    for f in me.polygons:f.use_smooth=True
    me.update()
    # Smooth interpolated color over the knuckles, without flattening their form.
    mesh_normals=[v.normal.copy() for v in me.vertices]
    shades=[]
    for v in me.vertices:
        x,y,z=v.co
        inward=smooth(.17,-1.05,y)
        f1=exp(-((z-6.6+.064*x*x-.26*x)/.27)**2)
        f2=exp(-((z-4.7-.2*sin(x*1.23)+.3*x)/.24)**2)
        f3=exp(-((x-1.83-.095*(z-3.5)**2)/.24)**2)*smooth(7.7,5.1,z)
        wrinkles=clamp(f1+f2+f3)*inward
        fine=.074*sin(3.1*x+.4*z)*sin(z*1.4)
        pad=smooth(6.8,8,z)*exp(-((z-10.8)/.34)**2)
        hollow=exp(-((z-4.26)/3.36)**2-((x+.65)/2.6)**2)
        y+=.21*wrinkles+.18*hollow+.056*pad+fine*.31
        c=clamp(.184+.31*(1-abs(mesh_normals[v.index].y))**1.36+.22*smooth(8,16,z)
                +fine-.113*wrinkles-.098*hollow-.13*pad)
        a=smooth(-.1,4.18,z)*(.49+.42*smooth(5,14,z))
        shades.append((.32*c,.78*c,c*.98,clamp(a)))
        v.co=under_glass(-22.7+1.82*x-.18*z,4.81+y*1.39,115.12+1.85*z)
    for attr in list(me.color_attributes):me.color_attributes.remove(attr)
    adj=[[] for _ in me.vertices]
    for edge in me.edges:
        a,b=edge.vertices
        adj[a].append(b);adj[b].append(a)
    for _ in range(3):
        shades=[tuple(.44*c[k]+.56*sum(shades[j][k] for j in adj[i])/max(1,len(adj[i])) for k in range(4))
                for i,c in enumerate(shades)]
    layer=me.color_attributes.new(name='Tint',type='FLOAT_COLOR',domain='POINT')
    for i,c in enumerate(shades):layer.data[i].color=c
    me.update()
    for i in range(5):
        a=R(-3.,3.)
        ribbon('Palm fog',[(-23+a,7,126),(-24+a*1.3,8,115),(-21+a*.77,8,106),
             (-13+a*.66,8,95),(-8+R(-3,4),7,78)],
             [2.,6.6,7.1,5.73,.09],i*1.2)

miner_hand()

print('Consolidating meshes at the animation pivots',flush=True)
# Preserve semantic objects and meaningful axes. Keep a separate, anchored scene
# origin for the rock, a floating body controller and individual soul pivots.
ctl=new_collection('00 | articulation')
def handle(name,loc,parent=None):
    obj=put(bpy.data.objects.new(name,None),ctl)
    obj.empty_display_type='PLAIN_AXES';obj.empty_display_size=.096
    obj.parent=parent;obj.location=V(loc)*.01
    return obj
root=handle('OBELISK | root',(0,0,0))
floatroot=handle('FLOAT | mass center',(0,0,184),root)
meshes=[]
fullparts={}
for i,(name,col) in enumerate(parts.items()):
    items=list(col.objects)
    if not items:continue
    for obj in items:
        if not obj.data.uv_layers:uv_project(obj.data)
        obj.data.uv_layers[0].name='UVMap'
    # Preserve color layers when consolidating the eye, dark fragments and spirits.
    if any('Tint' in obj.data.color_attributes for obj in items):
        for obj in items:
            if 'Tint' not in obj.data.color_attributes:tint(obj.data,lambda p,n:(1.,1.,1.,1.))
            obj.data.color_attributes.active_color=obj.data.color_attributes['Tint']
    select(items)
    if len(items)>1:bpy.ops.object.join()
    o=items[0];o.name=name;o.data.name='GEO_'+name.split(' | ')[0]
    bpy.ops.object.material_slot_remove_unused()
    center=centers[name]
    o.data.transform(Matrix.Scale(.01,4)@Matrix.Translation(-center))
    o.parent=root if i in (0,1,2,8) else floatroot
    o.location=center*.01-(floatroot.location if o.parent==floatroot else V((0,0,0)))
    o.data.update()
    o['role']=name
    meshes.append(o)
    fullparts[name]=dict(triangles=sum(len(f.vertices)-2 for f in o.data.polygons),
                         pivot_cm=list(center),materials=[m.name for m in o.data.materials])
bpy.context.view_layer.update()
bpy.data.orphans_purge(do_recursive=True)
def contact_field(objects):
    # Bake local, scale-aware visibility into the mesh. The spectral layer and
    # particles do not occlude the rock, nor does the back of the soul window.
    from mathutils.bvhtree import BVHTree
    indices=(0,1,2,3,4,5,8)
    verts=[];polys=[]
    for idx in indices:
        obj=objects[idx]
        off=len(verts)
        verts.extend([obj.matrix_world@v.co for v in obj.data.vertices])
        polys.extend([tuple(off+i for i in f.vertices) for f in obj.data.polygons])
    tree=BVHTree.FromPolygons(verts,polys,all_triangles=False,epsilon=.000018)
    for idx in indices:
        ob=objects[idx];me=ob.data
        if 'Tint' not in me.color_attributes:tint(me,lambda p,n:(1.,1.,1.,1.))
        colors=me.color_attributes['Tint']
        me.color_attributes.active_color=colors
        reach=.126 if idx in (0,1,2) else .078
        rays=22 if idx in (0,1,5) else 14
        for v in me.vertices:
            point=ob.matrix_world@v.co
            n=v.normal.copy()
            if n.length<.001:continue
            n.normalize()
            u=n.orthogonal().normalized();side=n.cross(u)
            start=point+n*.00125
            vis=0.
            phase=v.index*1.358
            for j in range(rays):
                height=sqrt((j+.5)/rays)
                a=phase+j*2.399963
                ray=height*n+sqrt(1.-height*height)*(cos(a)*u+sin(a)*side)
                dist=tree.ray_cast(start,ray,reach)[3]
                if dist is not None:vis+=(1.-dist/reach)**1.6
            occlusion=1-min(.70,vis/rays*.89)
            # Cool residual light within the cavity, falling off towards the toe.
            bounce=clamp(1.-(point-V((0,-.21,2.4))).length/.62)**2
            c=colors.data[v.index]
            c.color=(occlusion, min(1.,occlusion+.073*bounce),
                     min(1.,.087*bounce+occlusion**.89),c.color[3])
    for mat in (gem,rock,pane):
        nt=mat.node_tree
        bs=nt.nodes.get('Principled BSDF')
        target=bs.inputs['Base Color']
        source=target.links[0].from_socket
        color=next((node for node in nt.nodes if node.type=='VERTEX_COLOR'),None)
        if not color:
            color=nt.nodes.new("ShaderNodeVertexColor");color.layer_name='Tint'
            color.location=(-205,720)
        mix=nt.nodes.new('ShaderNodeMixRGB')
        mix.location=(88,483);mix.blend_type='MULTIPLY';mix.inputs[0].default_value=1.
        mix.label='Baked contact · local visibility'
        nt.links.new(source,mix.inputs[1]);nt.links.new(color.outputs['Color'],mix.inputs[2])
        nt.links.new(mix.outputs[0],target)
    print('Contact lighting baked to Tint',flush=True)

def spectral_response():
    # View-dependent thin edges, usable without lights in the native master.
    # Keep the vertex colors on the exchange meshes for a stable fallback.
    for mat,mult,floor in [(soul,2.1,.65),(hat,1.5,.19),(wisp,.51,.49)]:
        nt=mat.node_tree
        bs=nt.nodes.get('Principled BSDF')
        def make(typ,x,y,label):
            n=nt.nodes.new(typ);n.location=(x,y);n.label=label;return n
        layer=make('ShaderNodeLayerWeight',-650,-80,'Grazing angle')
        layer.inputs['Blend'].default_value=.39
        curve_node=make('ShaderNodeMath',-419,-60,'Silhouette falloff')
        curve_node.operation='POWER';curve_node.inputs[1].default_value=1.32
        add=make('ShaderNodeMath',-125,-70,'Ghost luminance')
        add.operation='MULTIPLY_ADD';add.inputs[1].default_value=mult;add.inputs[2].default_value=floor
        nt.links.new(layer.outputs['Facing'],curve_node.inputs[0])
        nt.links.new(curve_node.outputs[0],add.inputs[0])
        nt.links.new(add.outputs[0],bs.inputs['Emission Strength'])
        if mat==soul:
            nt.links.new(next(q for q in nt.nodes if q.type=='VERTEX_COLOR').outputs['Color'],bs.inputs['Emission Color'])
            bs.inputs['Specular IOR Level'].default_value=.16
    glass.node_tree.links.new(next(t for t in glass.node_tree.nodes if t.type=='VERTEX_COLOR').outputs['Color'],
        glass.node_tree.nodes.get('Principled BSDF').inputs['Emission Color'])
    glass.node_tree.nodes.get('Principled BSDF').inputs['Emission Strength'].default_value=2.68
    for surface in (gem,pane):
        main=surface.node_tree.nodes.get('Principled BSDF')
        main.inputs['Specular IOR Level'].default_value=.27
        main.inputs['Coat Roughness'].default_value=.29
    # Micro-pitting is subordinate to the geological normal, in object meters.
    for mat in (rock,gem,pane):
        nt=mat.node_tree
        bs=nt.nodes.get('Principled BSDF')
        src=bs.inputs['Normal'].links[0].from_socket
        coords=nt.nodes.new('ShaderNodeTexCoord');coords.location=(-840,-760)
        flake=nt.nodes.new('ShaderNodeTexNoise');flake.location=(-558,-743)
        flake.inputs['Scale'].default_value=286 if mat==rock else 468
        flake.inputs['Detail'].default_value=3.5
        flake.inputs['Roughness'].default_value=.67
        bump=nt.nodes.new('ShaderNodeBump');bump.location=(99,-420)
        bump.inputs['Strength'].default_value=.53 if mat==rock else .13
        bump.inputs['Distance'].default_value=.0015 if mat==rock else .00025
        nt.links.new(coords.outputs['Object'],flake.inputs['Vector'])
        nt.links.new(flake.outputs['Fac'],bump.inputs['Height'])
        nt.links.new(src,bump.inputs['Normal']);nt.links.new(bump.outputs['Normal'],bs.inputs['Normal'])

contact_field(meshes)

def save_fbx(path,objects):
    select(objects)
    bpy.ops.export_scene.fbx(filepath=str(path),use_selection=True,
       object_types={'MESH','EMPTY'},axis_forward='-Y',axis_up='Z',apply_unit_scale=True,
       apply_scale_options='FBX_SCALE_ALL',mesh_smooth_type='FACE',colors_type='LINEAR',
       use_mesh_modifiers=True,use_triangles=True,use_tspace=True,add_leaf_bones=False,
       bake_anim=False,path_mode='RELATIVE',embed_textures=False)
def save_glb(path):
    # Blender cannot transport several independently named material vertex
    # colors on the same primitive, so export a single explicit RGBA stream
    # on a triangulated copy of each object. Native master retains quads.
    copies=[];export_materials={}
    for src in meshes:
        ob=src.copy();ob.data=src.data.copy()
        ctl.objects.link(ob);copies.append(ob)
        data=ob.data
        bm=bmesh.new();bm.from_mesh(data)
        bmesh.ops.triangulate(bm,faces=list(bm.faces),quad_method='BEAUTY',ngon_method='BEAUTY')
        bm.to_mesh(data);bm.free();data.update()
        for i,source in enumerate(list(data.materials)):
            if source.name in export_materials:
                data.materials[i]=export_materials[source.name]
                continue
            mat=source.copy()
            export_materials[source.name]=mat
            data.materials[i]=mat
            tree=mat.node_tree
            bs=tree.nodes.get('Principled BSDF')
            if source in (rock,gem,pane):
                # COLOR_0 multiplies baseColorFactor and baseColorTexture in glTF.
                image=next(n for n in tree.nodes if n.type=='TEX_IMAGE' and '_BC' in n.image.name)
                tree.links.new(image.outputs[0],bs.inputs['Base Color'])
            for key in ('Base Color','Alpha'):
                ip=bs.inputs[key]
                if ip.links and ip.links[0].from_node.type=='VERTEX_COLOR':
                    tree.links.remove(ip.links[0])
                    ip.default_value=(1.,1.,1.,1.) if key=='Base Color' else .995
    select([root,floatroot]+copies)
    bpy.ops.export_scene.gltf(filepath=str(path),export_format='GLB',use_selection=True,
        export_image_format='AUTO',export_yup=True,export_materials='EXPORT',
        export_tangents=True,export_animations=False,export_cameras=False,
        export_lights=False,export_vertex_color='NAME',export_vertex_color_name='Tint',export_extras=True)
    for ob in copies:bpy.data.objects.remove(ob,do_unlink=True)
def export_lod(idx):
    objects=[]
    counts={}
    for i,o in enumerate(meshes):
        if (idx>=2 and i==8) or (idx==3 and i==12):continue
        if not idx:
            obj=o
        else:
            obj=o.copy();obj.data=o.data.copy();ctl.objects.link(obj)
            obj.name=o.name+'_LOD'+str(idx)
            select([obj])
            ratio=([.43,.48,.53,.78,.80,.48,.51,.5,.57,.45,.45,.53,.52],
                   [.186,.185,.30,.57,.61,.23,.18,.22,.32,.19,.19,.21,.24],
                   [.074,.09,.105,.34,.36,.117,.106,.11,.1,.08,.08,.081,.122])[idx-1][i]
            # Protect the aperture lip, cap, contact edges and translucent seam
            # using their face-boundary flags before reducing the interior.
            if idx==3 and i in (0,1,2,3,4,5,6):
                # Drop sub-4 cm floating detail islands at long range.
                temp=bmesh.new();temp.from_mesh(obj.data)
                remaining=set(temp.verts); cull=[]
                while remaining:
                    v=remaining.pop();stack=[v];island=[v]
                    while stack:
                        u=stack.pop()
                        for edge in u.link_edges:
                            p=edge.other_vert(u)
                            if p in remaining:
                                remaining.remove(p);stack.append(p);island.append(p)
                    if max((p.co-v.co).length_squared for p in island)<.04**2:cull.extend(island)
                if cull:bmesh.ops.delete(temp,geom=cull,context='VERTS')
                temp.to_mesh(obj.data);temp.free()
            vg=obj.vertex_groups.new(name='Silhouette')
            bm=bmesh.new();bm.from_mesh(obj.data)
            bm.normal_update();bm.verts.index_update()
            edges=[e for e in bm.edges if e.is_boundary or e.calc_face_angle(0)>.78 or
                   (len(e.link_faces)==2 and e.link_faces[0].material_index!=e.link_faces[1].material_index)]
            exposed=list({v.index for e in edges for v in e.verts});bm.free()
            if exposed:vg.add(exposed,1.,'REPLACE')
            mod=obj.modifiers.new('Decimate interior','DECIMATE')
            mod.decimate_type='COLLAPSE';mod.use_collapse_triangulate=True
            mod.ratio=ratio
            if idx==1:
                mod.vertex_group=vg.name;mod.vertex_group_factor=3.2;mod.invert_vertex_group=True
            bpy.ops.object.modifier_apply(modifier=mod.name)
        objects.append(obj)
        counts[o.name]=sum(len(f.vertices)-2 for f in obj.data.polygons)
    save_fbx(EXP/f'MagicCrystalObelisk_Ghosts_LOD{idx}.fbx',[root,floatroot]+objects)
    if idx:
        for obj in objects:bpy.data.objects.remove(obj,do_unlink=True)
    print('Export LOD',idx,'triangles',sum(counts.values()),flush=True)
    return dict(triangles=sum(counts.values()),parts=counts)

# Native lookdev lighting and a camera are saved for the artist. No scene render.
studio=new_collection('90 | Studio  ·  excluded from exports')
def aim(o,target):
    o.rotation_euler=(V(target)-o.location).to_track_quat('-Z','Y').to_euler()
def light(name,xyz,target,energy,size,col):
    d=bpy.data.lights.new(name,'AREA');d.energy=energy;d.shape='DISK';d.size=size;d.color=col
    ob=put(bpy.data.objects.new(name,d),studio)
    ob.location=xyz;aim(ob,target);return ob
light('Vault | skylight',(-4.1,-3.45,5.9),(0,0,1.76),556,4.72,(.84,.91,1.0))
light('Ridge | narrow rear strip',(1.5,1.6,3.8),(0,0,1.9),382,2.0,(.47,.68,1.0))
light('Lower edge',(-1.7,1.1,1.34),(0,0,.74),96,1.2,(.78,.89,1.0))
light('Fill | front',(3.9,-3.1,1.67),(0,0,1.56),127,2.86,(.76,.87,1.0))
irislight=bpy.data.lights.new('Iris return','POINT');irislight.color=(.25,.58,1.);irislight.energy=5.4;irislight.shadow_soft_size=.17
il=put(bpy.data.objects.new('Iris return',irislight),studio);il.parent=floatroot;il.location=(0,-.37,.56)
world=bpy.data.worlds.new('Quarry | neutral gallery');world.use_nodes=True
world.node_tree.nodes.get('Background').inputs['Color'].default_value=(.14,.17,.22,1.)
world.node_tree.nodes.get('Background').inputs['Strength'].default_value=.63
scene.world=world
camera=put(bpy.data.objects.new('Portrait | near frontal',bpy.data.cameras.new('Obelisk portrait')),studio)
camera.location=(.40,-8.45,1.83);aim(camera,(0,0,1.8))
camera.data.type='ORTHO';camera.data.ortho_scale=4.02
scene.camera=camera
scene.render.resolution_x=1800;scene.render.resolution_y=2400;scene.render.resolution_percentage=100
for a in bpy.context.screen.areas:
    if a.type=='VIEW_3D':
        s=a.spaces.active
        s.overlay.show_overlays=False
        s.region_3d.view_rotation=Quaternion((1,0,0),pi/2)
        s.region_3d.view_location=(0,0,1.8);s.region_3d.view_distance=5.6
        s.region_3d.view_perspective='ORTHO'
        s.shading.type='MATERIAL'
        s.shading.use_scene_lights=True;s.shading.use_scene_world=False
        s.shading.studiolight_background_alpha=.14;s.shading.studiolight_background_blur=1.
root['family']='White Cliffs Quarry Cavern'
root['model_revision']='GhostV3_20261212'
root['height_m']=3.60
floatroot['notes']='Local origin near center of mass. Ground base remains fixed.'
readme=bpy.data.texts.new('START HERE | 魔晶方尖碑')
readme.write("""魔晶方尖碑   /   GHOST V3
正面朝 -Y。单位米。地面原点位于岩座中心。
01–03 固定岩座与岩爪。FLOAT 控制悬空碑身。
04–05 断层两段。06 眼窝。07 旋涡。08 黑瞳。09 碎岩。
10–11 两名矿工。12 手印。13 幽魂烟缕。
纹理内嵌。着色预览或 Cycles 可见晶体内的矿工与透明叠层。
相机与灯光在 90 集合，不随网格导出。无游戏行为和动作。
""")
bpy.ops.object.select_all(action='DESELECT')
bpy.context.view_layer.objects.active=root
master=MASTER/'MagicCrystalObelisk_Ghosts_V3.blend'
# Pack only resources belonging to this new scene.
for im in bpy.data.images:
    if im.source=='FILE' and im.users and not im.packed_file:
        im.pack()
# Export transparency as continuous alpha in interchange files, while Cycles
# and the native Eevee master retain per-pixel order-independent dithering.
for m in (soul,*mists,pane,wisp,hat,vort):m.surface_render_method='BLENDED'
save_glb(EXP/'MagicCrystalObelisk_Ghosts_V3.glb')
lods=[export_lod(i) for i in range(4)]
for m in (soul,*mists,pane,wisp,hat,vort):m.surface_render_method='DITHERED'
spectral_response()
bpy.data.orphans_purge(do_recursive=True)
bpy.ops.object.select_all(action='DESELECT')
bpy.context.view_layer.objects.active=root
bpy.ops.wm.save_as_mainfile(filepath=str(master),relative_remap=True)
print('Master written:',master,flush=True)
receipt={'name':'MagicCrystalObelisk','version':'GhostV3_20261212','authoring':bpy.app.version_string,
         'native':str(master),'exports':str(EXP),'height_cm':360,'parts':fullparts,'lod':lods,
         'sources':['MineZombies/BlenderMaster/MinerZombie_Master_V2.blend','MineZombies/Props/MineProps_Master.blend',
                  'Tools/Monsters/MagicCrystalObelisk/make_surfaces_v3.py','Tools/Monsters/MineZombies/rebuild_miner_master_v2.py'],
         'gameplay':False,'imported_into_ue':False,'runtime_tested':False,'preview_rendered':False}
(LOG/'model.json').write_text(json.dumps(receipt,indent=2,ensure_ascii=False),encoding='utf8')
print('PRODUCTION COMPLETE',str(LOG/'model.json'),flush=True)
