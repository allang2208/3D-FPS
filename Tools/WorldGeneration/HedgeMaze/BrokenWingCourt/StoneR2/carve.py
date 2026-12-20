"""T7 courtyard stonework. Blender 5.1, cm. Only two meshes; no actors or lights."""
import sys, bpy, bmesh, random, math
from math import cos,sin,pi,tau,exp,sqrt
from pathlib import Path
from mathutils import Matrix,Vector as V
from mathutils.bvhtree import BVHTree
out=Path(sys.argv[-1])
old=Path(sys.argv[-2])
bpy.ops.wm.read_factory_settings(use_empty=True)
sc=bpy.context.scene
sc.unit_settings.system='METRIC'
sc.unit_settings.scale_length=.01
sc.render.engine='CYCLES'
rng=random.Random(7311202)
rand=rng.uniform
Z=V((0,0,1)); C=cos(pi/8)
def radial(theta):return V((cos(theta),sin(theta),0))
def octedge(k,r,t):return radial((k-.5)*pi/4).lerp(radial((k+.5)*pi/4),t)*r
# Load only the actual bronze surfaces for occlusion and scatter contact. Never export either donor.
with bpy.data.libraries.load(str(old/'Raven_Split.blend'),link=False) as (lib,dst):
    dst.objects=['SM_BW_Body','SM_BW_Wing']
surfaces={}
for ob in dst.objects:
    q=ob.data
    mat=Matrix.Translation((0,0,112))@Matrix.Rotation(math.radians(-104),4,'Z') if ob.name=='SM_BW_Body' else Matrix.Identity(4)
    surfaces[ob.name]=BVHTree.FromPolygons([mat@v.co for v in q.vertices],[p.vertices[:] for p in q.polygons],all_triangles=True)
    bpy.data.objects.remove(ob,do_unlink=True)
body=surfaces['SM_BW_Body'];wing=surfaces['SM_BW_Wing']
def reset():
    global vs,faces,info,stone,cap_uv
    vs=[];faces=[];info=[];stone=.5;cap_uv={}
def point(v):vs.append(V(v));return len(vs)-1
def row(vertices):return [point(p) for p in vertices]
def patch(indices,k,wear=.52):
    faces.append(tuple(indices));info.append((k,wear,stone))
def bridge(a,b,k,wear=.52,wrap=True):
    for i in range(0 if wrap else 1,len(a)):
        patch((a[i-1],a[i],b[i],b[i-1]),k,wear)
def lathe(profile,k=0,o=V((0,0,0)),cnt=8,flute=0):
    prev=None
    for r,z,w in profile:
        ring=row(o+radial(tau*(i+.5)/cnt)*(r+flute*sin(tau*(i+.5)/cnt*8.))+Z*z for i in range(cnt))
        if prev is not None:bridge(prev,ring,k,w)
        else:patch(ring[::-1],k,.11)
        prev=ring
    patch(prev,k,profile[-1][2])
def relief(o,n,x,shape,profile,k,fill=True):
    last=None
    for f,h,w in profile:
        line=row(o+n*h+x*(a*f)+Z*(z*f) for a,z in shape)
        if last is not None:bridge(last,line,k,w)
        last=line
    if fill:patch(line,k,profile[-1][2])
def circle(r,num=24):
    return [(r*cos(i*tau/num),r*sin(i*tau/num)) for i in range(num)]
def lancet(w,h,spring):
    p=[(.93*w,-h),(w,-h+1.76),(w,spring)]
    for j in range(1,18):
        u=j/17
        p.append((w*(1.-u**1.92),spring+(h-spring)*(1.25*u-.25*u*u)))
    return p+[(-x,z) for x,z in p[-2::-1]]
def blade(o,n,axis,h,w,d,k):
    side=axis.cross(n).normalized()
    last=None
    for i in range(11):
        t=i/10.;a=sin(pi*t)**.69
        ring=row(o+axis*(t*h)+side*(w*(a+.013)*u)+n*(d*(.06+.94*a)*(1.-.91*abs(u))) for u in (-1.,-.55,-.08,.08,.55,1.))
        if last:bridge(ring,last,k,.37+.48*a,False)
        last=ring
