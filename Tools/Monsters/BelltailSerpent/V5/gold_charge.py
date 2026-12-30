"""A true capsule mesh for instanced golden hammer motes. Local Z points inward."""
import sys,math,bpy
from phase4 import HERE,BATCH,DEST
sys.path.insert(0,str(HERE.parent/'V4'))
import shriek_mesh as io
from math import pi,sin,cos

def surface(level):
    verts=[];faces=[];uv=[]
    sides=[10,8,6][level]
    steps=[4,3,2][level]
    for band,radius,shaft in [(0,1.25,4.4),(1,2.5,4.45)]:
        # Cap both ends without degenerate pole quads. The outer layer is
        # translucent, the central gold filament has a denser rounded tip.
        rings=[]
        for sign in (-1,1):
            for j in range(steps):
                theta=pi*.5*(j-steps+1 if sign<0 else j)/steps
                rings.append((radius*cos(theta),shaft*sign+radius*sin(theta)))
        base=len(verts)
        for i,(r,z) in enumerate(rings):
            for k in range(sides):
                angle=2*pi*k/sides
                verts.append((r*cos(angle),r*sin(angle),z))
                uv.append((2*band+.5+.5*z/(shaft+radius),.5+.45*sin(angle)))
                if i:
                    prev=base+(i-1)*sides
                    a=prev+k;b=prev+(k+1)%sides
                    faces.append((a,b,b+sides,a+sides))
        for sign in (-1,1):
            idx=len(verts)
            verts.append((0.,0.,sign*(radius+shaft)))
            uv.append((band*2.+(sign+1.)*.5,.5))
            row=base if sign<0 else base+(len(rings)-1)*sides
            for k in range(sides):
                a=row+k;b=row+(k+1)%sides
                faces.append((idx,b,a) if sign<0 else (idx,a,b))
    name=io.NAME+(f'_LOD{level}' if level else '')
    data=bpy.data.meshes.new(name+'_Shell')
    data.from_pydata(verts,[],faces)
    data.update()
    layer=data.uv_layers.new(name='Capsule')
    for loop in data.loops:layer.data[loop.index].uv=uv[loop.vertex_index]
    for poly in data.polygons:poly.use_smooth=True
    obj=bpy.data.objects.new(name,data)
    bpy.context.scene.collection.objects.link(obj)
    return obj

def build():
    io.BATCH=BATCH
    io.SOURCE=DEST/'Surface'
    io.NAME='SM_BT5_GoldCapsule'
    io.surface=surface
    io.build()
    # The shared surface exporter estimates quad counts. These caps are fans.
    from phase4 import save,OUT
    result=[]
    for obj in bpy.context.scene.objects:
        if obj.type=='MESH':
            result.append(dict(name=obj.name,triangles=sum(len(p.vertices)-2 for p in obj.data.polygons)))
    save(OUT/'mesh.json',result)
