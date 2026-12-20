"""Centimetre Damask kit. Use the existing leaf/floret atlas convention, no edits to T5."""
from pathlib import Path
import os,sys,math,random,bpy
from mathutils import Vector as V
from math import sin,cos,tau,pi
from array import array
out=Path(sys.argv[-1])
bpy.ops.wm.read_factory_settings(use_empty=True)
scene=bpy.context.scene
scene.unit_settings.system='METRIC'
scene.unit_settings.scale_length=.01
Z=V((0,0,1));X=V((1,0,0))
rng=random.Random(6119)
rf=rng.uniform
mat=bpy.data.materials.new('M_BC2_Damask')
def az(t):return V((cos(t),sin(t),0.))
def axes(d):
    n=d.normalized()
    a=n.cross(Z if abs(n.z)<.91 else X).normalized()
    return a,n.cross(a),n
def begin(seed):
    global pts,faces,tags
    rng.seed(seed);pts=[];faces=[];tags=[]
def grid(rows,kind,tone=None):
    # UE flips V. Organ codes are integral and constant on each connected organ.
    if tone is None:tone=rf(.10,.88)
    m,n=len(rows),len(rows[0])
    base=len(pts)
    for row in rows:pts.extend(row)
    tile={0:(0,0),1:(1,0),2:(1,0),3:(1,1),4:(1,1),5:(0,0)}[kind]
    for i in range(m-1):
        for j in range(n-1):
            idx=base+n*i+j
            faces.append((idx,idx+1,idx+n+1,idx+n))
            for a,b in ((j,i),(j+1,i),(j+1,i+1),(j,i+1)):
                u=.012+.976*a/(n-1);v=.012+.976*b/(m-1)
                tags.append(((tile[0]+u)*.5,1-(tile[1]+v)*.5,tone,kind*.2))
def finish(key,position):
    name='SM_BC2_'+key
    me=bpy.data.meshes.new(name);me.from_pydata(pts,[],faces)
    for i,label in enumerate(('Atlas','PetalTone')):
        me.uv_layers.new(name=label).data.foreach_set('uv',array('f',(z for p in tags for z in p[2*i:2*i+2])))
    me.uv_layers.active_index=0;me.uv_layers[0].active_render=True
    me.polygons.foreach_set('use_smooth',[True]*len(faces))
    me.materials.append(mat);me.update()
    ob=bpy.data.objects.new(name,me);scene.collection.objects.link(ob)
    bpy.ops.object.select_all(action='DESELECT');ob.select_set(True);bpy.context.view_layer.objects.active=ob
    bpy.ops.export_scene.fbx(filepath=str(out/(name+'.fbx')),use_selection=True,apply_scale_options='FBX_SCALE_UNITS',mesh_smooth_type='FACE',use_triangles=True,bake_anim=False)
    ob.location=position
    print(name,len(faces)*2,'triangles')
def pipe(path,radii,kind=3,sides=6):
    tangent=None
    rows=[]
    for i,p in enumerate(path):
        d=(path[min(len(path)-1,i+1)]-path[max(0,i-1)]).normalized()
        a=axes(d)[0] if tangent is None else (tangent-d*tangent.dot(d)).normalized()
        tangent=a;b=d.cross(a)
        rows.append([p+(a*cos(tau*j/sides)+b*sin(tau*j/sides))*radii[i] for j in range(sides+1)])
    grid(rows,kind)
def leaf(p,d,size,width=.258,sepal=False):
    a,b,n=axes(d)
    roll=rf(-.61,.61);a=a*cos(roll)+b*sin(roll)
    up=a.cross(n).normalized()
    if up.z<0:up=-up
    count=8 if sepal else 16
    bend=rf(-.097,.097)
    rows=[]
    for j in range(count+1):
        t=j/count
        w=width*(.012+sin(pi*t)**.83)*(1.-.127*(j%2))
        q=p+size*(n*t+up*(.096*sin(pi*t)-.145*t*t)+a*bend*t*t)
        rows.append([q+size*w*(a*u+up*(.32*abs(u)-.13*u*u)) for u in (-1,-.48,0,.48,1)])
    grid(rows,5 if sepal else 0)
def spray(p,angle,size):
    d=(az(angle)+Z*rf(-.32,.56)).normalized()
    q=p+d*size
    pipe([p,q],[.18,.087],sides=4)
    leaf(q,d,size)
    for side in (-1,1):
        leaf(p.lerp(q,.56),.58*d+az(angle+side*1.46)+Z*.19,size*rf(.71,.91))
