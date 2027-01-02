"""Parametric scroll. Local centimetres, +Z is up, front is -Y. Script runs in background Blender."""
import bpy, bmesh, sys, json
from pathlib import Path
from math import sin, cos, pi, exp, sqrt, tanh, atan2, ceil
from mathutils import Vector, Matrix

HERE=Path(__file__).resolve().parent
def workspace(folder):
    root = folder.resolve()
    project = Path(__file__).resolve().parents[4]
    for data in (project/'Content', project/'SourceAssets', project/'Tools',
                 Path('F:/FPSGAMEData/ArtProduction/SourceAssets')):
        if root.is_relative_to(data.resolve()):
            raise ValueError('Select an empty, independent work directory')
    return root


root=workspace(Path(sys.argv[sys.argv.index('--')+1]))
for output in [root/'geometry.json', root/'WovenScroll.blend']:
    if output.exists() or output.is_symlink():
        raise FileExistsError(output)
for suffix in ('BC','ORM','N'):
    image_path=root/'Textures'/f'T_WovenScroll_{suffix}.png'
    if not image_path.is_file() or image_path.resolve()!=image_path:
        raise ValueError(image_path)
fbx=root/'FBX'
fbx.mkdir(parents=True,exist_ok=False)
variants=json.loads((HERE.parent/'bands.json').read_text(encoding='utf8'))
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

class Shell:
    """UVs are attached to loops so the paper edge and both rope seams remain welded."""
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
        data.materials.append(blue)
        return ob

# One unbroken sheet. Pitch increases inside the roll and the lip is released near both ends.
def rolled(t,f,side):
    v=12*f
    seam=.061*sin(v*.86)+.074*cos(.39*v+.3)+.043*sin(v*2.73)+.015*sin(v*8.8)
    seam+=.157*bell((v-7.48)/.44)+.073*bell((v+9.4)/.2)-.052*bell((v+8.6)/.25)
    angle=tau*t-.918+seam*exp(-t/.046)
    curl=abs(f)**6
    z=v-.225*t*f+.12*sin(t*3+.57)*f+.122*cos(2*angle+1.82)*curl
    z+=curl*(.057*sin(7*angle+.67*v)+.048*sin(16.54*angle+v)+.031*sin(34*angle+v))
    z+=curl*side*.015
    z-=curl*f*(.175*bell((t-.095)/.011)+.119*bell((t-.304)/.022))
    r=2.68-.18*t-.165*max(t-.93,0)**2
    r+=.117*curl-.095*bell((v-.27)/1.46)
    r+=.033*cos(3*angle+.23*v)+.024*sin(5*angle-.18*v)
    r+=.014*sin(10.2*angle+.73*v)+.009*cos(18.5*angle-.9*v)
    r+=.022*curl*cos(11*angle-.43*v)
    r+=exp(-t/.025)*(.06+.128*curl+.093*bell((v-7.75)/1.7)+.055*sin(1.62*v))
    r+=.034*side
    return (r*sin(angle)+.044*sin(.42*v),-r*cos(angle)+.03*cos(.55*v),z)

def make_skin():
    part=Shell('Vellum | spiral, turn-under and deckled rim')
    counts=[(160,112,83),(68,42,35),(40,25,18),(22,15,10)][grade]
    n,m,j=counts
    f=steps(0,1,n)[:-1]+steps(1,2,m)[:-1]+steps(2,3.48,j)
    # More edge samples on the exposed torn side than in the unprinted inner winding.
    up=[[-1,-.99,-.973,-.934,-.86,-.76,-.68,-.60,-.47,-.33,-.17,-.06,
          0,.072,.165,.29,.41,.54,.591,.62,.66,.7,.79,.87,.943,.977,.991,1],
        [-1,-.972,-.91,-.75,-.58,-.37,-.12,.02,.137,.32,.49,.62,.72,.85,.94,.977,1],
        [-1,-.946,-.76,-.47,-.13,.06,.22,.51,.68,.85,.95,1],
        [-1,-.84,-.45,-.04,.21,.57,.83,1]][grade]
    for side in [-1,1]:
        for k in range(len(f)-1):
            # Only the outside leaf owns the printed panel.
            if side>0 and f[k]<1:
                tex=lambda a,b:(20+1400*a,1024+1002*b)
            else:
                start=int(f[k])
                tex=lambda a,b:(490+(a-start)*908,1024+1002*b)
            part.grid(f[k:k+2],up,lambda a,b:rolled(a,b,side),tex)
    for edge in [-1,1]:
        part.grid(f,[-1,1],lambda a,b:rolled(a,edge,b),
                  lambda a,b:(1902+86*b,1103+247*a))
    for end in [0,f[-1]]:
        part.grid(up,[-1,1],lambda a,b:rolled(end,a,b),
                  lambda a,b:(1902+94*b,1550+425*a))
    part.finish(.97)

