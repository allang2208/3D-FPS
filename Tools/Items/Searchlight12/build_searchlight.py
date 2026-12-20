"""Blender 5.1 | -b --factory-startup --python-exit-code 1 -P build_searchlight.py -- <author-folder>
All construction coordinates are in millimetres. Front = -Y. Screen right on rear view = -X.
"""
import bpy, sys, math, os
from pathlib import Path
from math import pi, tau, sin, cos, atan2, sqrt, floor, ceil, radians, acos
from mathutils import Vector as V, Matrix as M, Quaternion as Q

if not bpy.app.background:
    raise RuntimeError("Build this file in an isolated background Blender session.")
here = Path(__file__).resolve().parent
folder = Path(sys.argv[sys.argv.index('--')+1]).resolve()
ref = folder / "Searchlight12_Reference.png"
dest = folder / "Searchlight12_Master.blend"
if dest.exists():
    raise FileExistsError("Choose a fresh author folder for a new master")
folder.mkdir(parents=True, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.name = "SL12   •   十二芯探照灯"
scene.unit_settings.system = 'METRIC'
scene.unit_settings.length_unit = 'MILLIMETERS'
bpy.context.preferences.filepaths.save_version = 0
mm = .001
ZC, ZP = 368, 364
O = V((0,0,0))
X,Y,Z = (V(e) for e in ((1,0,0),(0,1,0),(0,0,1)))
F,B,R,L,U,D = (X,Z,-Y),(-X,Z,Y),(Y,Z,X),(-Y,Z,-X),(X,Y,Z),(X,-Y,-Z)
I = M.Identity(3)
def rot(v,deg):
    return M.Rotation(radians(deg),3, v)
def loc(f,u,v,w):
    return f[0]*u+f[1]*v+f[2]*w
def area(p):
    return sum(a[0]*b[1]-b[0]*a[1] for a,b in zip(p,p[1:]+p[:1]))*.5
def polar(t):
    return V((cos(t),sin(t)))
def directions(n):
    return [tau*i/n for i in range(n)]
def collection(name,base=None):
    c=bpy.data.collections.new(name)
    (base or scene.collection).children.link(c)
    return c
def group(name,par,base=None):
    global bag, parent
    bag=collection(name,base)
    parent=par
    return bag
def attach(name,dat,centre,mat=None,rotation=None):
    obj=bpy.data.objects.new(name,dat)
    bag.objects.link(obj)
    obj.parent=parent
    obj.location=(V(centre)-pivots.get(parent,O))*mm
    if rotation is not None:
        obj.rotation_euler=rotation.to_euler()
    if mat:
        dat.materials.append(mat)
    return obj
pivots={}
def control(name,pt,size,axis=None):
    q=attach(name,None,pt)
    pivots[q]=V(pt)
    q.empty_display_type='PLAIN_AXES'
    q.empty_display_size=size*mm
    if axis:
        q.lock_location=(True,)*3
        q.lock_rotation=tuple(a!=axis for a in 'XYZ')
        q.lock_scale=(True,)*3
    return q
rig=group("00    •    控制器    |    Rig",None)
root=control("SL12   |   整灯 · Scale",O,38)
parent=root
yaw=control("PAN   |   水平转动 · Z",(0,0,79),28,'Z')
parent=yaw
head=control("TILT   |   灯头俯仰 · X",(0,0,ZP),25,'X')
root['nominal_height_mm']=640
root['reference_scale']="1 mm / px · indicative only"
root['optical_axis']="-Y"
def mesh(name,verts,faces,mat,bevel=0,smooth=False,origin=None,rotation=None,segments=3):
    if origin is None:
        origin=V(tuple((min(k)+max(k))*.5 for k in zip(*verts)))
    else: origin=V(origin)
    m=bpy.data.meshes.new(name)
    m.from_pydata([tuple((V(p)-origin)*mm) for p in verts],[],faces)
    m.update()
    obj=attach(name,m,origin,mat,rotation)
    if smooth:
        m.polygons.foreach_set('use_smooth',[True]*len(faces))
        if smooth is not True: m.set_sharp_from_angle(angle=radians(smooth))
    if bevel:
        b=obj.modifiers.new("Fillet  |  %.2f mm"%bevel,'BEVEL')
        b.segments=segments
        b.width=mm*bevel
        b.limit_method='ANGLE'
        b.angle_limit=radians(27)
        b.harden_normals=True
        b.use_clamp_overlap=True
        if not smooth:
            w=obj.modifiers.new("Face weighted normals",'WEIGHTED_NORMAL')
            w.keep_sharp=True
    return obj
def bridge(faces,a,b,closed=True):
    n=max(len(a),len(b))
    if n==1: return
    for j in range(n if closed else n-1):
        k=(j+1)%n
        if len(a)==1: faces.append((a[0],b[k],b[j]))
        elif len(b)==1: faces.append((a[j],a[k],b[0]))
        else: faces.append((a[j],a[k],b[k],b[j]))
def ringmesh(name,loops,mat,smooth=32,loop=True,bevel=0,origin=None):
    fs=[]; vs=[]; ids=[]
    for row in loops:
        ids.append(list(range(len(vs),len(vs)+len(row))))
        vs.extend(row)
    for i in range(len(ids) if loop else len(ids)-1):
        bridge(fs,ids[i],ids[(i+1)%len(ids)])
    return mesh(name,vs,fs,mat,bevel,smooth,origin)
def turn(name,c,f,profile,mat,n=96,bevel=0,sm=32,phase=0):
    # Profile in (radius, axial distance), closed along the axis for solid hubs.
    c=V(c); a,b,d=f
    if area(profile)<0: profile=profile[::-1]
    rays=[a*cos(t+phase)+b*sin(t+phase) for t in directions(n)]
    rows=[[c+d*w+v*r for v in rays] if r else [c+d*w] for r,w in profile]
    return ringmesh(name,rows,mat,sm,True,bevel,c)
def cyl(name,c,f,r,h,mat,b=0,n=80):
    return turn(name,c,f,[(0,-h*.5),(r,-h*.5),(r,h*.5),(0,h*.5)],mat,n,b)
def washer(name,c,f,ri,ro,h,mat,b=0,n=96):
    return turn(name,c,f,[(ri,-h*.5),(ro,-h*.5),(ro,h*.5),(ri,h*.5)],mat,n,b)
def tor(name,c,f,r,tube,mat,n=96,q=10):
    return turn(name,c,f,[(r+tube*cos(u),tube*sin(u)) for u in directions(q)],mat,n,0,True)
def box(name,c,size,mat,b=0,rotation=None,segments=3):
    c=V(c)
    a,b1,d=[e*.5 for e in size]
    pts=[c+V((u,v,w)) for w in (-d,d) for u,v in ((-a,-b1),(a,-b1),(a,b1),(-a,b1))]
    return mesh(name,pts,[(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)],mat,b,False,c,rotation,segments)
def soften(poly,radius,steps=6,closed=True):
    pts=list(map(V,poly)); result=[]
    for i,v in enumerate(pts):
        if not closed and i in (0,len(pts)-1):
            result.append(v); continue
        r=radius if isinstance(radius,(int,float)) else radius[i]
        a=pts[i-1]-v; b=pts[(i+1)%len(pts)]-v
        u=a.normalized(); w=b.normalized(); ang=acos(max(-1,min(1,u.dot(w))))
        if not r or ang>pi-.001:
            result.append(v); continue
        k=min(.48*a.length,.48*b.length,r/math.tan(ang*.5))
        centre=v+(u+w).normalized()*(k/cos(ang*.5))
        ray=v+u*k-centre
        phi=atan2(ray.y,ray.x)
        arc=(pi-ang)*(1 if u.x*w.y-u.y*w.x<0 else -1)
        result.extend(centre+polar(phi+arc*j/steps)*ray.length for j in range(steps+1))
    return result
def rect(w,h,r=0,steps=8):
    return soften([(-w/2,-h/2),(w/2,-h/2),(w/2,h/2),(-w/2,h/2)],r,steps)
def prism(name,c,f,pts,h,mat,b=0):
    c=V(c)
    if area(pts)<0: pts=pts[::-1]
    n=len(pts)
    verts=[c+loc(f,a,v,w) for w in (-h/2,h/2) for a,v in pts]
    fs=[tuple(reversed(range(n))),tuple(range(n,2*n))]
    bridge(fs,list(range(n)),list(range(n,2*n)))
    return mesh(name,verts,fs,mat,b,36 if n>12 else False,c)
def pad(name,c,f,w,h,r,depth,mat,b=.5):
    return prism(name,c,f,rect(w,h,r),depth,mat,b)
def frame(name,c,f,w,h,r,t,depth,mat,b=.4):
    loops=[]
    for x,z in [(0,-1),(0,1),(t,1),(t,-1)]:
        loops.append([V(c)+loc(f,u,v,z*depth*.5) for u,v in rect(w-2*x,h-2*x,max(.1,r-x))])
    return ringmesh(name,loops,mat,35,True,b,c)
def sweep(name,lines,radius,mat,cyclic=False,res=3):
    cu=bpy.data.curves.new(name,'CURVE'); cu.dimensions='3D'
    cu.bevel_depth=radius*mm; cu.bevel_resolution=res; cu.resolution_u=1; cu.use_fill_caps=True
    ctr=V(tuple((min(d)+max(d))*.5 for d in zip(*(p for l in lines for p in l))))
    for line in lines:
        s=cu.splines.new("POLY")
        s.points.add(len(line)-1)
        s.points.foreach_set("co",[n for p in line for n in (*((V(p)-ctr)*mm),1.)])
        s.use_cyclic_u=cyclic
    return attach(name,cu,ctr,mat)
def pipe(name,pts,r,mat,closed=False,res=3):
    return sweep(name,[pts],r,mat,closed,res)
def cubic(ctrl,count=24):
    a,b,c,d=map(V,ctrl)
    return [a*(1-t)**3+3*b*t*(1-t)**2+3*c*t*t*(1-t)+d*t**3 for t in [i/count for i in range(count+1)]]
def fillet_bar(name,coords,r,t,depth,y,mat,b):
    line=soften(coords,r,12,False)
    vs=[];fs=[]
    for i,p in enumerate(line):
        tangent=(line[min(i+1,len(line)-1)]-line[max(i-1,0)]).normalized()
        n=V((-tangent.y,tangent.x))
        for sign,side in ((-1,-1),(-1,1),(1,1),(1,-1)):
            x,z=p+n*sign*t*.5
            vs.append((x,y+side*depth*.5,z))
        if i: bridge(fs,list(range(4*i-4,4*i)),list(range(4*i,4*i+4)))
    fs.extend([(3,2,1,0),tuple(range(len(vs)-4,len(vs)))])
    return mesh(name,vs,fs,mat,b,30)
def flutes(name,c,f,r,height,teeth,relief,mat):
    c=V(c)
    rows=[]
    for w,k in [(-height/2,0),(-height/2+.65,1),(height/2-.65,1),(height/2,0)]:
        row=[]
        for i in range(teeth):
            for shift,peak in [(0,0),(.18,1),(.57,1),(.79,0)]:
                a=tau*(i+shift)/teeth; rad=r+relief*peak*k
                row.append(c+loc(f,rad*cos(a),rad*sin(a),w))
        rows.append(row)
    return ringmesh(name,rows,mat,26,False,0,c)
def socket(name,c,f,r,mat):
    c=V(c); a=f[2]
    cyl(name+' · shoulder',c-a*r*.13,f,r*1.16,r*.29,black,.12,40)
    washer(name+' · seat',c+a*.1,f,r*.64,r,.52,mat,.09,48)
    # Hexagonal cavity with a real floor and a round external crown
    loops=[]
    for rad,d,ishex in [(1,-.15,0),(.97,.2,0),(.84,.39,0),(.45,.39,1),(.39,.32,1),(.39,.06,1)]:
        row=[]
        for i in range(48):
            t=i*tau/48; v=polar(t)
            if ishex: v=polar((i//8)*pi/3).lerp(polar((i//8+1)*pi/3),(i%8)/8)
            row.append(c+loc(f,v.x*r*rad,v.y*r*rad,d*r))
        loops.append(row)
    ringmesh(name+' · socket',loops,mat,28,False,0,c)
    turn(name+' · recess',c+a*(.075*r),f,[(0,-.07*r),(.4*r,-.07*r),(.4*r,.01*r),(0,.01*r)],black,6,0,False)

def finish(name,rgb,metal,rough,grain=0,coat=0):
    mat=bpy.data.materials.new(name)
    mat.use_nodes=True
    mat.diffuse_color=(*rgb,1)
    mat.metallic=metal; mat.roughness=rough
    tree=mat.node_tree; nodes=tree.nodes; link=tree.links.new
    bs=nodes.get("Principled BSDF")
    bs.inputs['Base Color'].default_value=(*rgb,1)
    bs.inputs['Metallic'].default_value=metal
    bs.inputs['Roughness'].default_value=rough
    bs.inputs['Coat Weight'].default_value=coat
    bs.inputs['Coat Roughness'].default_value=max(.09,rough*.79)
    if grain:
        tex=nodes.new("ShaderNodeTexCoord");tex.location=(-940,-70)
        noise=nodes.new('ShaderNodeTexNoise');noise.location=(-730,-65)
        noise.inputs["Scale"].default_value=2100 if grain>=.2 else 3500
        noise.inputs["Detail"].default_value=2.8
        noise.inputs["Roughness"].default_value=.66
        link(tex.outputs["Object"],noise.inputs['Vector'])
        bump=nodes.new("ShaderNodeBump");bump.location=(-300,-230)
        bump.inputs['Strength'].default_value=grain
        bump.inputs['Distance'].default_value=.000075
        spread=nodes.new("ShaderNodeMapRange");spread.location=(-340,130)
        spread.inputs["To Min"].default_value=rough-.085
        spread.inputs["To Max"].default_value=rough+.09
        link(noise.outputs["Fac"],spread.inputs[0])
        link(spread.outputs[0],bs.inputs['Roughness'])
        link(noise.outputs["Fac"],bump.inputs['Height'])
        link(bump.outputs[0],bs.inputs['Normal'])
    return mat
cast=finish("01   |   Fine powder • 枪灰烤漆",(.051,.055,.061),.57,.4,.23,.14)
hard=finish("02   |   Black anodized • 阳极铝",(.027,.03,.033),.72,.31,.095,.14)
edge=finish("03   |   Graphite satin • 缎面石墨",(.086,.092,.104),.76,.34,.14,.11)
rubber=finish("04   |   Grip TPE • 软胶",(.021,.023,.026),.03,.58,.24)
abs_m=finish("05   |   Switch nylon • 电控尼龙",(.046,.049,.052),.08,.41,.18,.18)
black=finish("06   |   Inner shadow • 黑化内衬",(.007,.008,.009),.25,.62,.12)
nickel=finish("07   |   Nickel • 暗镍",(.232,.237,.243),.87,.32,.11)
steel=finish("08   |   Steel • 车制不锈钢",(.52,.534,.54),.9,.23,.075,.1)
silver=finish("09   |   Reflector • 真空镀铝",(.815,.827,.843),.965,.137,0,.12)
rim=finish("10   |   Bright rolled edge • 卷边",(.72,.735,.749),.77,.235,.05)
led=finish("11   |   Phosphor • 黄色荧光粉",(.735,.64,.135),.075,.395,.08,.23)
ceramic=finish("12   |   LED ceramic • 陶瓷芯座",(.606,.587,.498),.17,.32,.065)
enamel=finish("13   |   Marking ink • 灰白",(.71,.728,.728),.08,.41)
wire=finish("14   |   Fine tinned copper • 编织外皮",(.388,.37,.338),.87,.32,.1)
smoke=finish("15   |   Optical black • 蓝黑镀膜",(.017,.036,.05),.43,.108,0,.75)
knurl=finish("16   |   Turned aluminium • 黑钛滚花",(.065,.07,.078),.72,.38,.11)
glass=finish("17   |   Low iron AR • 减反玻璃",(.835,.922,.965),.1,.065)
tree=glass.node_tree; nodes=tree.nodes; link=tree.links.new
bs=nodes.get("Principled BSDF")
bs.inputs["Transmission Weight"].default_value=.76
bs.inputs["IOR"].default_value=1.49
clear=nodes.new("ShaderNodeBsdfTransparent"); clear.location=(10,430)
mix=nodes.new('ShaderNodeMixShader');mix.location=(355,260)
nodes.get('Material Output').location=(620,260)
fr=nodes.new("ShaderNodeFresnel");fr.location=(-550,420);fr.inputs[0].default_value=1.48
remap=nodes.new("ShaderNodeMapRange");remap.location=(-320,480)
remap.inputs['To Min'].default_value=.072;remap.inputs['To Max'].default_value=.78
link(fr.outputs[0],remap.inputs[0]); link(remap.outputs[0],mix.inputs[0])
link(clear.outputs[0],mix.inputs[1]);link(bs.outputs[0],mix.inputs[2])
link(mix.outputs[0],nodes.get('Material Output').inputs['Surface'])
glass.diffuse_color=(.65,.8,.86,.12)
glass.surface_render_method='DITHERED'
sections=['housing.py','reflectors.py','stand.py','controls.py','rear.py','crown.py','studio.py']
for section in sections:
    src=here/section
    exec(compile(src.read_text(encoding='utf8'),str(src),'exec'),globals())
for script in [Path(__file__).name]+sections:
    txt=bpy.data.texts.new(script)
    txt.write((here/script).read_text(encoding='utf8'))
    txt.use_fake_user=True
if 'FINISHED' not in bpy.ops.wm.save_as_mainfile(filepath=str(dest),compress=True):
    raise RuntimeError("Blender could not write master")