def next_stone():
    global stone
    stone=rng.random()
def course(profile,halves,k,chip=1.,steps=26):
    # Local r,z profile from lower sill to upper lip. Uneven worn returns into the backing.
    for j in range(8):
        for part in range(halves):
            next_stone()
            scars=[(rand(.0,1.),rand(.015,.088),rand(.27,1.53),rand(.1,1.)) for _ in range(rng.randint(2,6))]
            first=None;drift=rand(-.12,.12);prev=None
            for idx in range(steps+1):
                t=idx/steps
                seam=abs(2*t-1)**18
                new=[]
                for h,(r,z,wear) in enumerate(profile):
                    d=h/(len(profile)-1)
                    scar=sum(amp*exp(-((t-at)/wid)**2-((level-d)/.16)**2) for at,wid,amp,level in scars)
                    bite=chip*wear*(scar+.32*seam+rand(0,.083))
                    trim=(.38+.27*wear+rand(-.055,.055))*(1-2*t)/(r*.76)
                    radius=r-bite
                    v=octedge(j,radius,(t+part)/halves+trim)
                    new.append(v+Z*(z+drift*(t-.5)+bite*(.32-d)))
                strip=row(new)
                if prev:
                    for i in range(len(strip)-1):patch((prev[i],strip[i],strip[i+1],prev[i+1]),k,profile[i+1][2]*(1-.39*seam))
                else:first=strip
                prev=strip
            patch(first[::-1],k,.21);patch(prev,k,.22)
def ring_band(r,z,width,depth,k):
    # Narrow octagonal edge bead with segmented, eased metal returns.
    course([(r-depth,z-width,.14),(r-.26,z-width,.52),(r,z-.36*width,.93),(r,z+.38*width,.71),(r-.25,z+width,.98),(r-depth,z+width,.28)],1,k,.15,14)
reset()
# Recessed mortar shell, separate projecting base blocks and cap blocks, keeping the original collision.
lathe([(197.,-7,.1),(198.,6.,.16),(190.,16.,.12),(190.,85.,.16),(200.,100.,.17),(211.,104.,.24),(211.,107.65,.30)],4)
course([(194.,-6,.15),(215.8,-3.,.17),(215.8,3.4,.33),(215.3,4.6,.95),(212.,6.7,.8),
        (210.,6.9,.7),(210.,9.,.35),(209.3,9.8,.84),(205.7,11.2,.72),(202.,11.6,.38),
        (201.8,13.7,.34),(204.,14.55,.81),(204.,16.,.64),(203.4,17.2,.89),(197.1,20.,.62),(189.,20.,.17)],2,0,1.32)
# Two blocks per face behind the blind arcade.
course([(189.,18.8,.25),(196.,19.9,.49),(196.,22.1,.77),(195.7,22.9,.41),
        (195.7,80.5,.54),(196.,82.,.74),(196.,84.8,.36),(188.,85.,.18)],2,0,.35,9)
course([(190.,81.2,.2),(198.,81.6,.38),(199.2,82.6,.88),(199.2,84.4,.6),
        (197.5,85.3,.22),(197.6,87.,.34),(202.5,89.4,.78),(202.7,92.7,.28),
        (204.4,93.6,.83),(204.4,95.7,.69),(208.,97.3,.8),(210.,99.,.72),
        (209.,100.3,.48),(198.,100.65,.24)],1,2,.63,45)