def spline(points,subdivisions):
    knots=[Vector(p) for p in points]
    curve=[]
    for i in range(len(knots)-1):
        p,q,r,s=knots[max(i-1,0)],knots[i],knots[i+1],knots[min(i+2,len(knots)-1)]
        for f in steps(0,1,subdivisions)[:-1]:
            curve.append(q+.5*f*((r-p)+f*((2*p-5*q+4*r-s)+f*(3*q-3*r+s-p))))
    return curve+[knots[-1]]

def frames(path):
    # Rotation-minimizing frames keep the lay continuous around tight knots.
    points=[Vector(p) for p in path]
    result=[]
    prev=None
    length=0
    for i,p in enumerate(points):
        t=(points[min(i+1,len(points)-1)]-points[max(0,i-1)]).normalized()
        if prev is None:
            axis=Vector((0,0,1)) if abs(t.z)<.93 else Vector((0,1,0))
            a=t.cross(axis).normalized()
        else:
            length+=(p-points[i-1]).length
            a=(prev.rotation_difference(t) @ a).normalized()
        b=t.cross(a).normalized()
        result.append((p,a,b,length))
        prev=t
    return result

def tube(part,path,radius,segs,brass=False,taper=0,phase=0):
    fr=frames(path)
    def at(i,j):
        p,a,b,s=fr[i]
        u=j*tau/segs
        r=radius*(1-taper*(s/fr[-1][3])**3)
        return p+r*(cos(u)*a+sin(u)*b)
    def coords(i,j):
        return (1790+231*j/segs,26+91*fr[i][3]) if brass else (1480+269*j/segs,phase+fr[i][3]*176)
    part.grid(range(len(fr)),range(segs+1),at,coords)
    for end in [0,len(fr)-1]:
        u,v=((1910,770) if brass else (1614,1418))
        part.poly([at(end,j) for j in range(segs)],
                  [(u+71*cos(j*tau/segs),v+71*sin(j*tau/segs)) for j in range(segs)])

def plait(part,path,r,phase=0,pitch=2.2):
    if grade>=2:
        tube(part,path,r,[0,0,8,5][grade],phase=53*phase)
        return
    fr=frames(path)
    for j in range(3):
        strand=[]
        for p,a,b,s in fr:
            angle=s*tau/pitch+phase+tau*j/3
            strand.append(p+(a*cos(angle)+b*sin(angle))*(r*.503))
        tube(part,strand,r*.509,[10,6][grade],phase=304*j+127*phase)

def cordage():
    waist=.27
    n=(146,78,39,23)[grade]
    belt=Shell('Cord | three wound passes')
    for turn in [-1,0,1]:
        def wrap(a):
            radius=2.808+.024*sin(4*a+turn*.14)+.023*cos(3*a)+.025*sin(8*a)
            return (radius*sin(a),-radius*cos(a),waist+.55*turn+.038*sin(a+.45*turn)+.048*cos(2*a))
        path=[wrap(t) for t in steps(-.025,tau+.025,n)]
        plait(belt,path,.282,turn+2,2.19)
    belt.finish(1.6)
    for hand in [-1,1]:
        side='L' if hand<0 else 'R'
        knot=Shell('Cord | binding knot '+side)
        # Each end emerges under the other crossing and falls in a different curve.
        wrap=[
            (.05,-2.79,-.13),(.34,-2.85,.51),(.29,-3.12,.98),
            (.16,-3.47,1.03),(.25,-3.67,.69),(.33,-3.7,.23),
            (.31,-3.59,-.17),(.215,-3.28,-.44),(.12,-3.04,-.25),
            (.36,-3.18,.14),(.64,-3.28,-.05),(.875,-3.33,-.54),
            (1.08,-3.24,-1.10),(1.29,-3.04,-1.98),(1.43,-2.87,-2.69),
            (1.53,-2.82,-3.22)]
        curve=[(hand*x,y,z+(0 if i<10 else (i-10)*.036*hand)) for i,(x,y,z) in enumerate(wrap)]
        plait(knot,spline(curve,[6,3,2,1][grade]),.257,1+hand*.72,1.94)
        knot.finish(1.62)
        # Whipped ends. The two coils lock the tips, below which the yarn splits.
        end=Shell('Cord | whipping and loose yarns '+side)
        tip=Vector(curve[-1])
        curl=[]
        for t in steps(0,1,(61,31,21,14)[grade]):
            a=t*tau*2.08
            curl.append(tip+Vector((.293*cos(a)-.076*hand*(1-t),.293*sin(a),.57-.55*t)))
        tube(end,curl,.158,(10,7,6,4)[grade],phase=270)
        count=(22,9,4,2)[grade]
        for i in range(count):
            a=i*2.39996
            dist=.24+.077*sin(3.9*i)
            length=.43+.11*cos(4*i)
            def loose(t):
                d=dist*(.44+.91*t)
                return tip+Vector((d*cos(a+t*.52)+hand*.113*t,d*sin(a+t*.52),.095-t*(length+.095)))
            tube(end,[loose(t) for t in steps(0,1,[5,3,2,1][grade])],
                [.055,.084,.119,.155][grade],(5,4,4,4)[grade],taper=.31,phase=i*237)
        end.finish(1.76)