def blossom(p,normal,r,opening,hero):
    # Rolled guard petals open toward the rim. The inner rosette wraps upright.
    a,b,n=axes(normal)
    hue=rf(.18,.78)
    base=p-n*r*.10
    pipe([base-n*r*.08,p,p+n*r*.15,p+n*r*.27],[.07*r,.14*r,.23*r,.052*r],5,8)
    start=rf(0,tau)
    for j in range(5):
        an=j*tau/5+start
        leaf(p,(a*cos(an)+b*sin(an))*(.39+.52*opening)+n*(.60-.89*opening),.64*r,.155,True)
    whorls=[(6,1.,.42,.63),(6,.824,.66,.67),(5,.62,.82,.78),(4,.45,.87,.98),(4,.286,.94,1.22),(3,.147,.98,1.31)]
    if opening<.37:whorls=[(5,.98,.58,.78),(4,.70,.83,.96),(4,.43,.95,1.1),(3,.224,1.,1.32)]
    elif not hero:whorls=whorls[:4]+[whorls[5]]
    for layer,(count,radius,height,spread) in enumerate(whorls):
        phase=start+layer*2.39996+rf(-.23,.23)
        for j in range(count):
            an=phase+j*tau/count+rf(-.10,.10)
            rr=radius*rf(.915,1.09)
            lip=rf(.04,.17)*opening
            pitch=rf(.91,1.06)
            fold=rf(0,tau)
            asym=rf(-.075,.075)
            rows=[]
            across=12 if hero and layer<3 else 8
            along=8 if hero else 6
            for i in range(along+1):
                t=i/along
                row=[]
                for k in range(across+1):
                    u=2.*k/across-1.
                    # Each lamina curls behind its neighbour. Vary the scallop, notch and rolled rim.
                    scallop=.019*sin(8*u+fold)+.012*sin(15*u-fold)
                    edge=1-.18*abs(u)**3-.066*math.exp(-((u-asym)*7)**2)+asym*u+scallop
                    v=t*(1+(edge-1)*t*t)
                    angle=an+spread*u*(.37+.69*sin(t*2.07))+.40*t+.19*(1.-opening)*t
                    radial=a*cos(angle)+b*sin(angle)
                    belly=sin(pi*v*.81)
                    width=rr*(.062+(.27+.35*(1.-opening))*belly+(.66*opening)*v)
                    width*=1+.124*u-.108*u*u
                    width+=lip*(t**5)*(.51+.42*cos(4*u+fold))
                    rise=height*pitch*v+(.56*(1.-opening))*v*radius+.072*layer*(1.-v)
                    rise+=.095*u*t+.046*sin(u*3+fold)*t*t-.107*opening*radius*t**6
                    row.append(p+r*(radial*width+n*rise))
                rows.append(row)
            grid(rows,1,max(.035,min(.965,hue+rf(-.075,.075)+.047*(2-layer))))
    if opening>.68:
        for j in range(12 if hero else 8):
            d=a*cos(j*2.39996)+b*sin(j*2.39996)
            tip=p+r*(d*rf(.054,.137)+n*rf(.838,1.012))
            pipe([p+n*r*.49,tip-n*.23,tip,tip+n*.27],[.067,.066,.177,.036],4,4)
def bed(k):
    for j in range(8):
        a=j*2.39996+k*1.37
        h=rf(55,115) if j<5 else rf(42,76)
        d=az(a);w=rf(36,72)
        path=[d*(6+w*t**1.66)+Z*(h*(t+.16*sin(t*pi))-5)+az(a+pi/2)*6*sin(6*t) for t in [i/9 for i in range(10)]]
        pipe(path,[1.12-.89*i/9 for i in range(10)])
        for i in range(2,10):
            spray(path[i],a+(-1)**i*1.23,rf(10.,16.3))
            if i in (4,7):
                side=az(a+(-1)**i*1.12)
                q=path[i]+side*rf(15,27)+Z*rf(11,24)
                pipe([path[i],q],[.44,.17])
                spray(path[i].lerp(q,.45),a+1.86,rf(10,14))
                if i==7 or j%2==0:
                    blossom(q,side+Z*.97,rf(4.5,7.8),rf(.14,.40) if i==4 else rf(.51,.88),False)
        blossom(path[-1],d+Z*rf(.49,1.6),rf(7.1,10.15),rf(.75,1.),j<5)
def swag(k):
    # The attachment and local -X display direction match the R1 column capitals.
    for j in range(5):
        y=(j-2)*25+rf(-6,6);drop=rf(43,106)
        path=[]
        for i in range(10):
            t=i/9
            q=V((4.-33*sin(2.29*t)-8*t,y+10*cos(6*t+j*1.7+k),30.-drop*t+16*sin(t*pi)))
            path.append(q)
            if i>0:spray(q,pi+(-1)**i*1.12,rf(9,16))
        pipe(path,[1.01-.84*i/9 for i in range(10)])
        for i in [2,4,7 if (j+k)%2 else 6]:
            q=path[i]+V((-rf(8,18),rf(-10,10),rf(-7,6)))
            pipe([path[i],q],[.36,.17])
            opening=rf(.15,.43) if i>=6 and (j+k)%3 else rf(.69,1.)
            blossom(q,V((-1.,rf(-.88,.88),rf(-.64,.49))),rf(4.4,6.3) if opening<.5 else rf(7.7,11.2),opening,i<=4)
for i in range(3):
    begin(72349+i);bed(i);finish('Briar%d'%i,(235*i,0,0))
for i in range(2):
    begin(81295+i);swag(i);finish('Crown%d'%i,(245*i,290,110))
begin(43276)
for j in range(28):
    ang=rf(0,tau);a=az(ang);b=a.cross(Z);r=rf(2.,5.3)
    p=V((rf(-26,26),rf(-65,65),rf(.13,.29)))
    rows=[]
    for i in range(7):
        t=i/6
        rows.append([p+r*(a*t*(1-.23*abs(u)**3-.05*cos(4*u)*t)+b*u*(.01+.59*sin(t*2.45)**.74)+Z*(.09*u*u*t+.043*sin(t*pi))) for u in [n/4 for n in range(-4,5)]])
    grid(rows,2)
finish('Petals',(505,294,0))
bpy.ops.wm.save_as_mainfile(filepath=str(out/'Damask.blend'))