ring_band(198.2,86.35,.52,1.8,6)
ring_band(202.4,12.8,.49,1.55,6)
# Paired carved lancets, deeply shadowed inner panels, cut quatrefoils and tapered sprigs.
for j in range(8):
    n=radial(j*pi/4);x=Z.cross(n)
    for sgn in [-1,1]:
        next_stone()
        panel=n*180.75+x*(sgn*36.85)+Z*52.0
        shape=lancet(30.8,27.65,-2.7)
        relief(panel,n,x,shape,[(1.059,-1.1,.2),(1.046,1.34,.63),(1.016,3.22,.98),
             (.971,3.38,.89),(.938,2.66,.64),(.919,1.75,.24),(.875,1.86,.39),(.84,3.03,.89),(.802,3.08,.84),(.777,2.06,.65),(.757,.51,.27)],2,False)
        relief(panel,n,x,shape,[(.778,.34,.25),(.705,.54,.34)],7)
        boss=panel+Z*1.15
        flower=[(12.65*(1.+.24*cos(4*a))*cos(a),12.65*(1.+.24*cos(4*a))*sin(a)) for a in [tau*i/80 for i in range(80)]]
        relief(boss,n,x,flower,[(1.16,.29,.2),(1.13,1.2,.54),(1.08,2.07,.9),(1.,2.27,.91),(.935,1.67,.63),(.903,.6,.24)],2,False)
        relief(boss,n,x,flower,[(.918,.57,.37),(.85,.69,.29)],4)
        for a in [0.,pi/2,pi,1.5*pi]:
            axis=x*cos(a)+Z*sin(a)
            blade(boss+axis*1.56+n*.68,n,axis,10.84,3.1,1.22,2)
        relief(boss,n,x,circle(2.18),[(1.2,.55,.28),(1.,2.67,.67),(.72,2.93,.93),(.44,3.12,.71)],6)
        for sign in [-1,1]:
            tip=panel+x*(sign*17.91)-Z*18+n*.45
            blade(tip,n,(Z*.91-x*.31*sign).normalized(),12.6,2.55,1.73,2)
            blade(tip,n,(Z*.56-x*.89*sign).normalized(),10.4,1.9,1.26,2)
        relief(panel-Z*19.3,n,x,[(-20.,-.76),(20.,-.76),(19.4,.76),(-19.4,.76)],[(1.,.32,.22),(.95,1.93,.88),(.90,2.03,.73)],2)
    for pillar,radius in [(n*181.,3.58),(radial((j+.5)*pi/4)*195.8,6.45)]:
        r=radius
        lathe([(1.38*r,17.,.33),(1.38*r,20.2,.52),(1.3*r,21.35,.82),(1.15*r,22.02,.5),(1.2*r,23.17,.82),
          (1.07*r,24.7,.85),(.92*r,26.45,.32),(.91*r,27.65,.41),(.86*r,28.4,.78),(.86*r,72.,.58),
          (1.08*r,72.9,.86),(1.08*r,74.,.76),(.92*r,75.,.39),(.97*r,76.,.57),(1.21*r,79.,.77),
          (1.39*r,80.3,.98),(1.39*r,82.7,.54),(1.24*r,83.5,.66)],2,pillar,32,r*.039)
    for i in range(-7,8):
        if j*17+i in (19,55,80):continue
        o=n*185.68+x*(i*9.38)+Z*91.3
        relief(o,n,x,[(-2.98,-2.68),(2.98,-2.68),(3.31,2.52),(-3.31,2.52)],[(1.,-.88,.26),(.96,2.38,.67),(.79,3.08,.9)],2)


