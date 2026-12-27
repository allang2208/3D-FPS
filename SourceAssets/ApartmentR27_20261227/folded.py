"""Rolled cotton hems with two-arc pile along the profile. R26 mounts and contact fields retained."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from stage import *
if r.name!='ApartmentR27_20261227':raise RuntimeError('Wrong authoring root')
sys.path.insert(1,str(old))
from second_fit import *
from yarn_export import pack
from random import Random
tuft=Random(2746)
def looped(p,t,n,b,role):
    # Variable fleck lengths (centimetres). Two short curved ribbons, embedded at both ends.
    p=Vector(p)-n*.022
    w=tuft.uniform(.033,.061)
    size=tuft.uniform(.095,.214)
    f=tuft.uniform(-.054,.054)
    h=tuft.uniform(.091,.205)
    q=p+n*h+t*f
    a=p-t*size*.52;d=p+t*size*.49
    for a0,a1 in ((a,q),(q,d)):
        a2=a0-b*w
        a3=a1-b*w*.71
        verts=[a2,a3,a1+b*w*.71,a0+b*w]
        if (a3-a2).cross(b).dot(n)<0:verts.reverse()
        face(verts,role,True)

X=(1,0,0);Y=(0,1,0);Z=(0,0,1)
def skip(k,mat,v):
    if k=='BenchWorks' and mat in ['Trim','Seam','Saddle'] and v.z>41:return True
    if k=='Exercise' and v.y<-2234 and -216.<v.x<-181 and v.z>13.35 and mat in ['Terry','Indigo']:return True
    if k=='Flywheel' and mat=='Seam':return True
    return False
def adjust(k,tag,v):
    a,b,c=v
    if k=='Exercise' and tag in ['GraphiteGrip','Foam'] and a<-218:
        # Deflection from the two mat compression bands.
        core=min([-273,-250,-227],key=lambda d:abs(d-a))
        f=1.-.028*(exp(-((c-24.8)/3.6)**2)+exp(-((c-63.98+5*(core+273)/23)/3.6)**2))
        return (core+(a-core)*f,-2240+(b+2240)*f,c)
    return v
def terry(x,y,z,w,d,h,m,phase):
    # Wrapped 2-ply section. Each ply carries a double woven stripe over the roll.
    # The depth of the rolled hem is tapered at the corners; quarter-wave compression between plies.
    samples=[-1.,-.971,-.911,-.824,-.798,-.745,-.688,-.666,-.591,-.39,-.214,0.,.19,.44,.591,.666,.688,.745,.798,.824,.911,.971,1.]
    for ply in range(2):
        def coord(u,v,k,lip=0.):
            soft=exp(-((abs(u)-.965)/.049)**2)
            outer=exp(-((abs(u)-1.)/.087)**2)
            warp=sin(3.32*u+phase+v*2.15)
            ridge=.19*cos(4.*u+v*3.1+phase)+.147*sin(u*13.6+phase+v*.97)+.088*sin(4.85*v+phase-2.*u)
            bead=.095*exp(-((abs(u)-.813)/.041)**2)+.064*exp(-((abs(u)-.685)/.038)**2)
            fold=.181*sin(8.3*v+phase)+.109*cos(12.46*v+2.14*phase)+.116*sin(4.8*v+phase*1.63)
            curl=(.16+.048*ply)*cos(v*9.14+phase)*abs(u)**4
            return (x+w*.5*u+.21*warp+.23*ply*sin(phase)+.21*v*cos(phase)+outer*(.32*cos(6*v+phase)+.28*sin(11*v+1.3*phase)+.29*k),
                    y+v*(d*.5-.82*outer-abs(ply)*.13+lip)+.29*sin(4.1*u+phase+ply*.29)+ply*.39*sin(phase+1.24)+.19*cos(u*9.33+phase),
                    z+h*(.24+.487*ply+.255*k*(1.-.181*soft-.088*outer))+.72*ridge+bead*k+.076*warp*ply+fold+curl*k)
        # Starting at the cut edge (positive Y), around the top, across the return and back under.
        shape=[(1.,0.),(.991,.511),(.967,.831),(.91,.969),(.81,1.),(.39,1.),(0.,.994),(-.43,1.),(-.839,.991),(-.949,.789),(-.992,.456),(-1.,0.),(-.985,-.63),(-.93,-.93),(-.65,-1.),(.0,-1.),(.75,-1.),(.952,-.84),(.989,-.56)]
        rings=[[coord(a,v,k) for v,k in shape] for a in samples]
        for j,(a,b) in enumerate(zip(rings,rings[1:])):
            f=abs((samples[j]+samples[j+1])*.5)
            role=('Terry' if m=='Baltic' else ('Indigo' if phase<1. else 'Baltic')) if .742<f<.799 or .666<f<.688 else m
            for i in range(len(shape)):
                face([a[i-1],a[i],b[i],b[i-1]],role,True)
        # Place small groups of loops over the curved upper return. No additional material slot.
        edges=[(1,2),(2,3),(3,4)] if ply else [(1,2),(2,3)]
        for i in range(29 if ply else 12):
            j=tuft.randrange(len(samples)-1)
            stretch=tuft.uniform(.03,.96)
            u=samples[j]*(1.-stretch)+samples[j+1]*stretch
            if .64<abs(u)<.83:continue
            a,b=edges[tuft.randrange(len(edges))]
            left=Vector(rings[j][a]).lerp(Vector(rings[j][b]),.63)
            right=Vector(rings[j+1][a]).lerp(Vector(rings[j+1][b]),.63)
            p=left.lerp(right,stretch)
            t=(right-left).normalized()
            across=(Vector(rings[j][b])-Vector(rings[j][a])).normalized()
            n=across.cross(t).normalized()
            looped(p,t,n,across,m)
        # Folded outer return, smoothly rounded and tensioned along the piping.
        # Replace the former single flat end cap with a closed, stitched profile.
        depth=d
        profile=sorted(set([a for a,k in shape]+[-.92,-.881,-.846,-.802,-.71,-.68,-.655,-.62,-.55,-.48,-.29,-.14,-.06,.11,.24,.34,.515,.62,.655,.68,.71,.753,.777,.799,.852,.87,.894,.927]))
        def line(v,top):
            outline=shape[:12] if top else shape[11:]+[shape[0]]
            for p,q in zip(outline,outline[1:]):
                if min(p[0],q[0])<=v<=max(p[0],q[0]):
                    ratio=(v-p[0])/(q[0]-p[0])
                    i0=shape.index(p);i1=shape.index(q)
                    return Vector(rings[-1][i0]).lerp(Vector(rings[-1][i1]),ratio)
        def foldrim(v,t):
            high=line(v,True);low=line(v,False)
            span=min(1.,(high-low).length*.57)
            p=low.lerp(high,t)
            p.x+=span*(.47*sin(pi*t)**.68+.043*sin(12.1*v+phase+2.*t)*sin(pi*t))
            p.z+=span*(.076*sin(8.4*v+phase+t)+.071*sin(18.71*v+phase))*sin(pi*t)
            return p
        for i in range(len(profile)-1):
            v,q=profile[i:i+2]
            edge_dist=abs(.5*(v+q))
            tape=.655<edge_dist<.681 or .846<edge_dist<.872
            steps=[0.,.12,.245,.50,.725,.86,1.]
            for a,b in zip(steps,steps[1:]):
                points=[foldrim(v,a),foldrim(q,a),foldrim(q,b),foldrim(v,b)]
                uv=[(yy*.005*depth,zz*.005*h)for yy,zz in ((v,a),(q,a),(q,b),(v,b))]
                if i==0:points.pop(-1);uv.pop(-1)
                if i==len(profile)-2:points.pop(2);uv.pop(2)
                face(points,('Baltic' if m!='Baltic' else 'Terry') if tape else m,True,uv)
            if -.93<v<.9:
                for j in range(2):
                    f=v+(q-v)*(.09+.48*j)
                    e=f+.32*(q-v)
                    a=foldrim(f,.227)+Vector((.023,0,0))
                    b=foldrim(e,.227)+Vector((.023,0,0))
                    V=Vector((.011,0,.044))
                    face([a-V,b-V,b+V,a+V], 'Seam' if m!='Baltic' else 'Sateen')
        # Interrupted sewn selvage on the long edge facing the laundry room.
        if x>0:
            for i in range(23):
                mid=tuft.uniform(.02,.98)
                j=tuft.choice([4,5,6,7])
                a,b=Vector(rings[-1][j]),Vector(rings[-1][j+1])
                p=a.lerp(b,mid)
                looped(p,Vector((0,1,0)),Vector((.86,0,.51)),Vector((-.48,0,.88)),m)
        for idx in (0,):
            pole=coord(samples[idx],0.,0.)
            for i,p in enumerate(rings[idx]):
                tri=[pole,rings[idx][i-1],p]
                face(tri if idx else tri[::-1],m,True)
        # Continuous lengthwise rolled hem and a narrow line of binding on the front edge.
        for i in range(len(samples)-1):
            def lip(j,k):return coord(samples[j],1.,k,.044)
            face([lip(i,-.154),lip(i,.056),lip(i+1,.056),lip(i+1,-.154)],'Seam' if m!='Baltic' else 'Herring',True)

bring('Decor',['Laundry'],lambda k,r,v:v.y>-1381.1)
def imprint(x,y,z,r,h,yaw,span,index,wear=.08):
    n=16
    def textuv(t,g):
        return (((index%4)+.027+.946*(1.-t))/4.,1.-((index//4)+.027+.946*(1.-g))/4.)
    def panel(t,g):
        a=yaw+(t-.5)*span
        peel=max(0.,1.-8.*abs(t-.99))*g**4
        R=r+.048+wear*peel
        return (x+cos(a)*R,y+sin(a)*R,z+g*h+.039*t+.05*sin(8*t)*peel)
    for j in range(n):
        for lo,hi in [(0.,.34),(.34,.84),(.84,1.)]:
            c=[(j/n,lo),((j+1)/n,lo),((j+1)/n,hi),(j/n,hi)]
            face([panel(*v)for v in c],'Imprint',True,[textuv(*v)for v in c])
start('Laundry')
for j in range(3):
    terry(66.+.54*sin(j+1),-1355.+1.52*sin(4.6*j),172.04+j*5.63,31.-j*.67,45.88-j*.49,5.67,'Baltic' if j==1 else 'Terry',j*1.9+.31)
for i,(y,h) in enumerate([(-1432.,28.),(-1412.,22.),(-1396.,22.)]):
    imprint(66.,y,172+h*.173,6.65,.445*h,(-.091,.063,.17)[i],1.78,1+i)
    for j in range(3):
        angle=j*2.4
        cylinder(66.+cos(angle)*3.,y+sin(angle)*3.,172.+h*.92,.144,.124,'NickelWorn',7)
emit(base/'BoundSource','CottonEdge.blend')
pack('Bound','DobbyEdge')
