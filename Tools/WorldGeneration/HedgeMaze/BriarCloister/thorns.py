"""Fit two wandering, tapering woody canes to each of the four derived pier surfaces."""
from pathlib import Path
from math import sin,cos,tau,pi
import bpy,bmesh,sys,random
from mathutils import Vector as V
from mathutils.bvhtree import BVHTree
root=Path(sys.argv[-1])
bpy.ops.wm.open_mainfile(filepath=str(root/'BriarCloister.blend'))
bark=bpy.data.materials.new('M_HM_V11_NaturalVineBark')
Z=V((0,0,1))
for num,key in enumerate('ABCD'):
    rng=random.Random(2607+num*371)
    pier=bpy.data.objects['SM_BC1_Pier'+key]
    mesh=pier.data
    tree=BVHTree.FromPolygons([v.co.copy() for v in mesh.vertices],[tuple(f.vertices) for f in mesh.polygons])
    points=[];faces=[];coords=[]
    def tube(path,radii,sides):
        normal=None;dist=0
        for i,p in enumerate(path):
            t=(path[min(i+1,len(path)-1)]-path[max(0,i-1)]).normalized()
            n=t.orthogonal().normalized() if normal is None else (normal-t*t.dot(normal)).normalized()
            normal=n;b=t.cross(n);base=len(points)
            for j in range(sides):
                theta=tau*j/sides
                radius=radii[i]*(1+.072*cos(theta*3+dist*.031)+.04*sin(5*theta-dist*.08))
                points.append(p+radius*(n*cos(theta)+b*sin(theta)))
            if not i:continue
            step=(p-path[i-1]).length
            for j in range(sides):
                a=base+j;c=base+(j+1)%sides
                faces.append((a-sides,c-sides,c,a))
                coords.extend([(j/sides,dist/64),((j+1)/sides,dist/64),((j+1)/sides,(dist+step)/64),(j/sides,(dist+step)/64)])
            dist+=step
    def shoot(index):
        phase=[.92,3.19,4.2,2.29][num]+index*.93
        path=[];radii=[];angs=[]
        for i in range(181):
            t=i/180
            z=-4+t*(414-51*index)
            a=phase+(-1 if num%2 else 1)*((1.28+num*.128)*tau*t+.32*sin(12*t))+index*.67*sin(17*t)
            rad=(6.6 if index==0 else 3.62)*(1-.79*t)
            d=V((cos(a),sin(a),0))
            origin=d*135+Z*z
            hit,_,_,_=tree.ray_cast(origin,-d,135.)
            r=hit.xy.length if hit is not None else (69 if z<90 else 41)
            path.append(d*(r+.39*rad+1.1*sin(t*34)) + Z*z)
            radii.append(rad);angs.append(a)
        for _ in range(5):
            path=[path[0]]+[(path[i-1]+2*path[i]+path[i+1])*.25 for i in range(1,180)]+[path[-1]]
        path[-1]-=V((cos(angs[-1]),sin(angs[-1]),0))*16+Z*10
        tube(path,radii,11 if not index else 8)
        j=12+rng.randint(2,6)
        while j<175:
            outward=V((cos(angs[j]),sin(angs[j]),0))
            tangent=(path[j+1]-path[j-1]).normalized()
            spur=(outward+outward.cross(Z)*rng.uniform(-.95,.95)).normalized()
            p=path[j];size=radii[j]*rng.uniform(2.3,3.65)
            thorn=[p+size*(spur*q-tangent*q*q*.58) for q in (0,.34,.64,.87,1)]
            tube(thorn,[size*r for r in (.31,.23,.115,.056,.009)],7)
            j+=rng.randint(5,11)
    shoot(0);shoot(1)
    m=bpy.data.meshes.new('SM_BC1_Thorns'+key);m.from_pydata(points,[],faces)
    layer=m.uv_layers.new(name='Bark')
    for l,p in zip(layer.data,coords):l.uv=p
    col=m.color_attributes.new(name='Pigment',type='BYTE_COLOR',domain='POINT')
    for v,c in zip(m.vertices,col.data):c.color=(.32,.49+.19*sin(v.co.z*.13),.82,1)
    for f in m.polygons:f.use_smooth=True
    m.materials.append(bark);m.update()
    obj=bpy.data.objects.new(m.name,m);bpy.context.collection.objects.link(obj)
    bpy.ops.object.select_all(action='DESELECT');obj.select_set(True);bpy.context.view_layer.objects.active=obj
    bpy.ops.export_scene.fbx(filepath=str(root/(obj.name+'.fbx')),use_selection=True,apply_scale_options='FBX_SCALE_UNITS',mesh_smooth_type='FACE',use_triangles=True,bake_anim=False)
    obj.location=pier.location.copy()
bpy.ops.wm.save_as_mainfile(filepath=str(root/'BriarCloisterDressed.blend'))
