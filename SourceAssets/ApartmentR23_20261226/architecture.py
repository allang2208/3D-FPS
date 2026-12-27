"""Build profiled, UV-mapped millwork in UE world centimetres, export in Blender metres."""
from pathlib import Path
import sys,math,json
from math import sin,cos,pi
import bpy,bmesh
from mathutils import Vector
sys.path.insert(0,str(Path(__file__).resolve().parent))
from stage import *
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.scene.unit_settings.system='METRIC'
groups={};material={}
palette={'Amber':(.96,.58,.25),'Ice':(.14,.63,.86),'Flax':(.53,.40,.28),'Bronze':(.48,.21,.055),'Oak':(.18,.074,.026),'Chalk':(.32,.29,.24),'Black':(.017,.026,.034),'Lava':(.11,.115,.124)}
def start(group):
    global g
    g=groups.setdefault(group,dict(v=[],f=[],roles=[],smooth=[],uv=[]))
def face(verts,role,smooth=False,uv=None):
    i=len(g['v']);g['v'].extend([(x*.01,-y*.01,z*.01) for x,y,z in verts])
    g['f'].append(tuple(reversed(range(i,i+len(verts)))))
    g['roles'].append(role);g['smooth'].append(smooth)
    if uv is None:
        p=Vector(verts[0]);d=(Vector(verts[1])-p).cross(Vector(verts[2])-p)
        k=max(range(3),key=lambda j:abs(d[j]));x,y=[(1,2),(0,2),(0,1)][k]
        uv=[(v[x]*.01,v[y]*.01) for v in verts]
    g['uv'].append(uv[::-1])
def beam(a,b,w,h,mat,bevel=.12,guide=(0,0,1)):
    # Extruded 45-degree arris profile with returned ends.
    a,b=Vector(a),Vector(b);d=(b-a).normalized()
    if abs(d.dot(Vector(guide)))>.98:guide=(1,0,0)
    ex=Vector(guide).cross(d).normalized();ey=d.cross(ex)
    u=w/2;v=h/2;s=min(u*.72,v*.72,bevel)
    pts=[(-u+s,-v),(u-s,-v),(u,-v+s),(u,v-s),(u-s,v),(-u+s,v),(-u,v-s),(-u,-v+s)] if s else [(-u,-v),(u,-v),(u,v),(-u,v)]
    f=[a+ex*x+ey*y for x,y in pts];t=[b+ex*x+ey*y for x,y in pts]
    face(f[::-1],mat);face(t,mat)
    for i in range(len(f)):face([f[i-1],f[i],t[i],t[i-1]],mat)
def box(center,dims,mat,bevel=.095):
    p=Vector(center);i=max(range(3),key=lambda x:dims[x]);off=Vector((0,0,0));off[i]=dims[i]*.5
    beam(p-off,p+off,dims[(i+1)%3],dims[(i+2)%3],mat,bevel,(Vector((0,0,1)),Vector((1,0,0)),Vector((0,1,0)))[i])
def plate(x0,x1,y0,y1,z,h,m,bev=.095):
    box(((x0+x1)/2,(y0+y1)/2,z),(x1-x0,y1-y0,h),m,bev)
def fascia(x0,x1,y0,y1,z):
    # stepped soffit and a concealed offset cove. Surrounds clear the existing sliding door heads.
    plate(x0-3,x1+3,y0-3,y1+3,z+6,12,'Black')
    depth=min(30,(y1-y0)*.092,(x1-x0)*.092)
    for x,y in [(x0+depth/2,y0),(x1-depth/2,y1)]:
        sign=1 if x<(x0+x1)*.5 else -1
        box((x,(y0+y1)*.5,z-6),(depth,y1-y0,12),'Lava',.42)
        box((x+sign*(depth*.5+.3),(y0+y1)*.5,z-10),(1.4,y1-y0-2,1.72),'Amber')
        box((x+sign*(depth*.5-1),(y0+y1)*.5,z-12.3),(1.6,y1-y0,.84),'Bronze')
        box(((x0+x1)*.5,y+sign*depth*.5,z-6),(x1-x0-depth*2,depth,12),'Lava',.35)
        box(((x0+x1)*.5,y+sign*(depth+.34),z-10),(x1-x0-depth*2,.92,1.9),'Amber')
        box(((x0+x1)*.5,y+sign*13,z-12.2),(x1-x0-depth*2-4,1.7,.75),'Amber')
    count=max(1,int((x1-x0)/119.))
    for i in range(1,count):
        x=x0+(x1-x0)*i/count
        box((x,(y0+y1)/2,z-.27),(.85,y1-y0-depth*2-8,.68),'Lava')
