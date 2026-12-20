"""Build an asymmetric connected skeleton from the cleaned forks. Front is -Y."""
from studio import *
Z=Vector((0,0,1))
TAU=math.tau
# Root near the existing oak surface, then support point, width, lateral depth, vertical relief.
# Distant offsets keep a volume when viewed from either short end.
VOLUMES=[
((-1.52,.16,2.79),(-1.82, .01,3.34),.65,.68,.52),
((-1.25,.15,3.17),(-1.13, .24,3.65),.68,.67,.48),
((-.78,.08,3.22),(-.48,.13,3.50),.56,.55,.43),
((-2.04,.21,2.92),(-2.33, .28,3.01),.48,.56,.35),
((-1.98,.06,2.22),(-2.30,-.04,2.42),.55,.59,.35),
((-1.58,.15,2.30),(-2.07,-.69,2.79),.48,.47,.32),
((-1.54,.16,2.70),(-1.56,-.93,3.03),.52,.66,.39),
((-1.26,.11,2.52),(-1.13,1.09,2.81),.6,.57,.47),
((-1.55,.15,2.55),(-1.97, .94,2.90),.57,.46,.41),
((-.82,.07,2.57),(-.66,-.72,3.05),.60,.64,.35),
((-.53,.04,2.87),(-.27, .85,3.16),.64,.68,.4),
((-.14,.01,2.47),(.18,-.10,2.94),.60,.58,.38),
((-.55,.07,2.07),(-.34,-.74,2.60),.43,.49,.3),
((-.28,.12,2.16),(.07, .97,2.42),.57,.45,.38),
((.53,.2,2.20),(.72,-.77,2.71),.60,.50,.31),
((.75,.23,2.56),(1.04,.19,3.03),.53,.61,.4),
((.65,.18,2.26),(1.30,.94,2.72),.64,.49,.34),
((1.12,.12,1.87),(1.21,-.69,2.35),.62,.48,.28),
((1.33,.13,1.93),(1.76, .04,2.57),.60,.57,.37),
((1.38,.1,1.83),(1.75,.94,2.38),.55,.55,.31),
((1.47,.04,1.71),(2.02,-.59,2.37),.50,.5,.29),
((1.56,.0,1.64),(2.38,.25,2.28),.47,.62,.30),
((2.09,.105,1.93),(2.44,-.12,2.21),.41,.53,.21),
((-1.77,.20,2.22),(-2.05,.87,2.12),.44,.53,.30)]
def jitter(r,amp):
    return Vector((r.uniform(-amp,amp),r.uniform(-amp,amp),r.uniform(-amp,amp)))
def frame(axis):
    axis=axis.normalized()
    side=axis.cross(Z)
    if side.length<.001:side=axis.cross(Vector((1,0,0)))
    side.normalize()
    return side,axis.cross(side).normalized()
def path(a,b,r,bow):
    axis=b-a
    return [a,a+axis*.32+bow*.6+jitter(r,.02),a+axis*.68+bow+jitter(r,.024),b]