def charm():
    part=Shell('Bronze | hammered pendant and bail')
    sectors=[48,24,14,9][grade]
    facets=[20,12,8,5][grade]
    # A turned boss with a beaded collar, a narrow recessed groove and a small loop.
    rows=[(-.42,.043),(-.393,.16),(-.346,.25),(-.237,.345),(-.126,.398),
          (0,.419),(.124,.402),(.236,.35),(.317,.27),(.352,.188),
          (.378,.161),(.389,.215),(.464,.215),(.49,.13),(.565,.1)]
    if grade>=2:
        rows=[rows[i] for i in [0,2,4,5,6,8,10,12,14]]
    def jewel(j,i):
        h,r=rows[i]
        a=tau*j/sectors
        r+=.005*cos(7*a+i*.43)+.003*sin(4*a+i)
        return (r*cos(a),-3.21+r*sin(a),-1.179+h)
    part.grid(range(sectors+1),range(len(rows)),jewel,
              lambda j,i:(1798+224*j/sectors,17+(rows[i][0]+.42)*283))
    for k in [0,len(rows)-1]:
        part.poly([jewel(j,k) for j in range(sectors)],
                  [(1900+78*cos(tau*j/sectors),408+78*sin(tau*j/sectors)) for j in range(sectors)])
    def ring(j,k):
        a,b=j*tau/facets,k*tau/width
        r=.214+.048*cos(b)
        return (r*cos(a),-3.20+.048*sin(b),-.453+r*sin(a))
    width=[10,7,5,4][grade]
    part.grid(range(facets+1),range(width+1),ring,
              lambda j,k:(1802+187*k/width,507+337*j/facets))
    part.finish()

textures={}
for suffix in ('BC','ORM','N'):
    image=bpy.data.images.load(str(root/'Textures'/f'T_WovenScroll_{suffix}.png'))
    image.alpha_mode='CHANNEL_PACKED'
    image.colorspace_settings.name='sRGB' if suffix=='BC' else 'Non-Color'
    textures[suffix]=image

def make_mat(name,variant):
    m=bpy.data.materials.new(name)
    m.use_nodes=True
    nt=m.node_tree
    shader=nt.nodes.get('Principled BSDF')
    shader.location=(410,0)
    nt.nodes.get('Material Output').location=(755,0)
    def create(kind,x,y):
        n=nt.nodes.new('ShaderNode'+kind)
        n.location=(x,y)
        return n
    def link(a,b):
        nt.links.new(a,b)
    tex={}
    for k,y in [('BC',415),('ORM',55),('N',-320)]:
        tex[k]=create('TexImage',-1080,y)
        tex[k].image=textures[k]
        tex[k].label=k
    def tint(label,x,y,mask,color,rgb):
        n=create('MixRGB',x,y)
        n.blend_type='MULTIPLY'
        n.label=label
        if mask is not None:
            link(mask,n.inputs[0])
        else:
            n.inputs[0].default_value=0
        link(rgb,n.inputs[1])
        n.inputs[2].default_value=(*color,1)
        return n.outputs[0]
    paper=tint('Drafting ink',-637,369,tex['ORM'].outputs['Alpha'] if variant['ink'] else None,
               (.115,.087,.059),tex['BC'].outputs['Color'])
    cord=tint('Cord dye',-372,369,tex['BC'].outputs['Alpha'],variant['color'],paper)
    sep=create('SeparateColor',-632,-75)
    link(tex['ORM'].outputs['Color'],sep.inputs[0])
    link(sep.outputs['Green'],shader.inputs['Roughness'])
    link(sep.outputs['Blue'],shader.inputs['Metallic'])
    cavity=create('MixRGB',-128,229)
    cavity.blend_type='MULTIPLY'
    cavity.inputs[0].default_value=.65
    link(cord,cavity.inputs[1]);link(sep.outputs['Red'],cavity.inputs[2])
    link(cavity.outputs[0],shader.inputs['Base Color'])
    normal=create('NormalMap',-330,-311)
    link(tex['N'].outputs['Color'],normal.inputs['Color'])
    link(normal.outputs['Normal'],shader.inputs['Normal'])
    m.use_fake_user=True
    return m

