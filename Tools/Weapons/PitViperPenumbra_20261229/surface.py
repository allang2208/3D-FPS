"""DEB-01. Closed ornamental surface meshes in the project's existing prop space.
Loops are authored twice, with separate sampling for sculpture and game artwork.
"""
from math import pi, sin, cos
from mathutils import Vector
from mathutils.geometry import delaunay_2d_cdt
import bpy, bmesh, math

def rect(u,v,w,h,r,n,angle=0):
    p=[]
    for j,(a,b) in enumerate(((1,1),(-1,1),(-1,-1),(1,-1))):
        for k in range(n+1):
            q=(j+k/n)*pi/2
            x=a*(w/2-r)+r*cos(q);y=b*(h/2-r)+r*sin(q)
            p.append((u+x*cos(angle)-y*sin(angle),v+x*sin(angle)+y*cos(angle)))
    return p

def circle(x,y,r,n):
    return [(x+r*cos(i*2*pi/n),y+r*sin(i*2*pi/n)) for i in range(n)]

def inside(u,v,path):
    return sum((b>v)!=(d>v) and u<(c-a)*(v-b)/(d-b)+a for (a,b),(c,d) in zip(path,path[1:]+path[:1]))%2

def corner(path,r,n):
    out=[]
    for i,q in enumerate(path):
        p=Vector(q);a=Vector(path[i-1])-p;b=Vector(path[(i+1)%len(path)])-p
        t=min(a.length*.38,b.length*.38,r)
        a.normalize();b.normalize()
        for j in range(n+1):
            z=j/n
            out.append(tuple(p+t*(a*(1-z)**2+b*z*z)))
    return out

def dim(path,center,k,l=None):
    x,y=center
    return [(x+(u-x)*k,y+(v-y)*(l if l!=None else k)) for u,v in path]

class Sculpt:
    def __init__(self):
        self.v=[];self.faces=[];self.m=[];self.idx={}
    def vert(self,p):
        key=tuple(round(x,5) for x in p)
        if key not in self.idx:self.idx[key]=len(self.v);self.v.append(p)
        return self.idx[key]
    def row(self,pts):
        return [self.vert(tuple(q)) for q in pts]
    def face(self,ids,mat):
        ids=list(dict.fromkeys(ids))
        if len(ids)>2:self.faces.append(ids);self.m.append(mat)
    def join(self,a,b,m):
        for i in range(len(a)):self.face([a[i-1],a[i],b[i],b[i-1]],m)
    def plane(self,border,fields,fn,m):
        # Triangulate only the flat *surround*. All recesses have their own walls and floor.
        loops=[border]+[lst[0][0] for lst in fields]
        v=[];e=[]
        for loop in loops:
            k=len(v);v.extend(Vector(x) for x in loop)
            e.extend((k+i,k+(i+1)%len(loop)) for i in range(len(loop)))
        verts,_,tris,*_=delaunay_2d_cdt(v,e,[],1,1e-6)
        ix=self.row([fn(u,w,0.) for u,w in verts])
        for tri in tris:
            p=sum((verts[i] for i in tri),Vector((0,0)))/len(tri)
            if inside(*p,border) and not any(inside(*p,k) for k in loops[1:]):
                self.face([ix[i] for i in tri],m)
        for rows in fields:
            prev=None
            for contour,t,material in rows:
                ids=self.row([fn(u,w,t) for u,w in contour])
                if prev:self.join(prev,ids,material)
                prev=ids
            self.face(ids,rows[-1][-1])
    def make(self,name,col,tag,slot=0,edge=0):
        mesh=bpy.data.meshes.new(name)
        mesh.from_pydata(self.v,[],self.faces)
        mats=list(dict.fromkeys(self.m))
        for m in mats:mesh.materials.append(m)
        for f,m in zip(mesh.polygons,self.m):f.material_index=mats.index(m)
        bm=bmesh.new();bm.from_mesh(mesh)
        bmesh.ops.remove_doubles(bm,verts=list(bm.verts),dist=.00004)
        bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
        if bm.calc_volume(signed=True)<0:bmesh.ops.reverse_faces(bm,faces=list(bm.faces))
        bm.to_mesh(mesh);bm.free();mesh.update()
        mesh.set_sharp_from_angle(angle=.49)
        for f in mesh.polygons:f.use_smooth=True
        ob=bpy.data.objects.new(name,mesh);col.objects.link(ob)
        ob['joint']=tag;ob['section']=slot
        if edge:
            be=ob.modifiers.new('Micro edge','BEVEL')
            be.width=edge;be.segments=3 if high else 1;be.angle_limit=.58;be.harden_normals=True
        ob.modifiers.new('Face weighting','WEIGHTED_NORMAL').keep_sharp=True
        return ob