def plan(body):
    # Attach to actual surviving wood, not to removed floating fragments.
    kd=mathutils.kdtree.KDTree(len(body.data.vertices))
    for v in body.data.vertices:
        if v.co.z>1.42:kd.insert(v.co,v.index)
    kd.balance()
    r=random.Random(801473)
    prim=[];twigs=[];shoots=[]
    leader=[Vector(v) for v in [(.82,.14,1.91),(1.03,.12,1.87),(1.22,.105,1.80),(1.54,.07,1.81),(1.83,.09,1.95),(2.10,.14,2.095)]]
    prim.append((leader,.055,.014))
    for index,(hint,pt,dx,dy,dz) in enumerate(VOLUMES):
        base,ix,dist=kd.find(Vector(hint))
        points=[v for v,i,d in kd.find_range(base,.036)]
        root=sum(points,Vector((0,0,0)))/len(points)
        root=root-body.data.vertices[ix].normal*.006
        # Give the overhang a continuous load-bearing wood axis at its narrower end.
        if index>=17 and index<=22:root=leader[index-17]
        center=Vector(pt)
        lead=(center-root).normalized()
        join=center-lead*.19-Vector((0,0,.04))
        prim.append((path(root,join,r,Vector((0,0,.072))+jitter(r,.049)),(.013 if index>=20 else (.021 if index>=17 else .028)),.011))
        phase=r.uniform(-pi,pi)
        for k in range(6):
            a=phase+k*2.4+r.uniform(-.21,.21)
            f=1. if k>1 else .52
            vec=Vector((cos(a)*dx*f,sin(a)*dy*f,dz*(r.uniform(-.1,.39) if k>1 else r.uniform(.75,.98))))
            tip=center+vec*.72
            branch=path(join,tip,r,Vector((0,0,.044))+jitter(r,.032))
            twigs.append((branch,.016,.006))
            for num in range(3):
                base=branch[2] if num==0 else branch[3]
                spin=a+(-1.1 if num==0 else (.83 if num==1 else -.33))+r.uniform(-.34,.34)
                slope=r.uniform(-.46,.3) if k>=2 else r.uniform(.15,.8)
                if num==1:slope+=.48
                if index in (4,12,13,17,20,22,23) and k>2:slope-=.17
                drift=Vector((math.cos(spin),math.sin(spin),slope))
                growth=(drift.normalized()+lead*.40+jitter(r,.19)).normalized()
                rot=Z.rotation_difference(growth) @ mathutils.Quaternion(Z,r.uniform(-pi,pi))
                scale=r.uniform(1.26,1.87)*(1 if k>=2 else .96)
                key=r.choice([0,1,1,2,2,3])
                strength=max(.12,min(.96,.45+(.24 if k<2 else .0)+.14*slope+r.uniform(-.22,.22)))
                if 18<=index<=22 and base.z<2.23:
                    rot=Z.rotation_difference(Vector((growth.x,growth.y,max(growth.z,.05))).normalized()) @ mathutils.Quaternion(Z,r.uniform(-pi,pi))
                shoots.append((base,rot,scale,key,strength,r.random(),r.randrange(1000000)))
    # A low terminal fan turns the right-hand overhang into a tapered live shoot.
    for which,base in enumerate([leader[3],leader[4],leader[5]]):
        for j in range(4):
            direction=Vector((.94,(-1.)**j*r.uniform(.56,1.4),r.uniform(-.32,.12)))
            rot=Z.rotation_difference(direction.normalized()) @ mathutils.Quaternion(Z,r.random()*TAU)
            shoots.append((base,rot,r.uniform(1.07,1.31),r.choice([0,2,3]),.39,r.random(),r.randrange(100000)))
    # Thread smaller sprays through the forks and the outer edge. These stems end a little below the bulk of the canopy.
    for point,drift in [
            ((-2.13,.06,2.21),(-.85,-.5,-.32)), ((-1.60,.25,2.45),(-.32,.8,-.13)),
            ((-.45,.12,2.14),(.72,.35,-.20)), ((.58,.19,2.20),(.47,-.79,-.08)),
            ((1.10,.10,1.97),(.72,-.65,-.41)), ((1.26,.06,1.75),(.85,.20,-.18)),
            ((1.47,0.,1.75),(.24,-.61,-.23)), ((1.93,.12,1.91),(.8,.6,-.33))]:
        root,ix,d=kd.find(Vector(point))
        vec=Vector(drift).normalized()
        tip=root+vec*.23
        twigs.append((path(root,tip,r,Vector((0,0,.04))),.009,.0035))
        for j in range(4):
            direction=(vec+jitter(r,.67)).normalized()
            rot=Z.rotation_difference(direction) @ mathutils.Quaternion(Z,r.random()*TAU)
            shoots.append((tip if j!=0 else root,rot,r.uniform(.88,1.24),r.choice([0,1,2,3]),r.uniform(.28,.57),r.random(),r.randrange(100000)))
    return prim,twigs,shoots
