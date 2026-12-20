"""Blender 5.1, centimetres. Analytic petal curls, leaf creases, corolla bells and arch canes."""
import bpy,sys,random,math
from math import sin,cos,tau,pi,exp
from mathutils import Vector as V
from pathlib import Path
out=Path(sys.argv[-1])
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.scene.unit_settings.system='METRIC'
bpy.context.scene.unit_settings.scale_length=.01
Z=V((0,0,1));X=V((1,0,0))
rnd=random.Random(3418)
rf=rnd.uniform
mat=bpy.data.materials.new('M_WG3_Flora')
def az(a):return V((cos(a),sin(a),0))
def axes(n):
    n=n.normalized()
    a=n.cross(Z if abs(n.z)<.88 else X).normalized()
    return a,n.cross(a),n
def reset():
    global verts,faces,uvs
    verts=[];faces=[];uvs=[]
def patch(rows,typ):
    # Store UVs and a separate per-organ tone/age control, identical for every loop on the organ.
    offset=len(verts)
    m=len(rows);n=len(rows[0])
    shade=rf(.08,.96)
    for row in rows:verts.extend(row)
    for i in range(m-1):
        for j in range(n-1):
            idx=offset+i*n+j
            faces.append([idx,idx+1,idx+n+1,idx+n])
            for a,b in [(j,i),(j+1,i),(j+1,i+1),(j,i+1)]:
                u=.01+.98*a/(n-1);v=.01+.98*b/(m-1)
                if typ==5:uvs.append((u,1-v,shade,0))
                else:uvs.append((((typ%2)+u)*.5,1-((typ//2)+v)*.5,shade,typ*.2))
def finish(name,location):
    from array import array
    me=bpy.data.meshes.new('SM_WG3_'+name)
    me.from_pydata(verts,[],faces)
    for i,layer in enumerate(['Atlas','Tone']):
        q=me.uv_layers.new(name=layer)
        q.data.foreach_set('uv',array('f',(k for a in uvs for k in a[2*i:2*i+2])))
    me.uv_layers.active_index=0
    me.uv_layers[0].active_render=True
    me.polygons.foreach_set('use_smooth',[True]*len(faces))
    me.materials.append(mat)
    me.update()
    ob=bpy.data.objects.new(me.name,me);bpy.context.collection.objects.link(ob)
    bpy.ops.object.select_all(action='DESELECT')
    ob.select_set(True);bpy.context.view_layer.objects.active=ob
    bpy.ops.export_scene.fbx(filepath=str(out/(ob.name+'.fbx')),use_selection=True,apply_scale_options='FBX_SCALE_UNITS',mesh_smooth_type='FACE',use_triangles=True,bake_anim=False)
    ob.location=location
    print(name,len(faces)*2,flush=True)
def tube(path,r0,r1,sides=5,kind=3):
    a,b,n=axes(path[-1]-path[0])
    rings=[]
    for j,p in enumerate(path):
        r=r0+(r1-r0)*j/(len(path)-1)
        rings.append([p+r*(a*cos(i*tau/sides)+b*sin(i*tau/sides)) for i in range(sides+1)])
    patch(rings,kind)
def leaf(p,d,size,w=.28,curve=.20):
    n=d.normalized()
    a=n.cross(Z)
    if a.length<.01:a=X
    a=a.normalized()
    up=a.cross(n).normalized()
    roll=rf(-.54,.54)
    a=a*cos(roll)+up*sin(roll)
    up=a.cross(n).normalized()
    path=[]
    for j in range(9):
        t=j/8
        hw=w*(.014+sin(t*pi)**.72)*(.89 if j%2 else 1.)
        center=p+size*(n*t+up*(curve*sin(t*pi)-.18*t*t))
        path.append([center+size*(a*hw*i+up*(abs(i)*hw*.29)) for i in [-1,0,1]])
    patch(path,0)
def sprig(p,ang,s):
    d=(az(ang)+Z*rf(-.42,.7)).normalized()
    end=p+d*s*.85
    tube([p,end],.21,.10,4)
    leaf(end,d,s)
    for sign in [-1,1]:
        leaf(p.lerp(end,.58),d*.51+az(ang+sign*1.45)+Z*rf(-.26,.28),s*.88)
def petal(p,n,a,b,r,cup,span,tone=1):
    rows=[]
    for i in range(6):
        t=i/5;hw=span*(.04+sin(pi*t*.785)**.68)
        row=[]
        for j in range(7):
            v=j/3-1
            radial=t*(1-.19*abs(v)**3-.036*cos(pi*v)*t)
            rise=cup*t+.18*(v*v)*t-.22*sin(pi*t)+.045*sin(v*6)*t*t
            row.append(p+r*(a*radial+b*v*hw+n*rise))
        rows.append(row)
    patch(rows,tone)
def rose(p,n,r,small=False):
    a,b,n=axes(n)
    for j in range(5):
        theta=j*tau/5
        leaf(p-n*r*.13,(a*cos(theta)+b*sin(theta))*.81-n*.5,r*.72,.18,.09)
    for layer,(count,rr,cup) in enumerate([(6,1,.34),(5,.69,.67),(4,.40,1.03)][:2 if small else 3]):
        for j in range(count):
            theta=j*tau/count+layer*.56+rf(-.12,.12)
            d=a*cos(theta)+b*sin(theta)
            petal(p+d*r*.066+n*layer*.061*r,n,d,n.cross(d),r*rr*rf(.92,1.06),cup+rf(-.1,.1),.63)
    for j in range(10):
        d=a*cos(j*2.4)+b*sin(j*2.4)
        tube([p+n*.20*r,p+d*r*rf(.10,.20)+n*r*rf(.43,.57)],r*.059,r*.036,4,4)
def bush(seed):
    for j in range(9):
        angle=2.399*j+seed
        h=rf(53,116) if j<6 else rf(37,68)
        d=az(angle)
        reach=rf(33,77)
        start=az(angle)*rf(1,11)-Z*6
        path=[start+d*reach*(t**1.5)+Z*h*(t+.17*sin(t*pi)) +az(angle+1.56)*sin(t*6)*5 for t in [i/8 for i in range(9)]]
        tube(path,1.23,.26,6)
        for i in range(2,9):
            sprig(path[i],angle+(-1)**i*1.38,rf(11,19))
            if i in (4,6,7):
                side=az(angle+(-1)**(i//2)*1.12)
                tip=path[i]+side*rf(12,24)+Z*rf(10,23)
                tube([path[i],tip],.44,.18)
                sprig(path[i].lerp(tip,.53),angle+1.7,rf(10,14))
                if i==6 or (i==7 and j%2==0):
                    rose(tip,side+Z*rf(.6,1.3),rf(5.7,8.7),True)
        rose(path[-1],d*.86+Z*rf(.46,1.35),rf(8.,11.3))
def spike(base,h,ang):
    d=az(ang);side=az(ang+pi/2)
    def pt(t):return base+Z*(h*t)+d*(.107*h*t*t)+side*(4*sin(t*4.))
    tube([pt(i/14) for i in range(15)],1.13,.25,7)
    for j in range(15):
        t=.044+j*.039
        leaf(pt(t),az(j*2.399+ang)+Z*(t+.49),rf(29,42)*(1-.98*t),.204,.163)
    for j in range(23):
        t=.39+j*.0272
        theta=ang+2.399*j
        orient=az(theta)
        size=rf(.87,1.14)*(1.3-.81*t)
        origin=pt(t)
        start=origin+(orient*6.4+Z*4.)*size
        tube([origin,start],.43,.23)
        leaf(start,orient*.74+Z,6*size,.25,.11)
        a,b,n=axes(orient*.93+Z*(-.62 if j<16 else (j-15)*.32-.52))
        rows=[]
        for i in range(8):
            f=i/7
            radius=(.72+4.85*sin(f*1.75)**.73+.65*f**6)*size
            if j>18:radius*=.72-.49*f**4
            row=[]
            for k in range(13):
                th=tau*k/12
                lobe=cos(th*5)
                axis=12.7*size*(f+.045*lobe*f**4-.18*sin(th)*f**4)
                row.append(start+(a*cos(th)+b*sin(th))*radius*(1+.064*lobe)+n*axis+Z*size*sin(pi*f)*1.65)
            rows.append(row)
        patch(rows,2)
def runner(arch):
    # Source coordinates X point into the wall. Trailing flowers grow on the exposed -X face.
    for j in range(6 if not arch else 4):
        width=142 if not arch else 108
        y=width*(j/(5 if not arch else 3)-.5)
        h=rf(164,369) if not arch else rf(35,98)
        steps=max(6,int(h/13))
        path=[]
        for i in range(steps+1):
            t=i/steps
            p=V((9-46*(1-exp(-t*11))+5*sin(t*9+j),y+12*sin(t*7+j),-h*t+6))
            if arch:p=V((-6-29*sin(t*2.4),y+10*cos(6*t+j),-h*t+39))
            path.append(p)
            if i>0:
                sprig(p,pi+(-1)**i*1.13,rf(11,18))
                if i%3==1:
                    sprig(p,pi-1.35,rf(10,17))
                if (arch and i in (1,2,4)) or (not arch and i%7==3):
                    tip=p+V((-11,rf(-9,9),rf(-5,5)))
                    tube([p,tip],.41,.18)
                    rose(tip,V((-1,rf(-.65,.65),rf(-.65,.5))),rf(6,10.7),not arch)
        tube(path,1.2,.21,6)
for k in range(3):
    reset();bush(.8+k*1.17);finish('Briar'+str(k),(k*240,0,0))
    reset()
    for j in range(3):spike(az(j*tau/3)*rf(14,29)-Z*5,rf(117,194),j*2.4+k)
    finish('Spire'+str(k),(k*240,285,0))
for k in range(2):
    reset();runner(False);finish('Trail'+str(k),(k*223,622,425))
reset();runner(True);finish('Crown',(524,622,190))
reset()
for j in range(30):
    theta=rf(0,tau);d=az(theta);q=Z.cross(d)
    p=V((rf(-29,29),rf(-62,62),rf(.23,.45)))
    size=rf(2.1,5.4)
    patch([[p+size*(d*f+q*u*(.015+.51*sin(f*pi*.81))+Z*(.03*f+.18*u*u*f)) for u in (-1,-.5,0,.5,1)] for f in (0.,.3,.69,.93,1.)],1)
finish('Petals',(103,430,0))
# Closed bounds for local volumetric integration. The material is one-sided.
reset()
for z in (-32.,41.):
    for x,y in [(-1.,-32.),(143.,-32.),(143.,32.),(-1.,32.)]:
        verts.append((x,y,z))
for q in [(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]:
    faces.append(q)
    uvs.extend([(0,0,0,0),(1,0,1,0),(1,1,1,1),(0,1,0,1)])
finish('Breath',(0,820,185))
bpy.ops.wm.save_as_mainfile(filepath=str(out/'WhisperGarden.blend'))
