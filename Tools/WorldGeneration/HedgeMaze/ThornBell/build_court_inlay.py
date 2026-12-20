"""Hedge Maze T4: hand-profiled bronze sound rings and botanical centre, units in cm.
Run with Blender in background, pass the external source directory after --.
"""
import bpy
from math import sin, cos, pi, ceil, radians
from pathlib import Path
import sys

out = Path(sys.argv[-1])
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.unit_settings.system = 'METRIC'
scene.unit_settings.scale_length = .01
vertices, faces, tex = [], [], []
tau = 2*pi

def quad(ids, uvs):
    faces.append(ids)
    tex.extend(uvs)

def strip(path, width, height=.78, phase=0.):
    # A sunk exterior, rounded edge, rubbed crown and a dark patinated shoulder.
    profile = [(-.50,-.45,.015),(-.50,.24,.085),(-.455,.72,.145),
               (-.37,.94,.205),(0,1,.50),(.37,.94,.795),
               (.455,.72,.855),(.50,.24,.915),(.50,-.45,.985)]
    last = None
    u = phase
    for x,y,dx,dy,f in path:
        start=len(vertices)
        for t,h,v in profile:
            vertices.append((x+dy*t*width*f,y-dx*t*width*f,h*height))
        if last is not None:
            prev,px,py=last
            u0=u
            u+=((x-px)**2+(y-py)**2)**.5/94.
            for j in range(len(profile)-1):
                a,b=profile[j][2],profile[j+1][2]
                quad((prev+j,prev+j+1,start+j+1,start+j),((u0,a),(u0,b),(u,b),(u,a)))
        last=(start,x,y)
    # Recess joints with closed, dark end faces. Bottom remains buried in stone.
    for base,rev in [(start,True),(start-(len(path)-1)*len(profile),False)]:
        for j in range(3):
            ids=(base+j,base+8-j,base+7-j,base+j+1)
            quad(ids[::-1] if rev else ids,((.1,.02),(.18,.02),(.18,.09),(.1,.09)))
        tri=(base+3,base+5,base+4)
        faces.append(tri[::-1] if rev else tri)
        tex.extend(((.1,.05),(.18,.05),(.14,.09)))

def arc(r,w,a,b,h,phase):
    n=max(6,ceil((b-a)*max(r/10,18)))
    path=[]
    for i in range(n+1):
        t=a+(b-a)*i/n
        path.append((r*cos(t),r*sin(t),-sin(t),cos(t),1.))
    strip(path,w,h,phase)

# All bands share a centre beneath the suspended clapper. Leave two plinth recesses.
for r,w,h,pieces in [(22,5,.90,4),(70,6,.78,8),(84,2.6,.61,8),
                     (131,5,.70,12),(182,7,.82,16),(195,2.7,.62,16),
                     (257,5.5,.78,12),(318,4.5,.69,16),(360,3,.64,16),(376,8,.88,16)]:
    reaches=[(0,tau)] if r<200 else [(a-radians(60),a+radians(60)) for a in [0,pi]]
    for a,b in reaches:
        n=max(1,round(pieces*(b-a)/tau))
        for j in range(n):
            t=a+(b-a)*j/n
            arc(r,w,t+.19/r,t+(b-a)/n-.19/r,h,r*.017+j*.38)

def leaf(angle,inner,outer,width,bow,height):
    # Tapered cast leaves fan out of the central rosette and recur along the rim.
    path=[]
    for i in range(13):
        t=i/12
        x=inner+(outer-inner)*t
        y=bow*sin(pi*t)
        dx,dy=outer-inner,bow*pi*cos(pi*t)
        d=(dx*dx+dy*dy)**.5
        c,s=cos(angle),sin(angle)
        path.append((x*c-y*s,x*s+y*c,(dx*c-dy*s)/d,(dx*s+dy*c)/d,.045+.955*sin(pi*t)**.85))
    strip(path,width,height,angle)
for j in range(8):
    a=j*tau/8
    leaf(a,28,64 if j%2==0 else 55,12,0,1.04)
    for s in (-1,1):
        leaf(a+s*.218,32,51,5.6,s*2.5,.76)
    leaf(a,2,17,5,0,.83)
for pole in (0,pi):
    for j in range(-6,7):
        a=pole+radians(9*j)
        leaf(a,327,354 if j%3==0 else 346,8 if j%3==0 else 5,0,.83)
        if j%3==0:
            for s in (-1,1):
                leaf(a+.023*s,331,349,4,s*3,.72)

mesh=bpy.data.meshes.new('SM_TB_BronzeRipple')
mesh.from_pydata(vertices,[],faces)
uv=mesh.uv_layers.new(name='Trim')
for idx,co in enumerate(tex):
    uv.data[idx].uv=co
mesh.update()
obj=bpy.data.objects.new(mesh.name,mesh)
scene.collection.objects.link(obj)
obj.data.materials.append(bpy.data.materials.new('M_TB_AgedBronze'))
bpy.context.view_layer.objects.active=obj
obj.select_set(True)
bpy.ops.wm.save_as_mainfile(filepath=str(out/'BronzeRipple.blend'))
bpy.ops.export_scene.fbx(filepath=str(out/(mesh.name+'.fbx')),use_selection=True,apply_unit_scale=True,
    apply_scale_options='FBX_SCALE_UNITS',mesh_smooth_type='FACE',bake_anim=False)