mats={k:make_mat('MI_'+k,s) for k,s in variants.items()}
blue=mats['EnchantBlue']
slot=bpy.data.materials.new('Material_0.001')
def activate(objects):
    bpy.ops.object.select_all(action='DESELECT')
    for ob in objects:
        ob.select_set(True)
    bpy.context.view_layer.objects.active=objects[0]

def export(ob,index):
    copy=ob.copy()
    copy.data=ob.data.copy()
    group.objects.link(copy)
    copy.data.materials.clear()
    copy.data.materials.append(slot)
    for v in copy.data.vertices:
        v.co*=100
    copy.data.update()
    scene.unit_settings.scale_length=.01
    activate([copy])
    dest=fbx/('SM_magic_scroll'+(f'_LOD{index}' if index else '')+'.fbx')
    try:
        bpy.ops.export_scene.fbx(filepath=str(dest),use_selection=True,object_types={'MESH'},
                      apply_unit_scale=True,apply_scale_options='FBX_SCALE_NONE',axis_forward='-Y',axis_up='Z',
                      mesh_smooth_type='FACE',use_tspace=True,bake_anim=False,path_mode='STRIP')
    finally:
        scene.unit_settings.scale_length=1.
        tmp=copy.data
        bpy.data.objects.remove(copy,do_unlink=True)
        bpy.data.meshes.remove(tmp)
    return dict(file='FBX/'+dest.name,triangles=len(ob.data.polygons))

collections=[]
info=dict(art='WovenScroll',body_height_cm=24,source='20261212-Woven',lods=[])
for grade in range(4):
    group=bpy.data.collections.new('MASTER | sheets and cordage' if not grade else f'LOD{grade-1}')
    scene.collection.children.link(group)
    collections.append(group)
    make_skin()
    cordage()
    charm()
    lowest=min(v.co.z for ob in group.objects for v in ob.data.vertices)
    highest=max(v.co.z for ob in group.objects for v in ob.data.vertices)
    for part in group.objects:
        for v in part.data.vertices:
            v.co.z=(v.co.z-lowest)*.24/(highest-lowest)
        part.data.update()
    if not grade:
        info['master_triangles']=sum(len(p.vertices)-2 for ob in group.objects for p in ob.data.polygons)
    else:
        activate(list(group.objects))
        bpy.ops.object.join()
        obj=bpy.context.object
        obj.name=f'SM_magic_scroll_LOD{grade-1}'
        obj.data.name=obj.name
        bm=bmesh.new()
        bm.from_mesh(obj.data)
        bmesh.ops.triangulate(bm,faces=list(bm.faces),quad_method='BEAUTY')
        bm.to_mesh(obj.data)
        bm.free()
        obj.data.update()
        info['lods'].append(export(obj,grade-1))
    group.hide_viewport=True
    group.hide_render=True

collections[0].hide_viewport=False
collections[0].hide_render=False
bpy.context.view_layer.update()
bpy.ops.object.select_all(action='DESELECT')
bpy.context.view_layer.objects.active=collections[0].objects[0]
for screen in bpy.data.screens:
    for area in screen.areas:
        if area.type=='VIEW_3D':
            sp=area.spaces.active
            sp.region_3d.view_location=(0,0,.12)
            sp.region_3d.view_distance=.416
            sp.region_3d.view_rotation=Vector((-.25,1,-.21)).to_track_quat('-Z','Y')
            sp.clip_start=.001
            sp.overlay.show_floor=False
            sp.overlay.show_axis_x=False
            sp.overlay.show_axis_y=False
            sp.shading.type='MATERIAL'
bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=str(root/'WovenScroll.blend'),compress=True)
(root/'geometry.json').write_text(json.dumps(info,indent=2),encoding='utf8')
print('SCROLL_GEOMETRY',info,flush=True)