def lining(x,y,width,height,z,normal,mat='Oak',pitch=50,ribs=0):
    dx,dy=normal;ux,uy=-dy,dx
    def panel(u,v,w,h,d,t,m,b=.14):
        box((x+dx*d+ux*u,y+dy*d+uy*u,z+v),(t,w,h) if dx else (w,t,h),m,b)
    panel(0,height*.5,width,height,.35,1.4,'Black')
    n=max(2,round(width/pitch));bay=width/n
    for i in range(n):
        panel((i-(n-1)*.5)*bay,height*.5,bay-.64,height-1,1.9,1.94,mat,.3)
    for side in (-1,1):
        panel(side*(width*.5-.7),height*.5,.87,height,3.1,.95,'Bronze')
    for v,m,h in [(height-1.3,'Amber',1.7),(height-3.5,'Black',1.9),(2,'Black',4),(4.45,'Bronze',.76)]:
        panel(0,v,width-2,h,3.23,1.4,m)
    for i in range(ribs):
        panel((i-(ribs-1)/2.)*width/ribs,height*.5,width/ribs*.62,height-10,4.3,3.25,mat,.28)
def emit(folder,filename):
    folder.mkdir(exist_ok=True,parents=True);records={}
    for key,row in groups.items():
        me=bpy.data.meshes.new(key);me.from_pydata(row['v'],[],row['f']);me.update()
        obj=bpy.data.objects.new(key,me);bpy.context.scene.collection.objects.link(obj)
        roles=list(dict.fromkeys(row['roles']))
        for role in roles:
            if role not in material:
                m=bpy.data.materials.new(role);m.diffuse_color=(*palette.get(role,(.04,.05,.06)),1);material[role]=m
            me.materials.append(material[role])
        uv=me.uv_layers.new(name='MetreUV')
        for p,m,s,coords in zip(me.polygons,row['roles'],row['smooth'],row['uv']):
            p.material_index=roles.index(m);p.use_smooth=s
            for j,co in zip(p.loop_indices,coords):uv.data[j].uv=co
        bm=bmesh.new();bm.from_mesh(me)
        bmesh.ops.remove_doubles(bm,verts=list(bm.verts),dist=.000001)
        bmesh.ops.triangulate(bm,faces=list(bm.faces),ngon_method='BEAUTY')
        bm.normal_update()
        for e in bm.edges:
            if not e.is_contiguous or e.calc_face_angle(0.)>.68:e.smooth=False
        layer=bm.loops.layers.uv.active
        for f in bm.faces:
            a,b,c=[l[layer].uv for l in f.loops]
            if abs((b-a).cross(c-a))<1e-11:
                x,y=sorted(range(3),key=lambda i:abs(f.normal[i]))[:2]
                for l in f.loops:l[layer].uv=(l.vert.co[x],l.vert.co[y])
        bm.to_mesh(me);bm.free();me.update()
        bpy.ops.object.select_all(action='DESELECT');obj.select_set(True);bpy.context.view_layer.objects.active=obj
        f=folder/('SM_A23_'+key+'.fbx')
        from frames import export_frame
        corners=export_frame(obj,f.stem,folder)
        records[key]=dict(file=f.name,roles=roles,tris=len(me.polygons),basis_corners=corners,bounds=[list(t) for t in obj.bound_box])
    write(folder/'meshes.json',records)
    bpy.ops.wm.save_as_mainfile(filepath=str(folder/filename),compress=True)
    print('AP23 geometry',len(groups),sum(v['tris'] for v in records.values()))