def wrap():
    # Closed nose, faceted shoulders, and two matched blind pockets on each cheek.
    sh=Sculpt()
    shape=[(-10.55,12.61),(10.55,12.61),(11.54,13.94),(11.64,14.22),(11.64,17.53),
           (11.64,31.8),(11.54,32.13),(9.30,35.44),(7.18,36.88),(-7.18,36.88),
           (-9.30,35.44),(-11.54,32.13),(-11.64,31.8),(-11.64,17.53),(-11.64,14.22),(-11.54,13.94)]
    def at(y,x,z):
        return (x,y+max(0.,17.53-z)*max(0.,(-y-163.)/11.4)*.697,z)
    near=-174.4;far=-148.48
    rows=[sh.row([at(y,x,z) for x,z in shape]) for y in (near,far)]
    a,b=rows
    for j in range(len(a)):
        if j not in (4,8,12):
            k=(j+1)%len(a);sh.face([a[j],a[k],b[k],b[j]],pure)
    sh.face(b,brushed)
    sh.face(a[13:]+a[:5],pure)
    inset=[]
    for r,t,m in [(7.98,0,pure),(7.67,.25,tin),(7.56,.37,brushed),(7.54,1.59,anthra),(7.21,1.84,shadow)]:
        inset.append((circle(0,26,r,N),t,m))
    sh.plane(shape[4:14],[inset],lambda x,z,t:(x,near+t,z),pure)
    for s in (1,-1):
        slots=[]
        for u in (-163.21,-157.22):
            slots.append([(rect(u,24.45,3.68-d,10.45-d,(3.47-d)*.5,Q,.407),t,m)
                          for d,t,m in [(0,0,pure),(.15,.04,tin),(.48,.21,alloy),(.74,.31,brushed),
                                        (.8,1.31,anthra),(1.22,1.52,shadow)]])
        sh.plane([(near,17.53),(far,17.53),(far,31.8),(near,31.8)],slots,lambda y,z,t:(s*(11.64-t),y,z),pure)
    top=[]
    for s in (1,-1):
        top.append([(rect(s*3.395,-162.35,4.3-d,12.2-d,1.24-d*.40,Q),t,m)
                    for d,t,m in [(0,0,pure),(.29,.16,tin),(.58,.22,brushed),(.65,.85,anthra),(.99,1.04,shadow)]])
    sh.plane([(-7.18,near),(7.18,near),(7.18,far),(-7.18,far)],top,lambda x,y,t:(x,y,36.88-t),pure)
    sh.make('DEB / Enclosed nose',shell,'WPN_Barrel')
    # Replaceable decorative centre. Behind it the moulded face stays closed.
    jewel=Sculpt()
    for i,(r,t,m) in enumerate([(7.35,1.75,shadow),(7.45,.055,brushed),(7.34,-.14,alloy),
                                   (6.94,-.14,brushed),(6.81,.02,alloy),(6.64,.03,anthra),
                                   (6.58,-.06,brushed),(6.39,-.06,tin),(6.28,.095,brushed),
                                   (6.22,.33,anthra),(5.97,.61,brushed),(5.74,1.31,cavity)]):
        ids=jewel.row([(x,near+t,z) for x,z in circle(0,26,r,N)])
        if i:jewel.join(prev,ids,m)
        else:jewel.face(ids,m)
        prev=ids
    jewel.face(ids,cavity)
    jewel.make('DEB / Inlaid graphite face',shell,'WPN_Barrel',1)
    # Thin closed return in the moving artwork's shadow. Prevent a view through the seam.
    for label,y0,y1,w,z0,z1,ma in [('Dark return',-148.66,-105,9.47,15,34.2,anthra),
                                    ('Seam',-148.55,-148.1,11.29,12.79,36.52,brushed)]:
        ring=Sculpt()
        path=[(-w+.9,z0),(w-.9,z0),(w,z0+.94),(w,z1-4.9),(w-4.32,z1),(-w+4.32,z1),(-w,z1-4.9),(-w,z0+.94)]
        a,b=[ring.row([(x,y,z) for x,z in path]) for y in (y0,y1)]
        ring.face(a,ma);ring.join(a,b,ma);ring.face(b,ma)
        ring.make('DEB / '+label,shell,'WPN_Barrel',edge=.04)
