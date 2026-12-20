"""T5 fixed footing, centimetres. Slot 0 is cut stone; slot 1 contains the cast race, bedding and chips."""
import bpy,sys,random,math
from pathlib import Path
from math import pi,sin,cos,tau,exp
from mathutils import Vector
out=Path(sys.argv[-1])
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.scene.unit_settings.system='METRIC'
bpy.context.scene.unit_settings.scale_length=.01
rng=random.Random(25316)
pos,faces,coords,slots=[],[],[],[]
def at(r,a,z):return (r*cos(a),r*sin(a),z)
def point(p):pos.append(p);return len(pos)-1
def face(indices,uv,slot=1):
    faces.append(indices);coords.extend((u,1-v) for u,v in uv);slots.append(slot)
def strip(row,nxt):
    for (a,ua),(b,ub),(c,uc),(d,ud) in zip(row,row[1:],nxt[1:],nxt):
        face([a,b,c,d],[ua,ub,uc,ud])
# Profile travels from bore to outer lip. A single draw also holds the recessed mortar and outer chips.
# Integer V selects dark joint, patinated bronze, rubbed edge or mineral grit.
def turned(profile,n=192,period=124):
    points=[[point(at(r,tau*j/n,z)) for r,z,_,_ in profile] for j in range(n)]
    for j,row in enumerate(points):
        nxt=points[(j+1)%n]
        for i,(r,z,kind,v) in enumerate(profile[:-1]):
            w=profile[i+1][3]
            if abs(v-w)<.0001:w+=.04
            a=tau*profile[-1][0]/period/n
            face([row[i],row[i+1],nxt[i+1],nxt[i]],[(j*a,kind+v),(j*a,kind+w),((j+1)*a,kind+w),((j+1)*a,kind+v)])
turned([(45,-2,0,.06),(45,1.32,0,.22),(50.2,1.32,0,.78),(51.30,.98,0,.15),
        (51.40,2.92,1,.32),(51.65,3.61,2,.17),(51.98,3.82,2,.32),(52.47,3.81,1,.50),
        (52.60,3.55,0,.74),(52.79,3.50,1,.52),(52.97,3.78,2,.28),(53.38,3.80,1,.16),
        (53.87,3.46,1,.48),(54.20,2.68,0,.79),(54.61,2.15,0,.20),
        (55.12,2.1,1,.33),(55.42,2.84,2,.19),(55.79,3.02,1,.42),
        (56.25,2.68,0,.72),(56.5,.64,0,.30),(58.4,.45,0,.77),(58.4,-1,0,.88)])