class Builder:
    def __init__(self):self.p=[];self.indices=[];self.uv=[];self.colors=[];self.mat=[];self.wind=[]
    def block(self,points,faces,uv,color,mat,wind=0.):
        st=len(self.p)
        self.p.extend(points);self.uv.extend(uv)
        self.colors.extend([color]*len(points))
        self.wind.extend([wind]*len(points) if isinstance(wind,(int,float)) else wind)
        self.indices.extend(tuple(i+st for i in f) for f in faces)
        self.mat.extend([mat]*len(faces))
    def stick(self,points,r0,r1,sides):
        vv=[];uv=[];faces=[]
        last=None;w=0
        for i,point in enumerate(points):
            tangent=(points[min(i+1,len(points)-1)]-points[max(i-1,0)]).normalized()
            if last is None:
                X,Y=frame(tangent)
            else:
                Y=tangent.cross(last).normalized()
                X=Y.cross(tangent)
                w+=(point-points[i-1]).length
            last=X
            s=i/(len(points)-1);rad=(r0*(1-s)+r1*s)
            for j in range(sides):
                a=j*TAU/sides
                vv.append(tuple(point+(X*cos(a)+Y*sin(a))*rad));uv.append((j/sides,w*2))
                if i:
                    base=(i-1)*sides;u=base+j;v=base+(j+1)%sides
                    faces.extend([(u,v,v+sides),(u,v+sides,u+sides)])
        for k in range(1,sides-1):
            hi=(len(points)-1)*sides
            faces.extend([(0,k+1,k),(hi,hi+k,hi+k+1)])
        self.block(vv,faces,uv,(.5,.5,.5,1),0)
    def mesh(self,name,mats,coll):
        me=bpy.data.meshes.new(name)
        me.from_pydata(self.p,[],self.indices);me.update()
        ob=bpy.data.objects.new(name,me);coll.objects.link(ob)
        for m in mats:me.materials.append(m)
        uv=me.uv_layers.new(name='Atlas')
        corners=np.empty(len(me.loops),'i')
        me.loops.foreach_get('vertex_index',corners)
        uv.data.foreach_set('uv',np.ascontiguousarray(np.array(self.uv,dtype='f')[corners]).reshape(-1))
        col=me.color_attributes.new(name='GardenTint',type='BYTE_COLOR',domain='POINT')
        col.data.foreach_set('color',np.array(self.colors,dtype='f').reshape(-1))
        wind=me.uv_layers.new(name='Wind')
        wind.data.foreach_set('uv',np.ascontiguousarray(np.array([(v,0.) for v in self.wind],dtype='f')[corners]).reshape(-1))
        me.uv_layers.active_index=0;me.uv_layers[0].active_render=True
        me.polygons.foreach_set('material_index',np.array(self.mat,dtype='i'))
        me.polygons.foreach_set('use_smooth',np.full(len(self.mat),True,dtype=bool))
        me.update()
        return ob
def tint(s,h):
    f=.52*(.62+.81*s)
    return (f*(.68+.57*h),f*(.86+.27*h),f*(1.07-.23*h),1.)