def upper():
    # Rake stations remain strictly ordered even at the top bevel and the rear heel.
    sh=Sculpt()
    section=[(-10.73,12.61),(10.73,12.61),(11.64,13.27),(11.64,15.02),(11.64,30.88),
             (11.64,32.0),(9.29,35.44),(7.16,36.875),(-7.16,36.875),(-9.29,35.44),
             (-11.64,32.),(-11.64,30.88),(-11.64,15.02),(-11.64,13.27)]
    rows=[(-148.23,0,0)]
    detail=[(-1.74,0),(-1.57,.064),(-1.22,.59),(-1.04,.68),(.21,.68),(.48,.612),(1.31,.061),(1.49,0)]
    if not high:detail=[(-1.74,0),(-1.21,.68),(.35,.68),(1.49,0)]
    for a in [-136.8+6.38*i for i in range(10)]+[6.1,12.08,18.06]:
        rows.extend((a+offset,r,1) for offset,r in detail)
    rows.extend([(28.,0,0),(55.21,0,0),(59.48,0,0)])
    for j,(y,d,tilt) in enumerate(rows):
        def pt(x,z):
            k=0. if abs(x)<10.9 or z>32.01 else .77 if z<14. else 1.
            t=y-min(z-12.61,19.4)*.455*tilt
            if y>59:t-=3.76*min(1.,max(0.,z-15.)/20.)
            return (x-math.copysign(d*k,x),t,z)
        ids=sh.row([pt(*p) for p in section])
        if not j:sh.face(ids,ivory)
        else:sh.join(prev,ids,ivory)
        prev=ids
    sh.face(ids,ivory)
    sh.make('DEB / Continuous white slide',shell,'WPN_Slide',edge=.078)
    # Fibre housing seats across the seam with a tapered low-profile black shoe.
    shoe=Sculpt()
    for i,(z,w,y0,y1) in enumerate([(36.73,2.13,-150.88,-127.96),(37.023,2.13,-150.79,-127.96),
                                   (37.21,1.73,-150.39,-128.28),(37.36,1.64,-149.93,-128.39)]):
        ids=shoe.row([(x,y,z) for x,y in rect(0,(y0+y1)/2,w*2,y1-y0,.93,Q)])
        if i:shoe.join(prev,ids,[shadow,shadow,brushed,anthra][i])
        else:shoe.face(ids,shadow)
        prev=ids
    shoe.face(ids,anthra)
    shoe.make('DEB / Front marker foot',shell,'WPN_Barrel')

