"""Rebuild only the removable P18 sensor section in the R5 model coordinate system.
The existing atlased armature modules and their UVs are passed through unchanged."""
import bpy,bmesh,sys,math,json
from pathlib import Path
from mathutils import Vector as V,Matrix as M
sys.path.insert(0,str(Path(__file__).resolve().parent))
from paths import *
from math import sin,cos,tau
bpy.ops.wm.open_mainfile(filepath=str(model/'P18_Finish.blend'),load_ui=False)
bpy.context.preferences.filepaths.save_version=0
sc=bpy.context.scene
old=[o for o in sc.objects if o.type=='MESH']
pod=next(o for o in old if o.name=='P18_451_Pod casting')
armor=pod.data.materials[0]
# Use interior patches of the approved PBR finishes. The new geometry stays
# in the original sensor section, with no additional material pass.
patches={}
for obj in old:
    k=obj.get('finish')
    if k not in ('shadow','pillar','steel','black','machined','gunmetal','nickel','gasket','SwitchWell','SwitchGlint','turquoise','gold','brass','SwitchEdge'): continue
    m=obj.data
    uv=m.uv_layers[0].data
    for poly in m.polygons:
        if poly.loop_total!=3:continue
        a,b,c=[uv[i].uv.copy() for i in poly.loop_indices]
        e,f,g=(c-b).length,(a-c).length,(b-a).length
        if e+f+g<.0001:continue
        rad=abs((b-a).cross(c-a))/(e+f+g)
        if k not in patches or rad>patches[k][0]:
            patches[k]=(rad,(a*e+b*f+c*g)/(e+f+g))
fallback={'gunmetal':'steel','nickel':'machined','SwitchGlint':'machined','SwitchEdge':'machined',
          'turquoise':'gunmetal','SwitchWell':'gasket'}
def mapuv(k,u,v):
    while k not in patches:k=fallback[k]
    radius,p=patches[k]
    d=radius*.55
    return (p.x+d*(2*u-1),p.y+d*(2*v-1))
# Both optical stacks include their tiny return marks. The side emitter,
# anodized band and recessed clamp are not part of the removal.
retire=set(range(585,597))|set(range(708,724))
for obj in old:
    if obj.get('module')=='13_Sensor' and obj.get('part_id') in retire:
        bpy.data.objects.remove(obj,do_unlink=True)
def active(obj):
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True);bpy.context.view_layer.objects.active=obj
Z=-.94
# Cut the actual casing instead of layering a black disk on the front face.
bpy.ops.mesh.primitive_cylinder_add(vertices=88,radius=.00730,depth=.054,location=(-.121,0,Z*.01),rotation=(0,math.pi/2,0))
tool_obj=bpy.context.object
active(pod)
cut=pod.modifiers.new('Recess for port lining','BOOLEAN')
cut.operation='DIFFERENCE';cut.object=tool_obj;cut.solver='EXACT'
bpy.ops.object.modifier_apply(modifier=cut.name)
bpy.data.objects.remove(tool_obj,do_unlink=True)
# Triangulate boolean faces before writing the six armature FBXs.
def triangulate(obj):
    active(obj)
    t=obj.modifiers.new('Game triangles','TRIANGULATE')
    t.keep_custom_normals=True
    bpy.ops.object.modifier_apply(modifier=t.name)
triangulate(pod)
# Only re-project the cutter wall faces, leaving the old housing artwork intact.
mesh=pod.data
for f in mesh.polygons:
    pts=[pod.matrix_world@mesh.vertices[j].co*100 for j in f.vertices]
    if all(abs(math.hypot(p.y,p.z-Z)-.73)<.012 for p in pts) or all(abs(p.x+9.4)<.004 for p in pts):
        for li,v in zip(f.loop_indices,[(.05,.1),(.89,.14),(.5,.91)]):
            mesh.uv_layers[0].data[li].uv=mapuv('SwitchWell',*v)
collection=pod.users_collection[0]
additions=[]
def decorate(name,verts,faces,charts):
    geo=bpy.data.meshes.new(name)
    geo.from_pydata(verts,[],faces);geo.update()
    geo.materials.append(armor)
    geo.set_sharp_from_angle(angle=math.radians(32))
    uv=geo.uv_layers.new(name='UVMap')
    for f,(k,u0,u1,v0,v1) in zip(geo.polygons,charts):
        f.use_smooth=True
        for idx,(u,v) in zip(f.loop_indices,[(u0,v0),(u0,v1),(u1,v1),(u1,v0)]):
            uv.data[idx].uv=mapuv(k,u,v)
    o=bpy.data.objects.new('P18_R9_'+name,geo);collection.objects.link(o)
    o['module']='13_Sensor';o['bone']='WPN_root';o['detail']=0;o['finish_zone']='Lacquer'
    o['finish']=charts[0][0]
    triangulate(o);additions.append(o)
