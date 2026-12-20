"""Cuiying fisherman, Jason reference space in centimetres. Coordinates are in the NPC mesh basis, +Y toward the viewer."""
from measure_pattern import *
from PIL import Image
from scipy.ndimage import gaussian_filter
from scipy.interpolate import CubicSpline
import math,os
from math import cos,sin,pi,sqrt
dst=Path(os.getenv('FPSGAME_SOURCE_ASSETS','F:/FPSGAMEData/ArtProduction/SourceAssets'))/'WorldGeneration/FishingCabin'/w.name
dst.mkdir(exist_ok=True,parents=True)
P=2*pi
# These dyes are laid out in a 4x4 swatch texture. Local surface UVs stay clear of adjacent islands.
palette={'flax':'aa8153','hemp':'93623b','light':'ead29b','oak':'724226','leather':'4f2b1b','line':'302422','rim':'7a4f36','rattan':'99683a',
         'rush':'b68c60','rust':'6f3025','ox':'4f241f','cork':'e45c2a','bone':'f3deab','blue':'18343f','seam':'102e36','boot':'473326'}
rng=np.random.default_rng(20261220)
def atlas():
 tex=np.zeros((1024,1024,3),np.uint8)
 y,x=np.indices((256,256))
 for i,(mat,hexv) in enumerate(palette.items()):
    col=np.array(list(bytes.fromhex(hexv)),float)
    dust=rng.normal(0,1,x.shape)
    cloud=gaussian_filter(dust,9,mode='wrap')
    streak=gaussian_filter(dust,(4.5,.7) if mat not in ('rush','rattan','oak') else (.7,5.),mode='wrap')
    f=1.+.022*cloud/cloud.std()+.04*streak/streak.std()+.047*dust
    if mat in ('hemp','flax','rust','blue','ox'):
        f+=.048*np.sin(x*P/4)*np.sin(y*P/3)+.02*np.sin(x*P/2.5)
    tex[(i//4)*256:(i//4+1)*256,(i%4)*256:(i%4+1)*256]=np.clip(col*f[:,:,None],0,255)
 Image.fromarray(tex).save(dst/'T_FC_Tackle.png')
atlas()
slots=['Linen','Twill','Apron','Saddle','Boot','Sole','Brass','Thread','Tackle']
verts=[];tri=[];nrm=[];uv=[];wt=[];ids=[]
def bindings(p,group):
 if isinstance(group,str):return [[q.idx[group],1.]]
 if callable(group):return group(p)
 return group
def spine(p):
 z=p[2];g=np.interp(z,[88,95,101,110,118,136,151,159],[1,2,3,4,5,6,6.48,7])
 a=int(g)
 return [[a,round(1-g+a,6)],[a+1,round(g-a,6)]] if g-a>1e-4 else [[a,1]]
def belt(p):
 return [[1,.72],[2,.22],[3,.06]]
def finish(points,rows,cols,color,group,facesign=1,close=False,twoside=False):
 # Input is a surface ordered by rings. UE triangles wind clockwise viewed from outside.
 pts=np.asarray(points,float).reshape((rows,cols,3));sgn=facesign
 du=np.gradient(pts,axis=1);dv=np.gradient(pts,axis=0)
 if close:du[:,0]=du[:,-1]=pts[:,1]-pts[:,-2]
 N=np.cross(du,dv)*sgn
 N/=np.maximum(1.e-10,np.linalg.norm(N,axis=2,keepdims=True))
 start=len(verts)
 for j,row in enumerate(pts):
    for i,p in enumerate(row):
        pigment=color(i,j) if callable(color) else color
        off=list(palette).index(pigment)
        index=off%4; layer=off//4
        uv.append([(index+.04+.92*i/(cols-1))*.25,(layer+.04+.92*j/(rows-1))*.25])
        verts.append(p);nrm.append(N[j,i]);wt.append(bindings(p,group))
        if i==cols-1 or j==rows-1:continue
        a=start+j*cols+i;d=a+cols
        for face in [[a,d,a+1],[a+1,d,d+1]]:
            tri.append(face if sgn==1 else face[::-1])
def rings(rows,cols,fn,color,group='pelvis',sign=1):
 finish([fn(P*i/cols,j/(rows-1)) for j in range(rows) for i in range(cols+1)],rows,cols+1,color,group,sign,True)
def tube(points,rad,color,group=belt,n=7,loop=False,guide=(0.,1.,0.)):
 c=vec(points)
 if loop:c=np.concatenate([c,c[:1]])
 out=[]
 for i,p in enumerate(c):
    t=unit(c[(i+1)%(len(c)-1)]-c[(i-1)%(len(c)-1)]) if loop else unit(c[min(i+1,len(c)-1)]-c[max(0,i-1)])
    axis=vec(guide) if i==0 else a
    a=unit(axis-t*axis.dot(t))
    if np.linalg.norm(a)<.01:a=unit(np.cross(t,[0,0,1]))
    b2=unit(np.cross(t,a))
    r=rad(i/(len(c)-1)) if callable(rad) else rad
    rx,ry=r if isinstance(r,(list,tuple)) else (r,r)
    for th in np.linspace(0,P,n+1):out.append(p+a*(rx*cos(th))+b2*(ry*sin(th)))
 finish(out,len(c),n+1,color,group,1,True)
def path(pts,n):
 return CubicSpline(np.linspace(0,1,len(pts)),vec(pts),bc_type='natural')(np.linspace(0,1,n))
def ell(c,r,col,grp=belt,n=12,nr=7):
 rings(nr,n,lambda a,t:vec(c)+vec(r)*[cos(a)*sin(.02+t*(pi-.04)),sin(a)*sin(.02+t*(pi-.04)),-cos(.02+t*(pi-.04))],col,grp)
def ring(center,ax,ay,r,color,grp=belt,n=26,nn=6):
 tube([vec(center)+vec(ax)*cos(a)+vec(ay)*sin(a) for a in np.arange(n)*P/n],r,color,grp,nn,True,unit(np.cross(ax,ay)))
def rib(a,z,x,y,dx=0,dy=0):return vec([dx+x*cos(a),dy+y*sin(a),z])
def profile(spec,cols,color,grp=belt):
 spec=vec(spec)
 rings(len(spec),cols,lambda a,t:rib(a,*spec[round(t*(len(spec)-1))]),color,grp)
# Russet kerchief. Fold stack wraps behind the stand collar, with the fastening offset from the throat.
def scarf(a,t):
 theta=a+.08*t
 front=max(0.,sin(theta)); back=max(0.,-sin(theta))
 # The scarf follows the high shoulder seams, then drops diagonally at the neck.
 low=153.73-12.9*front**2.6-5.35*back**2+1.25*cos(theta)*front
 high=156.25-2.37*front**2-.62*back+.53*cos(theta)
 h=low+(high-low)*t
 waves=.32*sin(4*pi*t+.95*cos(2*theta))+.12*sin(6*theta+t*6)
 x=14.55-4.55*t+waves-.4*cos(theta)
 y=11.05-3.58*t+waves+3.8*front*(1-t)+1.97*front*t*t
 if t>.88:x-=(t-.88)*6.0;y-=(t-.88)*5.
 return vec([x*cos(theta),y*sin(theta)-1.15-.8*t+.72*front*(1-t),h])
rings(27,65,scarf,'rust',spine)
# Turn the neck seam in and down. A second narrow facing covers the cut edge and the original collar.
def facing(a,t):
    start=scarf(a,1.)
    inner=vec([5.15*cos(a),5.26*sin(a)-1.14,151.1-.55*sin(a)])
    k=.5-.5*cos(pi*t)
    return (1-k)*start+k*inner+vec([0.,0.,.23*sin(pi*t)-.88*sin(pi*t)**2])
rings(7,65,facing,'ox',spine)
def bridge(a,t):
    s=scarf(a,0.)
    end=vec([12.7*cos(a),10.8*sin(a)-.9,s[2]-1.2])
    return (1-t)*s+t*end
rings(3,65,bridge,'ox',spine,-1)
for u in [.0,.055,.995]:
 tube([scarf(a,u) for a in np.arange(66)*P/66],(.154 if u<.02 else .115),'ox' if u!=.055 else 'rim',spine,6,True,(0,0,1))
ell([-6.6,11.88,145.62],[2.37,2.56,2.33],'rust',spine)
for j in range(3):ring([-7.28+.67*j,11.9,145.6],(.38,2.37,-.18),(-.38,0,2.34),.26,'ox' if j==1 else 'rust',spine,17)
for j in [0,1]:
 c=path([[-6.6,12.,145.8],[-8.1-2.2*j,13.1,143.5],[-8.6-3*j,15.4,139.8],[-6.7-4.7*j,18.85,132.9+3.7*j]],11)
 tube(c,lambda t:(.40,1.7-.3*t-1.21*t**5),'rust' if j==0 else 'ox',spine,10,False,(0,1,0))
# Waxed below-knee gaiters, individual rolled welts and double leather keepers.
for sign,side in [(1,'l'),(-1,'r')]:
 def leg(p,side=side):
    a=np.clip((24-p[2])*.048,0.,.26)
    if a<.0001:return [[q.idx['calf_'+side],1.]]
    return [[q.idx['calf_'+side],float(1-a)],[q.idx['foot_'+side],float(a)]]
 def around(a,z,expand=0):
    X=np.interp(z,[14,23,32,41,45],[14.35,13.7,12.95,12.2,11.8])*sign
    Y=np.interp(z,[14,23,32,41,45],[-2.37,-2.62,-3.0,-1.68,-1.1])
    rr=np.interp(z,[14,20,23,30,36,40,44,45],[6.0,6.8,7.38,8.35,8.49,7.94,8.13,8.1])
    crease=np.clip((39-z)/16.,0.,1.)*.41*sin(1.18*z+1.7*sin(a))+.17*sin(4*a+z*.25)
    return rib(a,z,rr+.31+crease+expand,rr+1.0+crease+expand,X,Y)
 rings(22,25,lambda a,t:around(a,15.8+27.7*t-.56*cos(a)),'boot',leg)
 for z0,dz,col,ex in [(18,1.9,'leather',.7),(38.,2.1,'leather',.53),(41,3.7,'rim',.62)]:
    rings(5,26,lambda a,t:around(a,z0+dz*t-.55*cos(a),ex+.19*sin(pi*t)),col,leg)
    for z in [z0,z0+dz]:
        tube([around(a,z-.55*cos(a),ex) for a in np.arange(26)*P/26],.18,'line' if z==z0 else 'oak',leg,5,True,(0,0,1))
 rings(3,26,lambda a,t:around(a,44.7-.55*cos(a),.78-1.78*t),'leather',leg)
 for z in [19.,39.]:
    c=around(.60 if sign>0 else pi-.60,z,1.05)
    ell(c,[.49,.52,.5],'flax',leg,8,5)
 tube([around(1.08 if sign>0 else pi-1.08,z,.29) for z in np.linspace(20.2,37.3,14)],.15,'rim',leg,5)
# Double plait around the waist, and a knotted coil hanging from a saddle leather tab.
def waist(a):return vec([17.79*cos(a),1.79+15.26*sin(a),101.45+.83*sin(a-.6)+.37*cos(3*a)])
for j in range(2):
 tube([waist(a)+[.21*cos(a)*sin(47*a+j*pi),.21*sin(a)*sin(47*a+j*pi),.27*cos(47*a+j*pi)] for a in np.arange(197)*P/197],.40,'hemp' if j else 'flax',belt,6,True,(0,0,1))
def knot(t):
 a=P*t
 return vec([-12.9+5.55*cos(a),21.5+1.85*cos(a)+1.3*sin(a)-4.55*max(0.,-sin(a))**3+.25*sin(5*a),88.-9.45*sin(a)+1.15*cos(a)])
for j in range(5):
 pts=[knot(a)+vec([cos(P*a)*(.73*(j-2)),(j%2)*.66,sin(P*a)*(-.42*(j-2))]) for a in np.arange(50)/50]
 tube(pts,.54,'flax' if j%2==0 else 'hemp',belt,7,True)
 if j in [0,4]:
    a0=np.arange(175)/175
    line=[]
    for a in a0:
        phi=P*a
        c=knot(a)+vec([cos(phi)*(.73*(j-2)),(j%2)*.66,sin(phi)*(-.42*(j-2))])
        line.append(c+.51*vec([sin(37*phi)*cos(phi),cos(37*phi),-sin(37*phi)*sin(phi)]))
    tube(line,.101,'hemp',belt,4,True)
for j in range(4):ring([-12.7,16.9,96.55+j*.52],[3.72,1.5,.2],[-.51,1.4,0],.34,'leather' if j!=2 else 'rim',belt)
tube(path([[-12,13,104],[-12.6,16,103],[-12.9,17.5,99],[-13,17.8,97]],9),(.64,1.33),'leather',belt,8)
ell([-12.8,17.45,101.5],[.54,.43,.54],'light',belt)
# Three individually turned, painted floats on separate leaders. Bone pin and red cork.
for j,(x,y,z) in enumerate([(8.2,22.7,91.3),(12.25,21.9,87.2),(16.1,20.2,90.)]):
 u=vec([x,y,z]);anchor=vec([x*.9,16.85-j*1.54,102.0])
 tube(path([anchor,anchor+[0,1.4,.6],u+[-.4,-.2,5.6],u+[0,0,4.5]],11),.20,'hemp',belt,6,False,(1,0,0))
 ring(anchor+[0,0,-.2],[.83,0,.03],[0,.2,.92],.15,'flax',belt,13,5)
 tube([u+[0,0,-5.2],u+[0,0,5.1]],.22,'oak',belt)
 for lo,hi,col in [(-3.8,-1.15,'cork'),(-1.15,-.75,'line'),(-.75,1.1,'bone'),(1.1,3.8,'rust' if j!=1 else 'blue')]:
    def f(a,t):
        zz=lo+t*(hi-lo);rr=1.58*(1-(zz/4.)**2)**.74
        return u+vec([rr*cos(a),rr*sin(a),zz])
    rings(4,11,f,col,belt)
# Oval willow creel with a recessed fish door and alternating over-under courses.
def willow(x,y,z):return vec([15.3+.815*x+.579*y,-19.35+.579*x-.815*y,85.65+z-.08*x])
def rim(a,h,u=0):
 rx=np.interp(h,[-10.,-6,0,7,10,11],[11.55,13,14.42,14.08,12.8,12.8])
 ry=np.interp(h,[-10.,-6,0,7,10,11],[6.5,7.7,8.22,7.89,7.55,7.45])
 return willow((rx+u)*cos(a),(ry+u)*sin(a),h)
N=30;M=16
rings(9,40,lambda a,t:rim(a,-10.15+t*20.3,-.24),'leather',belt,-1)
for j in range(M):
    z=-9.6+j*1.24
    rings(3,2*N,lambda a,t:rim(a,z+(t-.5)*1.18,.19*cos(a*N*.5+j*pi)+.12*sin(pi*t)),['rattan','rush','rattan','hemp'][j%4],belt,-1)
for i in range(N):
    a=i*P/N
    tube([rim(a,-9.7+1.24*j,.29*(-1 if (i+j)%2==0 else 1)) for j in range(M+1)],(.34,.47),'rush' if i%3 else 'oak',belt,5,False,(.815*cos(a)+.579*sin(a),.579*cos(a)-.815*sin(a),0))
for z in [-10.,-9.05,7.8,9.,10.]:
 tube([rim(a,z,.26) for a in np.arange(36)*P/36],.62 if z in [9.,-10.] else .42,'oak' if z==9. else 'flax',belt,7,True,(0,0,1))
rings(3,32,lambda a,t:willow((.02+t*11.5)*cos(a),(.02+t*6.5)*sin(a),-10.),'oak',belt,-1)
for n in range(10):
    m=1.-n*.068
    ring(willow(0,0,10.1),willow(12.7*m,0,0)-willow(0,0,0),willow(0,7.3*m,0)-willow(0,0,0),(.30,.54),'rush' if n%2 else 'rattan',belt,30,6)
rings(3,32,lambda a,t:willow((.03+12.7*t)*cos(a),(.03+7.4*t)*sin(a),9.54),'line',belt,1)
# Hand-bound lid, two leather hangers, and buckled centre tab.
for j in [-1,1]:
 a=1.57+j*.64
 tube(path([rim(a,5,.7),rim(a,9,.9),rim(a,10.75,.1),willow(-j*6.,1.,11.2),willow(-j*6.,-6.,10.8),vec([10.-j*5.55,-10.-j*3.5,102.75]),vec([9.4-j*4.9,-7.2-j*3.5,100.7])],22),(.44,1.45),'leather',belt,8,False,(.58,-.815,0))
 ell(rim(a,6.55,1.20),[.46,.48,.49],'flax',belt,9,6)
tube(path([rim(pi/2,1.3,1.05),rim(pi/2,9,1.05),rim(pi/2,10.8,.0),willow(0,4.4,10.6)],12),(.54,1.6),'leather',belt,9,False,(.58,-.815,0))
ring(willow(0,9.34,4.5),[1.65,1.18,0],[0,0,1.6],.27,'flax',belt,14,6)
ell(willow(0,9.4,2.0),[.5,.5,.56],'flax',belt)
# Fine piping and short double stitching on the waterproof bib's top edge.
for j in [0,1]:
 tube([vec([x,16.22+1.31*min(1.,(abs(x)/5.3)**1.24),135.1-.43*j-.24*cos(x*.33)]) for x in np.linspace(-8.8,8.8,22)],.125,'rim' if j else 'seam',spine,5)
# Reinforced bib pocket following the curved centre front. Hand-stitched
# perimeter and a pierced, oxidized fish brooch inset on the left panel.
def front(x,z):
    return 17.12+.41*(abs(x)*.16)**1.6+.16*cos((z-125.)*.29)+.25*(1-min(1.,abs(x)*.14))
def pocket(u,t):
    x=u*(6.8-.36*(1-t));z=116.+10.8*t+1.3*abs(u)**3*(1-t)
    return vec([x,front(x,z)+.40*sin(t*3.14)*(1-.6*u*u),z])
finish([pocket(2*i/24-1,j/9) for j in range(10) for i in range(25)],10,25,'blue',spine,-1)
for t in [1.,.92,.0]:
 tube([pocket(x,t)+[0,.06,0] for x in np.linspace(-1,1,28)],.13,'seam' if t!=.92 else 'rim',spine,5)
for side in [-1,1]:
 tube([pocket(side,t) for t in np.linspace(.0,1.,10)],.132,'seam',spine,6)
 for t in np.linspace(.10,.88,10):
    tube([pocket(.95*side,u)+[0,.145,0] for u in [t,t+.038]],.068,'flax',spine,4)
for j in range(14):
    x=-.935+j*.135
    tube([pocket(u,.955)+[0,.18,0] for u in [x,x+.07]],.062,'flax',spine,4)
def pin(x,z):
 a=pocket((x-1.1)/6.8,(z+5.8)/10.8)
 return a+[0,.21,0]
for sgn in [-1,1]:
 tube([pin(x,sgn*1.05*sin((x+2.7)*pi/5.6)) for x in np.linspace(-2.7,2.9,14)],.105,'flax',spine,5)
tube([pin(-2.55,.0),pin(-4.25,1.),pin(-4.25,-1.),pin(-2.55,.0)],.114,'flax',spine,6)
ell(pin(1.8,.12),[.17,.13,.18],'light',spine,7,5)
for i in range(3):tube([pin(.66-i*.7,-.73),pin(.1-i*.73,.70)],.078,'rim',spine,5)
# The base shirt remains under the harness. The apron tapers more strongly below the thigh.
ix=np.load(w/'islands.npy')
pos=v.copy()
for tag in (2,3,7):
 ids=q.verts([tag]);p=v[ids];amount=np.clip((95-p[:,2])/35.,0.,1.)
 pos[ids,0]=p[:,0]*(1.-.07*amount)
 pos[ids,2]=p[:,2]+amount*(.9+.45*np.sin(p[:,0]*.19))
# Flatten loose shoulder tabs at the strap roots and gather their edge piping.
for tag in [858,877]:
 ids=np.where(ix==tag)[0];p=v[ids]
 pos[ids,2]=p[:,2]-.68
# The stock collar and both harness edges lie inside the folded scarf.
lining=np.isin(ix,[5,840,841,842,859,860,861])
weight=np.clip((v[lining,2]-146.0)/7.5,0,1)
pos[lining,2]-=2.24*weight**2*(3.-2.*weight)
out=dict(body='SK_WF2_Forearms',base='SK_WF2_Smith',slots=slots,positions=pos,vertices=verts,normals=nrm,uv0=uv,faces=tri,weights=wt,palette=palette)
(dst/'tailoring.json').write_text(json.dumps(out,default=lambda o:o.tolist(),separators=(',',':')))
print('fisher layers',len(verts),len(tri),len(pos))