def generate(bp,lod,templates,mat,collection):
    b=Builder()
    prim,twigs,shoots=bp
    for pts,r0,r1 in prim:
        b.stick(pts if lod<3 else pts[::3],r0,r1,[6,5,4,3][lod])
    for pts,r0,r1 in twigs:
        if lod==3:
            a,c=pts[0],pts[-1]
            u=(c-a).cross(Vector((.9,-.4,.6))).normalized()*.012
            b.block([tuple(a-u),tuple(a+u),tuple(c)],[(0,1,2)],[(0,0),(1,0),(.5,1)],(.45,.45,.45,1.),0)
        if lod<3:b.stick(pts if lod==0 else [pts[0],pts[2],pts[3]],r0,r1,[4,3,3][lod])
    for num,(base,rot,scale,key,light,hue,seed) in enumerate(shoots):
        m=templates[key];r=random.Random(seed)
        def at(pos):return base+(rot @ Vector(pos))*scale
        if lod>=2:
            emit_proxy(b,lod,base,rot,scale,key,m,light,hue,num)
            continue
        if lod==1 and num%6==0:continue
        pts=[at(a) for a in m['anchors']]
        for e,(i,j) in enumerate(m['edges']):
            a,c=pts[i],pts[j]
            axis=c-a
            if (lod==1 and axis.length<.095):continue
            perp=axis.cross(Vector((.19,.75,.5))).normalized()*.0025
            if lod==0 and axis.length<.053:
                b.block([tuple(a-perp),tuple(a+perp),tuple(c)],[(0,1,2)],[(0,0),(1,0),(.5,1)],(.45,.45,.45,1.),0)
                continue
            b.block([tuple(a-perp),tuple(a+perp),tuple(c+perp*.76),tuple(c-perp*.76)],[(0,1,2),(0,2,3)],[(0,0),(1,0),(1,1),(0,1)],(.45,.45,.45,1.),0)
        for j,(pp,uv,label,anchor) in enumerate(m['leaves']):
            if lod==1 and j%7==1:continue
            col=tint(max(.0,min(1.,light+r.uniform(-.17,.17))),.7*hue+.3*r.random())
            q=[at(c) for c in pp]
            move=pts[anchor]-q[4]
            for i in range(3,6):q[i]+=move
            # Keep the shoot reach but tame oversize leaves at the silhouette.
            blade_length=(q[4]-q[1]).length
            size=max(.65,min(1.04,.126/max(.001,blade_length)))
            pivot=q[4].copy()
            q=[pivot+(pt-pivot)*size for pt in q]
            if lod==0 and not (j%12==4 or blade_length<.085):
                # Four triangles, one real fold along the donor blade midrib.
                b.block([tuple(pt) for pt in q],[(0,3,4),(0,4,1),(1,4,5),(1,5,2)],uv,col,1,[1.,1.,1.,.04,.04,.04])
            else:
                order=(0,3,5,2)
                b.block([tuple(q[4]+(q[i]-q[4])*(1.19 if lod else 1.)) for i in order],[(0,1,2),(0,2,3)],[uv[i] for i in order],col,1,[1.,.0,.0,1.])
    ob=b.mesh('SM_CR01_Canopy_LOD'+str(lod),mat,collection)
    print('CANOPY',lod,len(ob.data.polygons),'tris',flush=True)
    return ob

PXY=json.loads((src/'Oak/proxy.json').read_text())
def emit_proxy(b,lod,base,rot,scale,key,m,light,hue,num):
    for side,(xmin,zmin,xmax,zmax) in enumerate(PXY[key]):
        if lod==3 and side==2 and num%2==0:continue
        color=tint(light,hue)
        angle=side*pi/3.
        axis=rot@Vector((cos(angle),sin(angle),0.))
        up=rot@Z
        depth=axis.cross(up)
        rows=(0.,.5,1.) if lod==2 else (0.,1.)
        uv=[];pts=[];f=[];weight=[]
        for i,r in enumerate(rows):
            z=zmin+(zmax-zmin)*r
            for t in [0.,1.]:
                h=xmin+(xmax-xmin)*t
                v=base+scale*(axis*h+up*z+depth*(sin(pi*r)*.021))
                pts.append(tuple(v));uv.append(((key+.003+t*.994)/4,(side+.003+r*.994)/3))
                weight.append(r)
            if i:f+= [(2*i-2,2*i-1,2*i+1),(2*i-2,2*i+1,2*i)]
        b.block(pts,f,uv,color,1,weight)