def shell(name,rows,n=80,first=0,arc=tau):
    # Circumferential profiles run behind the face and close on the OUTSIDE.
    points=[];polys=[];charts=[]
    loop=arc>=tau-.001
    stride=n if loop else n+1
    for d,r,k in rows:
        for j in range(stride):
            a=first+arc*j/n
            points.append((-.01*d,.01*r*cos(a),.01*(Z+r*sin(a))))
    for i,(d,r,k) in enumerate(rows):
        b=((i+1)%len(rows))*stride
        a=i*stride
        for j in range(n):
            j1=(j+1)%stride
            polys.append((a+j,b+j,b+j1,a+j1))
            u=(j%8)/8;charts.append((k,u,u+.125,0,1))
    if not loop:
        for j in range(1,len(rows)-1):
            polys.extend([(0,j*stride,(j+1)*stride),(n,(j+1)*stride+n,j*stride+n)])
            charts.extend([('black',0,1,0,1)]*2)
    decorate(name,points,polys,charts)
# The two concentric bevels catch different highlights. The front edge tapers
# to a dark lining; no glass, solid pupil or emissive centre crosses the opening.
shell('Socket',[(12.977,.816,'pillar'),(13.099,.89,'gunmetal'),(13.14,.89,'steel'),
    (13.168,.859,'pillar'),(13.168,.782,'black'),(13.145,.763,'black'),(13.014,.702,'gasket')])
shell('Titanium bezel',[(13.083,.761,'steel'),(13.178,.802,'machined'),(13.206,.802,'SwitchEdge'),
    (13.237,.776,'gunmetal'),(13.237,.707,'nickel'),(13.224,.693,'black'),
    (13.202,.684,'pillar'),(13.024,.681,'steel')])
shell('Inner lip',[(13.09,.684,'pillar'),(13.219,.684,'steel'),(13.25,.665,'machined'),
    (13.25,.646,'gunmetal'),(13.198,.604,'black'),(13.052,.604,'pillar')])
shell('Recessed lining',[(9.49,.721,'black'),(13.112,.721,'black'),(13.112,.611,'gunmetal'),
    (12.996,.61,'black'),(12.942,.636,'gasket'),(12.825,.636,'black'),
    (12.773,.601,'pillar'),(12.72,.599,'black'),(12.32,.599,'gasket'),
    (12.277,.627,'SwitchWell'),(12.191,.627,'gasket'),(12.144,.59,'gasket'),
    (11.36,.59,'SwitchWell'),(10.74,.59,'gasket'),(10.685,.57,'SwitchWell'),(9.49,.57,'SwitchWell')])
# Four short milled indexing notches set in the titanium bevel.
for i in range(4):
    a=i*tau/4+tau/8
    shell('Index relief %d'%i,[(13.232,.772,'black'),(13.241,.77,'gasket'),(13.241,.708,'pillar'),(13.231,.708,'black')],4,a-.056,.112)
# Side witness marks only; keep a completely open centre.
for i in range(2):
    a=i*math.pi+math.pi/2
    shell('Bridge inlay %d'%i,[(13.155,.847,'black'),(13.173,.846,'turquoise'),
          (13.173,.824,'black'),(13.16,.824,'black')],8,a-.195,.39)
sc['asset']='PULSE-18 | R9 | Single recessed port'
sc['port_axis']='13_Sensor, centered front socket'
bpy.ops.wm.save_as_mainfile(filepath=str(DEST/'P18_Port.blend'),compress=True)
# Join only the 13_Sensor section. Keep existing UV and body slots intact.
parts=[pod]+[o for o in sc.objects if o.type=='MESH' and o!=pod and o.get('module')=='13_Sensor']
active(pod)
for o in parts:
    o.select_set(True)
    o.data.uv_layers[0].name='UVMap'
    if o not in additions and o!=pod and len(o.data.polygons)>=54:
        dec=o.modifiers.new('Native reduction','DECIMATE');dec.ratio=.34 if o.get('detail',0)>1 else .22;dec.use_collapse_triangulate=True
        normal=o.modifiers.new('Weighted face','WEIGHTED_NORMAL');normal.keep_sharp=True
bpy.ops.object.convert(target='MESH');bpy.ops.object.join()
pod=bpy.context.object
pod.name='M_P18_Sensor_WPN_root'
pod.data.materials.clear();pod.data.materials.append(bpy.data.materials.new('M_P18_Sensor'))
for f in pod.data.polygons:f.material_index=0
pod['slot']='M_P18_Sensor';pod['bone']='WPN_root'
with bpy.data.libraries.load(str(donor/'P18_BodyModules.blend')) as (src,copy):
    copy.objects=[name for name in src.objects if not name.startswith('M_P18_Sensor_')]
combined=list(copy.objects)+[pod]
(WORK/'parts.json').write_text(json.dumps([o.name for o in combined]))
bpy.data.libraries.write(str(DEST/'P18_BodyModules.blend'),set(combined),compress=True)
print('P18_PORT_SOURCE',len(parts),'sensor pieces,',len(pod.data.polygons),'sensor triangles')
