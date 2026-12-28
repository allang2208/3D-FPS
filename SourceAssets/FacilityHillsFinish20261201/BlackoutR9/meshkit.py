import bpy,bmesh,math
from math import sin,cos,pi
from mathutils import Vector
from refine_components import polish,weighted,export
from batch import *
class Kit:
    def __init__(self):
        self.v=[];self.f=[];self.materials=[];self.ids=[];self.labels=[]
    def emit(self,verts,faces,mat):
        idx=len(self.v)
        if mat not in self.materials:self.materials.append(mat)
        self.v.extend((x*.01,-y*.01,z*.01) for x,y,z in verts)
        for f in faces:
            self.f.append(tuple(i+idx for i in reversed(f)))
            self.ids.append(self.materials.index(mat))
    def loft(self,rows,mat,closed=False):
        n=len(rows[0]);faces=[]
        for j in range(len(rows)-1+int(closed)):
            for i in range(n):
                a=j*n;b=((j+1)%len(rows))*n
                faces.append((a+i,a+(i+1)%n,b+(i+1)%n,b+i))
        if not closed:
            faces.extend([list(reversed(range(n))),list(range((len(rows)-1)*n,len(rows)*n))])
        self.emit([p for r in rows for p in r],faces,mat)
    def slab(self,x0,x1,y0,y1,z0,z1,thick,mat):
        self.loft([[(x0,y0,z0+h),(x1,y0,z1+h),(x1,y1,z1+h),(x0,y1,z0+h)] for h in [-thick,0]],mat)
    def box(self,x,y,z,dx,dy,dz,mat='iron'):
        self.slab(x-dx/2,x+dx/2,y-dy/2,y+dy/2,z+dz/2,z+dz/2,dz,mat)
    def turned(self,o,axis,profile,mat='steel',n=24,closed=False):
        w=Vector(axis).normalized()
        u=w.orthogonal().normalized();v=w.cross(u)
        rings=[[Vector(o)+w*t+(cos(2*pi*i/n)*u+sin(2*pi*i/n)*v)*r for i in range(n)] for t,r in profile]
        self.loft(rings,mat,closed)
    def rod(self,a,b,r,mat='steel',n=12):
        d=Vector(b)-Vector(a);self.turned(a,d,[(0,r),(d.length,r)],mat,n)
    def pipe(self,path,r,mat='steel',n=12):
        # Bending radius defined by the tangent setback, with five rings per bend.
        p=[Vector(x) for x in path];centers=[p[0]]
        for a,b,c in zip(p,p[1:],p[2:]):
            cut=min((b-a).length*.4,(c-b).length*.4,r*3.8)
            h=b+(a-b).normalized()*cut;j=b+(c-b).normalized()*cut
            for l in range(6):
                t=l/5;centers.append((1-t)**2*h+2*t*(1-t)*b+t*t*j)
        centers.append(p[-1]);rings=[];u=None
        for i,c in enumerate(centers):
            w=(centers[min(len(centers)-1,i+1)]-centers[max(0,i-1)]).normalized()
            u=(w.orthogonal() if u is None else u-w.dot(u)*w).normalized()
            v=w.cross(u)
            rings.append([c+r*(u*cos(2*pi*j/n)+v*sin(2*pi*j/n)) for j in range(n)])
        self.loft(rings,mat)
    def flange(self,x,y,z,r=14,mat='steel'):
        self.turned((x,y,z),(0,1,0),[(-4,r-2),(-3,r),(3,r),(4,r-2),(4,r*.55),(-4,r*.55)],mat,32,True)
        for i in range(8):
            a=i*pi/4
            self.rod((x+r*.8*cos(a),y-5,z+r*.8*sin(a)),(x+r*.8*cos(a),y+5,z+r*.8*sin(a)),1.26,'trim',6)
    def dial(self,x,y,z,r=10):
        self.turned((x,y,z),(0,1,0),[(-7,r*.72),(-5,r),(-1,r),(0,r*.91),(0,r*.82),(-1,r*.76),(-1,r*.02)],'trim',36)
        for i in range(9):
            a=(i-4)*pi/6
            self.rod((x+sin(a)*r*.57,y-.85,z+cos(a)*r*.57),(x+sin(a)*r*.72,y-.85,z+cos(a)*r*.72),.28,'iron',5)
        self.rod((x,y-.3,z),(x+r*.54,y-.3,z+r*.23),.48,'red',6)
    def label(self,x,y,z,msg,size,mat='trim',flip=False):
        if mat not in self.materials:self.materials.append(mat)
        self.labels.append((x,y,z,msg,size,mat,flip))
    def save(self,key,width=.16,bevel=2):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        me=bpy.data.meshes.new(key)
        me.from_pydata(self.v,[],self.f)
        for i,m in enumerate(self.materials):me.materials.append(bpy.data.materials.new('R9_slot_%02d'%i))
        for p,m in zip(me.polygons,self.ids):p.material_index=m
        o=bpy.data.objects.new(key,me);bpy.context.collection.objects.link(o)
        bm=bmesh.new();bm.from_mesh(me);bm.normal_update()
        bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
        for f in bm.faces:f.smooth=True
        polish(bm,width/100,bevel,True)
        bm.to_mesh(me);bm.free();me.update()
        weighted(o)
        for x,y,z,msg,size,mat,flip in self.labels:
            bpy.ops.object.select_all(action='DESELECT')
            bpy.ops.object.text_add(location=(x/100,-y/100,z/100),rotation=(pi/2,0,pi if flip else 0))
            t=bpy.context.object;t.data.body=msg;t.data.align_x='CENTER';t.data.align_y='CENTER'
            t.data.size=size/100;t.data.extrude=.0014;t.data.bevel_depth=.00025;t.data.bevel_resolution=0
            t.data.resolution_u=3;t.data.materials.append(me.materials[self.materials.index(mat)])
            bpy.ops.object.convert(target='MESH')
            bpy.ops.object.mode_set(mode='EDIT');bpy.ops.mesh.select_all(action='SELECT')
            bpy.ops.uv.cube_project(cube_size=1.0);bpy.ops.object.mode_set(mode='OBJECT')
            o.select_set(True);bpy.context.view_layer.objects.active=o
            bpy.ops.object.join()
        export(o,key)
        bpy.ops.wm.save_as_mainfile(filepath=str(SRC/'Kit'/(key+'.blend')),compress=True)
        return self.materials
