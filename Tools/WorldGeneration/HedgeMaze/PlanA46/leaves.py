"""Hedge sprays: centimetres in local UE space, outward normal -X.
Keep the same stem axes and leaf contour IDs at every distance."""
from mathutils import Vector as Vec, Quaternion
import random
traces=json.loads((base/'PlanA22/contours.json').read_text(encoding='utf8'))
W,H=traces['size']
def point(p,uv,tag):
    pts.append((p.x*.01,-p.y*.01,p.z*.01));st.append(uv);meta.append(tag)
    return len(pts)-1
def stem(axis,radius):
    # Tapered connected stems. The roots start inside the unbroken wall surface.
    sides=4 if lod==0 else 3
    last=None;up=Vec((0,1,0))
    for j,p in enumerate(axis):
        axisdir=(axis[min(len(axis)-1,j+1)]-axis[max(0,j-1)]).normalized()
        if abs(axisdir.dot(up))>.98:up=axisdir.orthogonal()
        up=(up-axisdir*axisdir.dot(up)).normalized();side=axisdir.cross(up)
        r=radius*(1.-.82*j/(len(axis)-1))
        ring=[]
        for a in range(sides):
            angle=a*math.tau/sides
            ring.append(point(p+(up*cos(angle)+side*sin(angle))*r,(a/sides,j*.12),(2.1,1.)))
        if last:
            for a in range(sides):
                b=(a+1)%sides;faces.extend([(last[a],last[b],ring[b]),(last[a],ring[b],ring[a])])
        last=ring
def leaf(root,direction,item,length,roll,curl,tint,keep,material_age):
    if lod==1 and keep<.31 or lod==2 and keep<.65:return
    length*= (1.,1.07,1.19)[lod]
    d=direction.normalized()
    unit=Vec((-1,.08,.56)).cross(d)
    if unit.length<.12:unit=d.orthogonal()
    side=Quaternion(d,roll)@unit.normalized()
    normal=d.cross(side)
    baseUV=item['edge'][0]
    size=length/max(1.,baseUV[1]-item['edge'][16][1])
    hub=root+d*length*.086
    # A short petiole shares its end with the folded blade, using one ribbon.
    if lod==0:
        a=point(root-side*.16,(0,0),(2.2,1.));b=point(root+side*.16,(1,0),(2.2,1.))
        c=point(hub+side*.135,(1,1),(2.2,1.));e=point(hub-side*.135,(0,1),(2.2,1.))
        faces.extend([(a,b,c),(c,e,a)])
    def vertex(q,ridge=False):
        u=(q[0]-baseUV[0])*size*.89
        fraction=max(0.,min(1.,(baseUV[1]-q[1])*size/length))
        v=length*fraction
        tip=length*curl*sin(fraction*pi)-.23*abs(u)
        co=hub+d*v+side*u+normal*(tip+(.028*length if ridge else 0.))
        co.z-=length*.094*fraction*fraction
        # Per-leaf pigmentation and fold occlusion are independent of screen distance.
        light=min(.985,max(.115,material_age+.19*fraction-.12*abs(u)/length))
        return point(co,(q[0]/W,1.-q[1]/H),(tint,1.-light))
    n=(12,8,6)[lod];mid=vertex(item['center'],True)
    ring=[vertex(item['edge'][round(j*32/n)]) for j in range(n)]
    for j in range(n):faces.append((mid,ring[j],ring[(j+1)%n]))
def bush(r,y,z,heading,span,reach,count,young):
    side=sin(heading);rise=cos(heading);bend=r.uniform(-6.,6.)
    start=-11.5 if not young else r.uniform(-11,24)
    def axis(t):
        return Vec((start-(reach*(1.-math.exp(-t*5.)))+1.35*sin(t*pi*2),
             y+side*t*span+bend*sin(pi*t), z+rise*t*span-.08*span*t*t))
    n=(6,4,3)[lod]
    stem([axis(j/n) for j in range(n+1)],.39 if not young else .48)
    phase=r.random()*math.tau
    tone=r.uniform(.15,.78) if not young else r.uniform(.52,.93)
    for j in range(count):
        f=.31+.65*((j+r.random()*.64)/count)
        a=j*2.39996+phase
        d=Vec((r.uniform(-.58,-.04),.8*sin(a)+side*.38,.68*cos(a)+.37*rise+.12))
        scale=r.uniform(8.2,15.2)*(1.11-.26*f)*(1. if not young else .78)
        leaf(axis(f),d,r.choice(traces['leaves']),scale,r.uniform(-.86,.86),r.uniform(.074,.185),
             max(.05,min(.98,tone+r.uniform(-.093,.104))),r.random(),.34+.24*f+.10*young+r.uniform(-.09,.09))
for young in [False,True]:
    for variant in range(2 if young else 3):
        asset_key=('wall_crown46_' if young else 'wall_spray46_')+str(variant)
        for lod in range(3):
            pts=[];faces=[];st=[];meta=[]
            r=random.Random(460041+variant+701*int(young))
            if young:
                # A double row of unequal height. Spread across the full bay without a hard cut.
                for j in range(44):
                    y=-145+290*(j+r.random()*.45)/44
                    h=24.+6.*sin(.042*y+variant)+r.uniform(-4.,8.)
                    bush(r,y,-7.,r.uniform(-.52,.52),h,r.uniform(6.,15.),r.randint(7,11),True)
            else:
                # Coherent islands of last year's growth and smaller new tips.
                # Strongest around eye height; the fine texture remains visible in the clearings.
                for row in range(13):
                    for col in range(10):
                        y=-140.+31.1*col+r.uniform(-5.,5.)
                        z=4.+row*30.3+r.uniform(-3.,9.)
                        wave=.53+.31*sin(y*.055+z*.016+variant)+.12*cos(z*.077-y*.033)
                        if r.random()>(.77+.22*wave if row<9 else .32+.47*wave):continue
                        heading=r.uniform(-.94,.94)*min(1.,(150.-abs(y))/32.)
                        bush(r,y,z,heading,r.uniform(25.,42.),r.uniform(6.4,11.3)+2.8*wave,r.randint(9,14),False)
            p=np.asarray(pts)
            # Scale the whole branch envelope, never delete edge leaves or clip triangles.
            p[:,1]*=(1.578 if not young else 1.494)/max(abs(p[:,1]))
            tri=np.asarray(faces)
            name=('Crown' if young else 'Spray')+str(variant)+('_L'+str(lod) if lod else '')
            emit(name,p,tri,np.asarray(st)[tri],np.asarray(meta)[tri.ravel()])
