"""Layered hedgerow: centimetres in local UE space, outward normal -X.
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

# Keep the entire plant together across bay boundaries. Tilt leaves towards the
# light while preserving the silhouette and attachment on the parent shoot.
r=random.Random(480671);rf=r.uniform
plants=[[],[],[]]
def tuft(y,z,heading,width,length,power,droop=False):
    cell=max(0,min(2,int((y+480.)//320.)))
    sprigs=[]
    count=max(3,int(width/13.8))
    drift=rf(-.18,.18)
    hue=rf(.12,.88)
    for i in range(count):
        fan=((i+rf(.04,.96))/count-.5)
        theta=heading+fan*rf(.86,1.35)+rf(-.18,.18)
        reach=length*rf(.73,1.16)*(1.-.38*abs(fan))
        root=y+fan*width*.62*cos(heading),z-fan*width*.62*sin(heading)
        bow=rf(-.27,.27)*reach
        depth=rf(6.,12.)*power*(1.03-abs(fan)*.62)
        g=rf(.015,.125)
        def axis(t):
            off=bow*sin(pi*t)
            a=root[0]+reach*sin(theta)*t+off*cos(theta)+drift*reach*t*t
            h=root[1]+reach*cos(theta)*t-off*sin(theta)-g*reach*t*t
            # Root embedded in backing. Leave a soft transition to V46 on outer ends only.
            fade=min(1.,max(.0,(474.-abs(a))*.03))
            return Vec((-11.6-(4.2+depth*fade)*(1.-math.exp(-6.*t))+2.1*sin(5.*t),a,h))
        axispts=[axis(j/7) for j in range(8)]
        if max(abs(p.y) for p in axispts)>465. or min(p.z for p in axispts)<15. or max(p.z for p in axispts)>905.:continue
        ls=[]
        ph=rf(.24,2.72)
        bright=rf(-.135,.135)
        size=rf(11.,16.8) if not droop else rf(12.,17.8)
        cnt=max(7,round(reach/4.4))
        for j in range(cnt):
            t=.21+.78*(j+r.random()*.6)/cnt
            basept=axis(t)
            if basept.x>-16.2:continue
            a=ph+j*2.399963
            # The lighter tips follow the shoot. Older leaves fan sideways and down.
            side=.92*math.sin(a)
            end=.32+.51*t+.19*cos(a)
            sy=side*cos(theta)+end*sin(theta)
            sz=end*cos(theta)-side*sin(theta)-(.42 if droop else .29)+.07*t
            direction=Vec((-rf(.09,.36),sy,sz)).normalized()
            ll=size*rf(.84,1.16)*(1.13-.34*t)
            level=max(.05,min(.96,hue+.34*(t-.54)+bright+rf(-.056,.056)))
            light=max(.08,min(.97,.11+.033*(-basept.x-15.7)+.27*t+rf(-.095,.095)))
            ls.append((basept,direction,r.choice(traces['leaves']),ll,rf(-.68,.68),rf(.056,.154),level,rf(0.,1.),light))
        if ls:sprigs.append((axispts,ls))
    plants[cell]+=sprigs

# Crown-fed pendants, old climbing fans and broad overlapping shelves are
# interleaved, with real clearings between them. No grid of identical pads.
for y,z,a,size in [(-380,164,-.43,111),(-309,300,.42,127),(-195,400,1.,95),
                   (-127,128,.28,88),(36,206,-.43,104),(148,300,.52,105),
                   (261,385,.95,91),(342,150,.21,115),(381,472,-.08,90)]:
    for k in range(3):
        tuft(y+rf(-23,23),z+rf(-28,28),a+rf(-.85,.85),size*.66,rf(48,90),rf(1.,1.5))
for side in (-1,1):
    for _ in range(34):
        y=side*rf(0.,443.)
        z=rf(32.,652.)
        if .4*sin(y*.029+z*.008)+.32*cos(z*.026-y*.011)<-.4:continue
        tuft(y,z,rf(-1.26,1.26),rf(48,91),rf(42,88),rf(.7,1.22))
for y,z,w in [(-410,811,128),(-312,800,100),(-137,701,85),(-3,842,114),(64,772,83),(224,844,144),(349,712,90),(419,825,70)]:
    for q in range(3):
        tuft(y+rf(-32.,32.),z-71*q+rf(-38.,38.),pi+rf(-.48,.48),w*(1.-q*.2),rf(79.,137.),rf(.94,1.39),True)
# Dense, shorter, finer sprays at player height.
for k in range(24):
    tuft(-440.+k*38.+rf(-13.,13.),rf(30,211),rf(-1.3,1.3),rf(42,73),rf(27,56),rf(.6,1.04))

# Orthographic footprint and shelter. Surface data only, no baked light direction.
N=1024
acc=np.zeros((N,N),np.float32)
hueSum=acc.copy();zmax=acc.copy()
leafcount=0
for group in plants:
    for path,ls in group:
        for pt,d,item,L,roll,curl,tint,rank,light in ls:
            c=pt+d*L*.47
            leafcount+=1
            x=(c.y+480.)*N/960.; y=(960.-c.z)*N/960.; s=L*.78*N/960.
            x0=max(0,int(x-s));x1=min(N,int(x+s+2))
            y0=max(0,int(y-s));y1=min(N,int(y+s+2))
            if x1<=x0 or y1<=y0:continue
            fy,fx=np.ogrid[y0:y1,x0:x1]
            v=np.maximum(0.,1.-(((fy-y)*.89)**2+(fx-x)**2)/(s*s))
            a=acc[y0:y1,x0:x1];a+=v*v
            hueSum[y0:y1,x0:x1]+=v*v*tint
            h=zmax[y0:y1,x0:x1];np.maximum(h,v*(.18+.86*light),out=h)
def smooth(a,r):
    for axis in (0,1):
        p=np.pad(a,((r,r+1),(0,0)),mode='edge')
        c=p.cumsum(axis=0,dtype=np.float64)
        a=((c[2*r+1:]-c[:-2*r-1])/(2*r+1)).T
    return a
ambient=smooth(smooth(acc,11),8)
a=1.-np.exp(-1.32*acc-.41*ambient)
b=np.clip(.69*zmax+.31*(1.-np.exp(-ambient)),0.,1.)
c=np.clip((hueSum+.01)/(acc+.02),0.,1.)
# Store a lossless uncompressed top-left TGA in BGR order for the UE importer.
import struct
packed=np.clip(np.stack([c,b,a],axis=2)*255.+.5,0.,255.).astype('uint8')
(src/'T_HM_A48_Cover.tga').write_bytes(struct.pack('<BBBHHBHHHHBB',0,0,2,0,0,0,0,0,N,N,24,32)+packed.tobytes())
print('HM48 leaves',leafcount,'shoots',list(map(len,plants)),flush=True)
def leaf(root,direction,item,length,roll,curl,tint,keep,material_age):
    if keep+.26*(material_age-.5)<(0.,.19,.49,.73)[lod]:return
    length*= (1.,1.06,1.25,1.52)[lod]
    d=direction.normalized()
    unit=Vec((-1,.06,.24)).cross(d)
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
        u=(q[0]-baseUV[0])*size*.90
        fraction=max(0.,min(1.,(baseUV[1]-q[1])*size/length))
        v=length*fraction
        tip=length*curl*sin(fraction*pi)-.23*abs(u)
        co=hub+d*v+side*u+normal*(tip+(.028*length if ridge else 0.))
        co.z-=length*.085*fraction*fraction
        # Per-leaf pigmentation and fold occlusion are independent of screen distance.
        light=min(.985,max(.115,material_age+.12*fraction-.12*abs(u)/length))
        return point(co,(q[0]/W,1.-q[1]/H),(tint,1.-light))
    n=(14,9,7,5)[lod];mid=vertex(item['center'],True)
    ring=[vertex(item['edge'][round(j*32/n)%32]) for j in range(n)]
    for j in range(n):faces.append((mid,ring[j],ring[(j+1)%n]))

for bay,group in enumerate(plants):
    asset_key='wall48_leaf_'+str(bay)
    for lod in range(4):
        pts=[];faces=[];st=[];meta=[]
        for path,ls in group:
            if lod<3:
                indices=((0,1,2,3,4,5,6,7),(0,2,4,6,7),(0,3,5,7))[lod]
                stem([path[i] for i in indices],.41 if lod==0 else .34)
            for spec in ls:leaf(*spec)
        tri=np.asarray(faces)
        label='Spray'+str(bay)+('_L'+str(lod) if lod else '')
        emit(label,np.asarray(pts),tri,np.asarray(st)[tri],np.asarray(meta)[tri.ravel()])
