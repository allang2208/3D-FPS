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

# Keep the entire plant together together inside each planting. Tilt leaves towards the
# light while preserving the silhouette and attachment on the parent shoot.
r=random.Random(490671+variant*15401);rf=r.uniform
plants=[[]]
def tuft(y,z,heading,width,length,power,droop=False):
    cell=0
    sprigs=[]
    count=max(3,round(width/14.8))
    drift=rf(-.18,.18)
    hue=rf(.12,.88)
    for i in range(count):
        fan=((i+rf(.04,.96))/count-.5)
        theta=heading+fan*rf(.86,1.35)+rf(-.18,.18)
        reach=length*rf(.73,1.16)*(1.-.38*abs(fan))
        root=y+fan*width*.62*cos(heading),z-fan*width*.62*sin(heading)
        bow=rf(-.27,.27)*reach
        depth=rf(6.,11.6)*power*(.76 if narrow else 1.)*(1.03-abs(fan)*.62)
        g=rf(.015,.125)
        def axis(t):
            off=bow*sin(pi*t)
            a=root[0]+reach*sin(theta)*t+off*cos(theta)+drift*reach*t*t
            h=root[1]+reach*cos(theta)*t-off*sin(theta)-g*reach*t*t
            # Curve shoots back along the edge. No chopped polygons, protruding joints or visible end sheets.
            limit=half-(13. if narrow else 16.)
            start=limit-(11. if narrow else 21.)
            if abs(a)>start:a=math.copysign(start+(limit-start)*math.tanh((abs(a)-start)/(limit-start)),a)
            fade=min(1.,(.34 if narrow else .47)+(half-abs(a))*.012)
            return Vec((-11.6-(4.2+depth*fade)*(1.-math.exp(-6.*t))+2.1*sin(5.*t),a,h))
        axispts=[axis(j/7) for j in range(8)]
        if abs(root[0])>half-5 or min(p.z for p in axispts)<15. or max(p.z for p in axispts)>905.:continue
        ls=[]
        ph=rf(.24,2.72)
        bright=rf(-.135,.135)
        size=(rf(10.3,15.9) if not droop else rf(11.7,16.7))*(.88 if narrow else 1.)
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
            # Reserve the worst-case radius of the coarse LOD, including its petiole.
            clearance=half-abs(basept.y)
            if clearance<27 and basept.y*direction.y>0:direction.y*=-.78;direction.normalize()
            if clearance<19:ll=min(ll,clearance*.87)
            ll=min(ll,basept.z*.56)
            level=max(.05,min(.96,hue+.34*(t-.54)+bright+rf(-.056,.056)))
            light=max(.08,min(.97,.11+.033*(-basept.x-15.7)+.27*t+rf(-.095,.095)))
            ls.append((basept,direction,r.choice(traces['leaves']),ll,rf(-.68,.68),rf(.056,.154),level,rf(0.,1.),light))
        if ls:sprigs.append((axispts,ls))
    plants[cell]+=sprigs


# Use long plumes, low spreading fans, sparse young runs and saddle-shaped
# masses. Irregular spacing and a mix of ages hold together across LODs.
if not narrow:
    anchors=[
      [(-102,120,-.62),(-35,255,.7),(69,300,.54),(44,493,-.75)],
      [(85,145,.2),(-53,118,.34),(-83,346,-.2),(-21,533,1.19)],
      [(-74,82,.75),(72,212,-.04),(41,355,-.64),(-103,467,.57)],
      [(28,117,.09),(-98,207,-.23),(73,407,.95),(-59,480,-.62)],
      [(112,128,-.4),(-31,236,.89),(-86,300,1.12),(4,448,.52)],
      [(-100,107,.29),(14,197,-.72),(82,260,.42),(64,479,-1.1)]][variant]
    for y,z,a in anchors:
        for j in range(3):
            tuft(y+rf(-21,21),z+rf(-22,22),a+rf(-.82,.82),rf(52,82),rf(43,85),rf(.98,1.38))
    for j in range(17):
        tuft(rf(-138,138),rf(24,623),rf(-1.32,1.32),rf(49,76),rf(38,73),rf(.76,1.23))
    for start in [-105.,0.,100.]:
        y=start+rf(-30,30); z=rf(670,842)
        for q in range(r.choice([2,3,4])):
            tuft(y+rf(-23.,23.),z-73*q+rf(-13.,13.),pi+rf(-.43,.43),rf(62,116)-q*9,rf(79.,128.),rf(.92,1.31),True)
    for j in range(10):
        tuft(-139.+j*31.+rf(-13,13),rf(24.,189.),rf(-1.25,1.25),rf(36,67),rf(29,59),rf(.66,1.08))
else:
    for j in range(17):
        dr=j>10
        tuft(rf(-36.,36.),26.+j*49+rf(-9.,18.),(pi if dr else 0.)+rf(-.63,.63),rf(44,71),rf(40,81),rf(.81,1.13),dr)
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
            x=(c.y+half)*N/960.; y=(960.-c.z)*N/960.; s=L*.78*N/960.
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
# Resample our generated coverage into one guarded atlas column.
columns.append(packed[:,np.linspace(0,round(half*2*N/960.)-1,256).astype('i')])
details.append(dict(index=variant,leaves=leafcount,stems=len(plants[0]),width=2*half))
print('HM49 shoots',details[-1],flush=True)
def leaf(root,direction,item,length,roll,curl,tint,keep,material_age):
    if keep+.30*(material_age-.5)<(.035,.31,.64,.844)[lod]:return
    length*= (1.,1.105,1.32,1.56)[lod]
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
        tip=length*curl*sin(fraction*pi)-.202*abs(u)
        co=hub+d*v+side*u+normal*(tip+(.028*length if ridge else 0.))
        co.z-=length*.085*fraction*fraction
        # Per-leaf pigmentation and fold occlusion are independent of screen distance.
        light=min(.985,max(.115,material_age+.12*fraction-.12*abs(u)/length))
        return point(co,(q[0]/W,1.-q[1]/H),(tint,1.-light))
    n=(20,10,7,5)[lod];mid=vertex(item['center'],True)
    def contour(j):
        edges=item['edge']
        k=round(j*32/n)%32
        if lod>0 or k in (0,16):return edges[k]
        return [.74*edges[k][a]+.13*(edges[k-1][a]+edges[(k+1)%32][a]) for a in range(2)]
    ring=[vertex(contour(j)) for j in range(n)]
    for j in range(n):faces.append((mid,ring[j],ring[(j+1)%n]))

for bay,group in enumerate(plants):
    asset_key='wall49_leaf_'+str(variant)
    for lod in range(4):
        pts=[];faces=[];st=[];meta=[]
        for path,ls in group:
            if lod<2:
                indices=((0,1,2,3,4,5,6,7),(0,2,4,6,7),(0,3,5,7))[lod]
                stem([path[i] for i in indices],.41 if lod==0 else .34)
            for spec in ls:leaf(*spec)
        tri=np.asarray(faces)
        label='Spray'+str(variant)+('_L'+str(lod) if lod else '')
        meshpos=np.asarray(pts)
        # Scale a whole spray by at most the amount required by the joint.
        meshpos[:,1]*=min(1.,(half-1.15)*.01/np.max(abs(meshpos[:,1])))
        emit(label,meshpos,tri,np.asarray(st)[tri],np.asarray(meta)[tri.ravel()])