def optic(s):
    # Black-nickel picture frame. Its lens sits below the silver inner lip.
    path=corner([(17.85,31.53),(49.83,31.53),(51.29,30.15),(51.29,20.72),
                 (48.05,20.72),(45.27,16.52),(25.45,16.52),(23.78,17.28)],1.14,Q)
    sh=Sculpt()
    for i,(z,u,v,ma) in enumerate([(11.32,1,1,shadow),(11.82,1,1,shadow),(12.02,.993,.977,brushed),
                                    (12.24,.989,.969,brushed),(12.37,.977,.94,alloy),(12.43,.957,.902,anthra)]):
        last=dim(path,(34.3,23.82),u,v)
        ids=sh.row([(s*z,y,h) for y,h in last])
        if i:sh.join(prev,ids,ma)
        else:sh.face(ids,ma)
        prev=ids
    glass=[]
    for w,h,d,ma in [(20.05,11.25,0,shadow),(19.69,11.01,.115,shadow),(19.36,10.82,.122,brushed),
                     (19.07,10.61,.014,alloy),(18.62,10.16,-.072,tin),(18.16,9.69,.013,brushed),
                     (17.89,9.41,.245,glassrim),(17.42,8.93,.475,shadow),(17.11,8.63,.475,glassrim),
                     (16.63,8.36,.364,smoke),(16.34,8.08,.301,smoke)]:
        glass.append((rect(35.72,24.72,w,h,1.41+(w-16.34)*.204,Q+2),d,ma))
    tab=[(rect(48.36,24.54,4.69-d,5.48-d,.61-.35*d,Q),t,m)
         for d,t,m in [(0,0,anthra),(.212,.068,brushed),(.32,.19,glassrim),(.61,.274,shadow)]]
    sh.plane(last,[glass,tab],lambda y,z,t:(s*(12.43-t),y,z),anthra)
    sh.make('DEB / Smoked display',window,'WPN_Slide')
    for i in range(3):
        bar=Sculpt()
        for k,(d,w,h,m) in enumerate([(12.128,3.41,.582,brushed),(12.288,3.41,.582,brushed),(12.36,3.20,.412,tin)]):
            ids=bar.row([(s*d,y,z) for y,z in rect(48.36,25.53-.986*i,w,h,.15,max(2,Q//2))])
            if k:bar.join(prev,ids,m)
            else:bar.face(ids,m)
            prev=ids
        bar.face(ids,tin)
        bar.make('DEB / Nickel gauge',window,'WPN_Slide')
    # Keepers use an inset head and a contact skirt.
    for y,z in [(49.89,29.11),(25.34,19.61)]:
        badge(s,y,z,12.42,.438,'Window',window,0,'WPN_Slide')

def badge(s,y,z,x,r,name,col,slot,bone):
    sh=Sculpt()
    steps=[(-.19,1,shadow),(.052,1,shadow),(.102,.949,brushed),(.122,.913,tin),
           (.106,.884,alloy),(.095,.847,brushed),(.155,.79,anthra),(.17,.637,anthra),
           (.144,.51,brushed),(.131,.484,alloy),(.077,.441,brushed),(-.042,.401,cavity)]
    n=(80 if high else 32) if r>1 else (36 if high else 12)
    for i,(off,ratio,m) in enumerate(steps):
        if not high and ((r>1 and i in (4,7)) or (r<1 and i not in (0,2,5,8,11))):continue
        ids=sh.row([(s*(x+off*r),u,v) for u,v in circle(y,z,r*ratio,n)])
        if i:sh.join(prev,ids,m)
        else:sh.face(ids,m)
        prev=ids
    sh.face(ids,cavity)
    sh.make('DEB / '+name+' ferrule',col,bone,slot)

def gripTrim(o,s):
    # Paired rails sampled at the same stations on the curved panel. The root is buried in the rubber.
    paths=[
        [(-17.2,-33.1),(-11.75,-31.62),(10.01,-32.15),(14.2,-41.91),(10.7,-51.33),(5.94,-53.72),(-12.95,-40.32)],
        [(-18.01,-40.55),(-13.,-43.12),(2.87,-54.21),(2.07,-61.67),(9.16,-70.3),(10.8,-80.81),(7.41,-85.74),(-15.68,-85.21),(-18.55,-81.56)],
        [(5.16,-55.45),(10.62,-54.46),(15.14,-50.6),(15.,-78.3),(12.45,-78.3),(11.82,-68.97),(4.47,-60.38)]]
    def xat(y,z):
        hit=o.ray_cast(Vector((s*60.,y,z)),Vector((-s,0.,0.)))
        return abs(hit[1].x) if hit[0] else 0
    for loop in paths:
        p=corner(loop,1.6,Q)
        seq=[]
        for j,a in enumerate(p):
            b=Vector(p[(j+1)%len(p)]);a=Vector(a)
            n=max(1,math.ceil((b-a).length/(.43 if high else 1.82)))
            for k in range(n):
                u,v=a.lerp(b,k/n)
                seq.append(Vector((40-(v+59)*.34+u,v+.224*u)))
        cut=[(-.62,-.21,shadow),(-.62,.079,shadow),(-.49,.218,shadow),(-.37,.242,anthra),
             (-.25,.388,brushed),(.17,.388,brushed),(.35,.30,anthra),(.57,.124,shadow),(.57,-.21,shadow)]
        if not high:cut=[cut[k] for k in (0,1,4,5,7,8)]
        sh=Sculpt()
        groups=[]
        for j,q in enumerate(seq):
            dy,dz=(seq[(j+1)%len(seq)]-seq[j-1]).normalized()
            xx=xat(*q)
            if xx<7:continue
            row=[]
            for off,h,m in cut:
                y,z=q+Vector((dz,-dy))*off
                depth=xat(y,z)
                if depth<7 or abs(depth-xx)>.84:depth=xx
                row.append((s*(depth+h),y,z))
            groups.append(sh.row(row))
        for j,b in enumerate(groups):
            a=groups[j-1]
            for k,(_,_,m) in enumerate(cut):
                sh.face([a[k-1],b[k-1],b[k],a[k]],m)
        sh.make('DEB / Conformal grip seam',grip,'WPN_root',3)
    y=40-(-76.6+59)*.34-2.98;z=-76.6-.224*2.98
    badge(s,y,z,xat(y,z),4.52,'Palm',grip,3,'WPN_root')
    badge(s,26.2,-1.54,15.38,4.07,'Upper',grip,0,'WPN_root')
    return paths

def create(dense,groups):
    global high,Q,N,ivory,pure,tin,alloy,anthra,brushed,shadow,cavity,glassrim,smoke,shell,window,grip
    high=dense;Q=10 if dense else 4;N=112 if dense else 48
    shell,window,grip=groups
    def color(prefix):return next(m for m in bpy.data.materials if m.name.startswith(prefix))
    ivory,pure,tin,alloy,anthra,brushed,shadow,cavity,glassrim,smoke=map(color,('Porcelain','Polar ceramic','Frosted alloy','Silver ','Carbon ','Graphite ','Ink ','Deep inset','Smoked trim','Polarized black'))
    wrap();upper()
    cover=next(o for o in bpy.context.scene.objects if o.name.startswith('SM_PitViper2011_'))
    for s in (1,-1):
        optic(s);p=gripTrim(cover,s)
    return p
