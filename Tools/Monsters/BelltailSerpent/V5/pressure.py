"""Roar V5. Sculpted moving shock and intake, one material section each."""
from math import sin,cos,pi,radians
import bpy,sys,random,json
from phase3 import HERE,BATCH,DEST,OUT,save
sys.path.insert(0,str(HERE.parent/'V4'))
import shriek_mesh as io

def surface(level):
    verts=[];uv=[];faces=[]
    def skin(n,m,band,at):
        for j in range(m+1):
            for i in range(n+1):
                u,w=i/n,j/m
                verts.append(at(u,w))
                uv.append((2.*band+u,1.-w))
                if i and j:
                    k=len(verts)-1
                    faces.append((k-n-2,k-n-1,k,k-1))
    def polar(u,r,z):
        a=radians(72)*(u-.5)
        return r*cos(a),r*sin(a),z
    n=[120,68,36][level]
    if io.NAME.endswith('Crest'):
        # A hollow, curled bow. The waist passes through the gameplay arc.
        # Two shoulders sweep back from a thin, sharp leading ridge.
        def arc(u,w):
            h=2*w-1
            curl=sin(pi*u)
            crown=(1+.075*sin(29*u)+.046*cos(17*u))*(.63+.37*curl)
            return polar(u,100-h*h*(17.+6.*curl+3*sin(25*u+h)),
                         h*(124*crown if h>0 else 100.))
        skin(n,[18,12,8][level],0,arc)
        # Rolling, separated edges. Their profiles fold over an air pocket.
        for j in range([8,6,4][level]):
            def vortex(u,w):
                a=(j+.07+.88*u)/[8,6,4][level]
                phase=pi*(w*.94+u*.54)+j*1.73
                size=sin(pi*u)**.76
                return polar(a,87.+9.*size*cos(phase)-8*w,
                             (8+49*cos(j*1.8+u*2.1))+(15+26*size)*sin(phase))
            skin([22,16,10][level],[6,4,3][level],1,vortex)
        def floor(u,w):
            fold=.55+.28*sin(u*15)+.17*cos(u*54)
            return polar(u,100-w*(17.+8.*fold),-100.+(1.-(1.-w)**2)*(31+49*fold))
        skin(n,[6,4,3][level],2,floor)
        gen=random.Random(301224)
        for j in range([96,52,22][level]):
            q=gen.uniform(.015,.985);r=gen.uniform(74,98)
            h=gen.uniform(-95,-51) if j%5 else gen.uniform(-54,70)
            s=gen.uniform(.34,1.05);tilt=gen.uniform(-2,2)
            def grit(u,w):
                return polar(q+.009*s*(w-.5),r+s*(u-.5)*4,h+s*((w-.5)*4+(u-.5)*tilt))
            skin(1,1,3,grit)
        # Torn upper and lower crests, irregular gaps preserve sight of the head.
        for side in [-1.,1.]:
            for j in range([5,4,3][level]):
                def ribbon(u,w):
                    a=(j+.045+.91*u)/[5,4,3][level]
                    z=(52+11*sin(a*18+side)+17*cos(a*9-u))*side
                    return polar(a,95.-13.*w,z+(w-.5)*(12+27*sin(pi*u))*side)
                skin([22,14,8][level],3,4,ribbon)
    else:
        # Open throat, rolling annulus and broken filaments. Forward X is 100 cm.
        def horn(u,w):
            a=w*2*pi
            r=(10.+44*u**1.32)*(1+.045*sin(5*a-7*u))
            return 100*u,r*cos(a),r*.82*sin(a)
        skin([24,16,10][level],n,0,horn)
        for j in range([12,8,5][level]):
            def vane(u,w):
                phase=j*2*pi/[12,8,5][level]
                a=phase+u*1.78+.20*sin(phase+u*5)+(w-.5)*(.07+.38*sin(u*pi))
                r=13+u*(38+13*sin(phase+4*u))+w*6
                return (6+u*88),r*cos(a),r*.81*sin(a)
            skin([23,15,10][level],2,1,vane)
        for j in range(2):
            def lip(u,w):
                a=u*2*pi
                t=w*pi*1.48
                r=15+j*10+sin(t)*5+sin(a*3+j)*1.2
                return (12.+j*19.+cos(t)*6),r*cos(a),r*.81*sin(a)
            skin(n,[6,4,3][level],2,lip)
    name=io.NAME+(f'_LOD{level}' if level else '')
    data=bpy.data.meshes.new(name+'_Air')
    data.from_pydata(verts,[],faces)
    data.update()
    layer=data.uv_layers.new(name='Pressure')
    for loop in data.loops:layer.data[loop.index].uv=uv[loop.vertex_index]
    for poly in data.polygons:poly.use_smooth=True
    obj=bpy.data.objects.new(name,data)
    bpy.context.scene.collection.objects.link(obj)
    return obj

def build():
    io.BATCH=BATCH
    io.SOURCE=DEST/'Surface'
    io.surface=surface
    records={}
    for name in ['SM_BT5_RoarCrest','SM_BT5_Throat']:
        io.NAME=name
        io.build()
        records[name]=json.loads((OUT/'mesh.json').read_bytes())
    save(OUT/'mesh.json',records)