turned([(56,-1,0,.02),(56,.33,0,.18),(76,.27,0,.68),(80,.21,0,.52),(82.25,.11,0,.87),(82.6,-1,0,.95)])
# Each sector has its own UV unit square. Chipping deforms the same vertices that delimit the atlas cell.
count=16
cuts=[k*tau/count+rng.uniform(-.012,.012) for k in range(count)]
cuts.append(cuts[0]+tau)
for k in range(count):
    a,b=cuts[k],cuts[k+1]
    us=[0,.016,.04,.085]+[j/16 for j in range(2,15)]+[.915,.96,.984,1.]
    vs=[0,.022,.054,.106,.21,.34,.5,.65,.77,.85,.915,.964,1.]
    roll=rng.uniform(-.13,.13)
    scars=[(rng.choice([0,1]),rng.random(),rng.uniform(.045,.125),rng.uniform(.21,.76)) for _ in range(4)]
    top=[]
    for i,u in enumerate(us):
        line=[]
        for j,v in enumerate(vs):
            bite=sum(weight*exp(-((u-side)**2+(v-place)**2)/width**2) for side,place,width,weight in scars)
            chip=(.18+.63*max(0.,sin(k*24.+u*21.))*max(0.,cos(39.*u+3.)))*v**9
            r=56.88+24.70*v - chip + .19*sin(k*13.5+u*9.)*v**4 +rng.uniform(-.07,.07)
            end=min(u,1-u)
            gap=.21+.28*bite+.045*sin(v*21+k)
            ang=a+(b-a)*u+gap*(1.-2.*u)/r
            z=2.64+roll-.64*v-.86*v**7-.53*(1-v)**13-.72*exp(-end*50)-bite-.54*chip
            z+=.072*sin(11*u+6*v+k)+rng.uniform(-.041,.041)
            line.append((point(at(r,ang,max(.29,z))),(k%4+.016+.968*u,k//4+.016+.968*v)))
        top.append(line)
    for row,nxt in zip(top,top[1:]):
        for (i,p),(j,q),(l,s),(m,t) in zip(row,row[1:],nxt[1:],nxt):
            face((i,j,l,m),(p,q,s,t),0)
    # Continuous bevel returns into the mortar, no exposed bright vertical rim.
    for path in [top[0],top[-1][::-1],[r[-1] for r in top],[r[0] for r in top[::-1]]]:
        last=None
        for n,(i,_) in enumerate(path):
            x,y,z=pos[i];d=point((x,y,-.9))
            if last:
                j,p=last
                face([j,p,d,i],[((n-1)*.04,.26),((n-1)*.04,.76),(n*.04,.76),(n*.04,.26)])
            last=i,d
def boss(x,y,r,base,h,kind):
    loops=[]
    for radius,z,v in [(r,-.5,.84),(r,base,.68),(.80*r,base+h*.57,.32),(.46*r,base+h,.18)]:
        loops.append([point((x+radius*cos(j*tau/12),y+radius*sin(j*tau/12),z)) for j in range(12)])
    for n,(row,nxt) in enumerate(zip(loops,loops[1:])):
        for j in range(12):
            l=(j+1)%12;v=kind+.12+.23*n
            face([row[j],row[l],nxt[l],nxt[j]],[(j*.03,v),((j+1)*.03,v),((j+1)*.03,v+.2),(j*.03,v+.2)])
    face(loops[-1],[(.5+.1*cos(j*tau/12),kind+.5+.1*sin(j*tau/12)) for j in range(12)])
# Planted lancet fittings with a ridge and a round fastener. Flat machined bars are omitted.
for k in range(count):
    a=(cuts[k]+cuts[k+1])*.5
    boss(59.6*cos(a),59.6*sin(a),.99,2.78,.40,1)
    if k%2:continue
    for off,length,width in [(0.,11.3,1.52),(-.048,6.8,.87),(.048,6.8,.87)]:
        previous=None
        for j in range(13):
            t=j/12
            r=60.8+t*length
            half=(.07+sin(pi*t)**.88)*width
            row=[]
            for m,z in enumerate([-.48,2.88-.53*t,3.27-.56*t,2.88-.53*t,-.48]):
                side=(-1,-1,0,1,1)[m]
                row.append((point(at(r,a+off*(.4+t)+side*half/r,z)),(t*.36+k,.10+m*.20+1)))
            if previous:
                strip(row,previous)
            previous=row
# Low earth fillet and fractured aggregate. Predominantly dark to avoid white flecks at grazing angles.
for i in range(154):
    a=rng.choice([.2,1.37,2.45,3.2,4.94,5.88])+rng.gauss(0,.19)
    r=81.8+abs(rng.gauss(0,3.25))
    x,y,_=at(r,a,0);sz=rng.uniform(.25,1.59);N=rng.randint(5,7)
    low=[];high=[];tc=[]
    for j in range(N):
        phi=tau*j/N
        dx=cos(phi)*sz*rng.uniform(.7,1.4);dy=sin(phi)*sz*rng.uniform(.6,1.)
        low.append(point((x+dx,y+dy,-.31)))
        high.append(point((x+dx*.71,y+dy*.73,sz*rng.uniform(.15,.46))))
        tc.append((.5+dx*.083,3.5+dy*.084))
    for j in range(N):
        face([low[j-1],low[j],high[j],high[j-1]],[(.2,3.1),(.25,3.1),(.25,3.27),(.2,3.27)])
    face(high,tc)
mesh=bpy.data.meshes.new('SM_WG_SocketV32')
mesh.from_pydata(pos,[],faces)
uv=mesh.uv_layers.new(name='RadialLock')
for l,p in zip(uv.data,coords):l.uv=p
for name in ('M_WG_RadialFlags','M_WG_ThrustRace'):mesh.materials.append(bpy.data.materials.new(name))
for f,k in zip(mesh.polygons,slots):f.material_index=k
mesh.update()
ob=bpy.data.objects.new(mesh.name,mesh)
bpy.context.collection.objects.link(ob)
ob.select_set(True)
bpy.context.view_layer.objects.active=ob
bpy.ops.wm.save_as_mainfile(filepath=str(out/'SocketV32.blend'))
bpy.ops.export_scene.fbx(filepath=str(out/(ob.name+'.fbx')),use_selection=True,apply_scale_options='FBX_SCALE_UNITS',
                        use_triangles=True,mesh_smooth_type='FACE',bake_anim=False)