# Coping. One real stone per atlas cell. Outer wedges and central slabs meet at a thin bronze fillet.
def tile(poly,coords,number,pitch,rim=False):
    next_stone()
    n=len(poly)
    center=sum(poly,V())/n
    weights=[]
    for i in range(n):
        a=poly[i];b=poly[(i+1)%n]
        inward=Z.cross(b-a).normalized()
        weights.append(inward / max(.001,inward.dot(center-a)))
    inset=[]
    for i in range(n):
        v=weights[i].normalized()+weights[i-1].normalized()
        inset.append(v/v.dot(weights[i].normalized()))
    loop_spec=[]
    for i in range(n):
        j=(i+1)%n
        length=(poly[j]-poly[i]).length
        count=max(12,round(length/1.95))
        chips=[(rand(.01,.99),rand(.013,.093),rand(.4,2.7)) for _ in range(rng.randint(1,4))]
        for it in range(count):
            t=it/count
            bite=sum(h*exp(-((t-c)/w)**2) for c,w,h in chips)+rand(0.,.16)
            p=poly[i].lerp(poly[j],t)
            q=coords[i].lerp(coords[j],t)
            loop_spec.append((p,q,inset[i].lerp(inset[j],t),bite,(i==1 and rim)))
    # Vertex UV positions are constant under the instance transform and are never inferred from world XY.
    key=V((number%4,number//4))
    top=112.20-rand(0.,.17)-(0.16 if rim else 0.)
    roll=rand(-.0025,.0025)
    profiles=[(2.3,98.85,.19,0.),(.87,100.86,.47,.13),(.40,101.84,.87,.18),(.31,103.07,.53,.09),
            (.31,108.78,.47,.19),(.43,110.18,.82,.69),(1.12,top-.57,.91,1.),(1.96,top-.08,.76,.46),
            (3.69,top,.57,.0)] if rim else [(.6,106.,.14,0.),(.35,109.86,.35,.25),(.44,110.85,.74,.63),
            (.99,top-.35,.85,.8),(1.67,top-.08,.7,.35),(3.,top,.52,0.)]
    def reg(p,q,wear):
        v=point(p);cap_uv[v]=(key+V((.016,.016))+q*.968,pitch,wear)
        return v
    for level,(dist,z,wear,w) in enumerate(profiles):
        ring=[]
        for p,q,insetv,chip,external in loop_spec:
            erosion=chip*w*(1.16 if external else .69)
            pos=p+insetv*(dist+erosion*.61)
            pos.z=z-erosion*.61+(p.x-center.x)*roll
            ratio=(dist+erosion*.61)/min(pitch)
            ring.append(reg(pos,q.lerp(V((.5,.5)),ratio),max(.09,wear-.29*erosion)))
        if level==0:patch(ring[::-1],4,.25)
        else:
            slot=5 if level>=len(profiles)-2 else 1
            bridge(previous,ring,slot,wear)
        previous=ring
    # Leave a very slight camber in the upper surface, with the toe support plane unchanged.
    qmid=sum(coords,V((0.,0.)))/n
    last=ring
    for fraction in [.87,.68,.47,.26,.105]:
        ring2=[]
        for base in ring:
            q0=(cap_uv[base][0]-key-V((.016,.016)))/.968
            pos=(center+Z*top).lerp(vs[base],fraction)
            pos.z-=min(.10,(1.-fraction)*.16)*(.5+.5*sin(.12*pos.x+.074*pos.y+number))
            ring2.append(reg(pos,qmid.lerp(q0,fraction),.51))
        bridge(last,ring2,5,.55)
        last=ring2
    patch(last,5,.55)

plain=[V((0,0)),V((0,1)),V((1,1)),V((1,0))]
for j in range(8):
    for h in range(2):
        pts=[octedge(j,r,t) for r,t in [(168.65,h*.5),(216.,h*.5),(216.,(h+1)*.5),(168.65,(h+1)*.5)]]
        tile(pts,plain,j*2+h,(73.7,43.75),True)
# A fine flush double scribe, aged dark at the joint, catches the light at walking height.
def fillet():
    rings=[]
    for r,z,w in [(164.45,107.,.2),(168.4,107.,.25),(168.4,110.9,.4),(168.,111.42,.85),
       (167.38,111.42,.67),(167.1,110.86,.19),(166.5,110.86,.09),(166.14,111.37,.78),(165.12,111.37,.68),(164.45,110.75,.29)]:
        ids=row(radial((i+.5)*pi/4)*r+Z*z for i in range(8))
        if rings:bridge(rings[-1],ids,6,w)
        rings.append(ids)
    bridge(rings[-1],rings[0],6,.23)
fillet()
a=164.15*C;b=a*math.tan(pi/8)
grid=[-a,-b,0.,b,a]
for ix in range(4):
    for iy in range(4):
        verts=[];uvs=[]
        for u,v in ((0,0),(1,0),(1,1),(0,1)):
            x=grid[ix+u];y=grid[iy+v]
            if abs(x)+abs(y)>a+b+.01:continue
            verts.append(V((x,y,0.)));uvs.append(V((u,v)))
        tile(verts,uvs,16+iy*4+ix,(grid[ix+1]-grid[ix],grid[iy+1]-grid[iy]))


# Fragments are distinct chipped solids. True exposed faces, bevel bands and fractured sediment layers.
placed=[]
def rock(x,y,r,style,theta=0.,edge=False):
    next_stone()
    ratio=rand(.54,.93)
    if style=='spall':ratio=rand(.29,.66)
    thick={'block':rand(.54,1.1),'slate':rand(.17,.38),'spall':rand(.24,.64),'chip':rand(.38,.93)}[style]
    h=thick*r
    if not edge:
        ceiling=wing.ray_cast(V((x,y,-12)),Z,140.)[0]
        if ceiling is not None:
            if ceiling.z<.4:return
            h=min(h,max(.45,ceiling.z+rand(.1,1.3)))
    # Reserve space for hero rocks, while allowing fine gravel to touch or collect against them.
    if r>4.:
        if any((x-a)**2+(y-b)**2 < (.66*(r+rr))**2 for a,b,rr in placed):return
        placed.append((x,y,r))
    bm=bmesh.new()
    N=rng.randint(6,10) if r>=2.2 else rng.randint(4,7)
    skew=rand(-.5,.5)
    profile=[(-.47,.72),(.07,1.),(.69,.88),(1.,.48)] if style=='block' else [(-.5,.79),(.03,1.),(.83,.87),(1.,.67)]
    slant=rand(-.31,.38)
    for j in range(N):
        a=(j+rand(-.29,.29))*tau/N
        spread=rand(.73,1.13)
        px=cos(a)*spread;py=sin(a)*spread
        if style=='spall':py*=1.-px*.76
        if style=='block':px=math.copysign(abs(px)**.7,px);py=math.copysign(abs(py)**.7,py)
        for high,extent in profile:
            zz=high+rand(-.11,.12)+px*slant+py*.13
            bm.verts.new((r*(extent*px+py*skew+rand(-.09,.09)),r*ratio*(extent*py+rand(-.06,.06)),h*zz))
    hull=bmesh.ops.convex_hull(bm,input=list(bm.verts),use_existing_faces=False)
    bmesh.ops.delete(bm,geom=[q for q in bm.verts if not q.link_faces],context='VERTS')
    bm.normal_update()
    bmesh.ops.dissolve_limit(bm,angle_limit=.206,verts=list(bm.verts),edges=list(bm.edges))
    for f in bm.faces:f.material_index=0
    if r>2.25:
        bmesh.ops.bevel(bm,geom=list(bm.edges),offset=min(.74,r*.054,h*.126),segments=2 if r>=6.8 else 1,
                        profile=.52,affect='EDGES',clamp_overlap=True,material=1)
    bmesh.ops.triangulate(bm,faces=list(bm.faces))
    bm.normal_update()
    turn=Matrix.Rotation(theta,3,'Z')
    # A slight skew to the chipped planes avoids parallel beveled prisms at the wing root.
    shift=V((x,y,-.1*h))
    lookup={}
    for vert in bm.verts:
        c=vert.co
        cut=.029*r*(sin(c.x*2.13+c.y*.56)+.63*cos(c.y*1.92-c.z))
        c+=vert.normal*cut
        lookup[vert]=point(shift+turn@c)
    shade=9 if style=='block' else (10 if style=='slate' else 11)
    if r<1.21:shade=12
    for f in bm.faces:
        worn=f.material_index==1
        value=.76+rand(.01,.16) if worn else .38+.19*max(f.normal.z,0.)+rand(-.065,.076)
        patch([lookup[v] for v in f.verts],shade,value)
    bm.free()

def spill(edge):
    # Narrow splinters and fines gravitate to the edges of the clusters.
    global placed
    placed=[]
    if edge:
        knots=[]
        for a in [pi+.17,pi+.27,pi-.43,pi*.62,pi*.48,-.65,-1.68,1.05,.27,pi*1.34,pi*1.72]:
            r=199.56/cos((a+pi/8)%(pi/4)-pi/8)+rand(.75,4.3)
            knots.append((r*cos(a),r*sin(a),a+pi/2))
        for x,y,theta in knots:
            for j in range(rng.randint(8,22)):
                t=rng.gauss(0.,12.1);d=rng.expovariate(.24)
                pos=V((x,y,0))+radial(theta)*t+radial(theta-pi/2)*d
                rock(pos.x,pos.y,.46+4.7*rng.random()**2.6,'slate' if j%2 else 'chip',theta+rand(-1.,1.),True)
    else:
        # Root apron, short tail of impact debris, and chipped pavers peeking out from under the fan.
        knots=[(-29,13,29,19),(-54,-22,24,23),(13,24,17,14),(32,-24,18,16),
               (-68,36,16,21),(-87,-95,15,24),(43,-113,16,21),(-115,-185,14,16),
               (-157,-231,10,16),(-54,-256,9,16),(-177,-336,10,18)]
        for x,y,r,scat in knots:
            for i in range(8):
                px=x+rng.gauss(0,scat*.93);py=y+rng.gauss(0,scat*.73)
                lith=rng.choice(('slate','spall','block','slate','block'))
                rock(px,py,r*rand(.38,1.)*(1.-.05*i),lith,rand(0,tau))
        for x,y,r,scat in knots:
            for i in range(rng.randint(17,34)):
                px=x+rng.gauss(0,scat*1.47);py=y+rng.gauss(0,scat*1.1)
                size=rand(.64,1.61)+min(7.5,r*.42)*rng.random()**2.3
                rock(px,py,size,rng.choice(('slate','spall','chip')),rand(0,tau))
        for i in range(23):
            x,y,r,scatter=rng.choice(knots)
            p=V((x+rng.gauss(0,scatter*1.5),y+rng.gauss(0,scatter),0))
            for j in range(rng.randint(6,14)):
                rock(p.x+rng.gauss(0,6.),p.y+rng.gauss(0,4.9),rand(.32,1.24),'chip',rand(0,tau))


def mat(name,color):
    m=bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.diffuse_color=(*color,1.);m.roughness=.71
    return m
def export(kind,cast):
    name='SM_BW_'+kind
    me=bpy.data.meshes.new(name)
    me.from_pydata(vs,[],faces);me.update()
    me.materials.append(mat('M_BW2_CourtStone',(.14,.128,.112)))
    if cast:me.materials.append(mat('M_BW2_Cap',(.116,.113,.103)))
    geo=BVHTree.FromPolygons(vs,faces)
    bronze=body if cast else wing
    samples=18
    rays=[]
    for i in range(samples):
        a=i*2.39996323;t=(.5+i)/samples
        rays.append(V((sqrt(1.-t)*cos(a),sqrt(1.-t)*sin(a),sqrt(t))))
    occluded=[]
    for i,p in enumerate(vs):
        n=me.vertices[i].normal
        if n.length<.1:n=Z
        tangent=n.orthogonal().normalized()
        axis=n.cross(tangent)
        occ=0.;start=p+n*.038
        size=13.6 if cast else 8.5
        for ray in rays:
            v=tangent*ray.x+axis*ray.y+n*ray.z
            distance=geo.ray_cast(start,v,size)[3]
            damp=0. if distance is None else (1.-distance/size)**1.37
            if v.z<-.001 and 0.<start.z<size:
                damp=max(damp,max(0.,1.+start.z/v.z/size))
            if not cast or start.z>106.:
                cover=bronze.ray_cast(start,v,26.)[3]
                if cover is not None:damp=max(damp,(1.-cover/26.)*.93)
            occ+=damp
        occluded.append(max(.14,1.-occ*1.09/samples))
    for field in ('StoneUV','Profile','LocalAO','Seed'):me.uv_layers.new(name=field)
    uv,tag,local,seed=me.uv_layers[:]
    for poly,(part,wear,variation) in zip(me.polygons,info):
        proj=max(range(3),key=lambda i:abs(poly.normal[i]))
        poly.material_index=1 if part==5 else 0
        if part>=9:poly.use_smooth=True
        for j in poly.loop_indices:
            idx=me.loops[j].vertex_index;p=vs[idx]
            shade=occluded[idx]
            if part==5:
                t,pitch,shine=cap_uv[idx]
                uv.data[j].uv=(t.x,1.-t.y)
                tag.data[j].uv=(pitch[0],1.-pitch[1])
                local.data[j].uv=(shade,1.-shine)
            else:
                x,y=[(p.y,p.z),(-p.x,p.z),(p.x,p.y)][proj]
                scale=28. if part>=9 else 82.
                uv.data[j].uv=(x/scale+variation*1.87,1.-(y/scale+variation*3.17))
                tag.data[j].uv=(part,1.-wear)
                local.data[j].uv=(p.z*.01,1.-shade)
            seed.data[j].uv=(variation,1.-max(0.,poly.normal.z))
    me.uv_layers.active_index=0;me.uv_layers[0].active_render=True
    bm=bmesh.new();bm.from_mesh(me)
    bmesh.ops.dissolve_degenerate(bm,edges=list(bm.edges),dist=.0006)
    bmesh.ops.triangulate(bm,faces=list(bm.faces))
    bmesh.ops.delete(bm,geom=[f for f in bm.faces if f.calc_area()<.000009],context='FACES')
    bmesh.ops.delete(bm,geom=[v for v in bm.verts if not v.link_faces],context='VERTS')
    bm.normal_update()
    channel=bm.loops.layers.uv['StoneUV']
    for f in bm.faces:
        a,b,c=f.loops
        q=a[channel].uv.copy()
        if abs((b[channel].uv-q).cross(c[channel].uv-q))<1.e-9:
            b[channel].uv=q+V((.00045,0.));c[channel].uv=q+V((0.,.00045))
        if f.smooth and any(v.normal.dot(f.normal)<.41 for v in f.verts):f.smooth=False
    for e in bm.edges:
        if not e.is_manifold or e.calc_face_angle(0)>.63:e.smooth=False
    bm.to_mesh(me);bm.free();me.update()
    ob=bpy.data.objects.new(name,me);sc.collection.objects.link(ob)
    bpy.ops.object.select_all(action='DESELECT')
    ob.select_set(True);bpy.context.view_layer.objects.active=ob
    if cast:
        coll=bpy.data.meshes.new('UCX_'+name+'_00')
        bm=bmesh.new()
        for i in range(8):
            for z in (-6.,112.):bm.verts.new(radial((i+.5)*pi/4)*216.+Z*z)
        bmesh.ops.convex_hull(bm,input=list(bm.verts));bm.to_mesh(coll);bm.free()
        proxy=bpy.data.objects.new(coll.name,coll);sc.collection.objects.link(proxy);proxy.select_set(True)
    bpy.ops.export_scene.fbx(filepath=str(out/(name+'.fbx')),use_selection=True,apply_scale_options='FBX_SCALE_UNITS',
                             mesh_smooth_type='FACE',use_tspace=True,bake_anim=False)
    print(name,len(me.polygons),'triangles',flush=True)
    if cast:proxy.hide_set(True);proxy.hide_render=True
    else:
        ob.location=V((-89,-561,0));ob.rotation_euler.z=math.radians(16.)
spill(True)
export('Plinth',True)
reset()
spill(False)
export('Scree',False)
bpy.ops.wm.save_as_mainfile(filepath=str(out/'Raven_CourtStone.blend'))
