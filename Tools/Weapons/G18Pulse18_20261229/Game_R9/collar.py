from pathlib import Path
import os,bpy,math
from mathutils import Vector as V
out=Path(os.environ.get('FPS_ART_ROOT','F:/FPSGAMEData/ArtProduction/SourceAssets'))/'Weapons'/Path(__file__).parent.parent.name/'Game_R9/Motion'
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.preferences.filepaths.save_version=0
paint=[(.030,.041,.055),(.14,.18,.215),(.50,.54,.60),(.96,.51,.002),(.002,.77,1.)]
materials=[]
for i,c in enumerate(paint):
    m=bpy.data.materials.new('P18_skin_%d'%i);m.diffuse_color=(*c,1.);materials.append(m)
def piece(x,y,z,w,d,h,material,bevel=.04,segments=3):
    bpy.ops.mesh.primitive_cube_add(size=1,location=V((x,-y,z))*.01)
    ob=bpy.context.object;ob.dimensions=V((w,d,h))*.01
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    ob.data.materials.append(materials[material])
    if bevel:
        b=ob.modifiers.new('Crowned edges','BEVEL');b.width=min(bevel,min(w,h,d)*.42)*.01;b.segments=segments
        bpy.ops.object.modifier_apply(modifier=b.name)
def save(name):
    bpy.ops.object.select_all(action='SELECT');obj=bpy.context.selected_objects[0];bpy.context.view_layer.objects.active=obj
    bpy.ops.object.join()
    bpy.ops.object.transform_apply(location=True,rotation=True,scale=True)
    obj.name=name
    geo=obj.data;attr=geo.color_attributes.new(name='Color',type='BYTE_COLOR',domain='CORNER')
    for f in geo.polygons:
        c=geo.materials[f.material_index].diffuse_color
        for li in f.loop_indices:attr.data[li].color=c
        f.material_index=0
    geo.materials.clear();geo.materials.append(materials[0])
    bpy.ops.object.modifier_add(type='TRIANGULATE');bpy.ops.object.modifier_apply(modifier=obj.modifiers[-1].name)
    bpy.ops.export_scene.fbx(filepath=str(out/(name+'.fbx')),use_selection=True,object_types={'MESH'},axis_forward='-Y',
        axis_up='Z',mesh_smooth_type='FACE',use_tspace=True,colors_type='SRGB',bake_anim=False,apply_unit_scale=True,path_mode='STRIP')
    bpy.data.libraries.write(str(out/(name+'.blend')),{obj},compress=True)
    bpy.data.objects.remove(obj,do_unlink=True)
def annulus(x,y,z,radius,inside,depth,mat,n=48):
    # Local forward +Y in UE. Build crowned chamfers and explicit UV charts.
    pts=[];faces=[]
    b=min((radius-inside)*.28,depth*.21)
    profile=[(radius-b,-depth/2),(radius,-depth/2+b),(radius,depth/2-b),(radius-b,depth/2),
             (inside+b,depth/2),(inside,depth/2-b),(inside,-depth/2+b),(inside+b,-depth/2)]
    for rad,axis in profile:
        for j in range(n):
            a=j*math.tau/n
            pts.append(((x+rad*math.cos(a))*.01,-(y+axis)*.01,(z+rad*math.sin(a))*.01))
    for k in range(len(profile)):
        for j in range(n):
            a=k*n;b=((k+1)%len(profile))*n
            faces.append((a+j,a+(j+1)%n,b+(j+1)%n,b+j))
    geo=bpy.data.meshes.new("Port")
    geo.from_pydata(pts,[],faces);geo.materials.append(materials[mat]);geo.update()
    geo.set_sharp_from_angle(angle=math.radians(37))
    uv=geo.uv_layers.new(name='UVMap')
    for i,face in enumerate(geo.polygons):
        face.use_smooth=True
        for li,(u,v) in zip(face.loop_indices,[(0,0),(1,0),(1,1),(0,1)]):
            uv.data[li].uv=((i%n+u)/n,(i//n+v)/len(profile))
    ob=bpy.data.objects.new('Port',geo);bpy.context.scene.collection.objects.link(ob)
def disk(x,y,z,r,d,mat):
    bpy.ops.mesh.primitive_cylinder_add(vertices=48,radius=r*.01,depth=d*.01,location=(x*.01,-y*.01,z*.01),rotation=(math.pi/2,0,0))
    ob=bpy.context.object;ob.data.materials.append(materials[mat])
    bevel=ob.modifiers.new("Lip","BEVEL");bevel.width=.00007;bevel.segments=2
    bpy.ops.object.modifier_apply(modifier=bevel.name)
# The permanent port belongs to all six bodies. These three moving
# accessories are open centres: no plate or light covers the sightline.
for s in (-1,1):
    piece(-.843,.088,s*.343,.155,.217,.199,1,.033)
    piece(-.847,.120,s*.346,.097,.193,.077,2,.019)
    piece(.792,.087,s*.154,.087,.145,.135,3,.014)
save('SM_P18_PortMount')
# Lid pivot = left hinge. Both faces use a narrow chamfer and a clear aperture.
annulus(.86,0,0,.789,.637,.085,0,64)
annulus(.86,.047,0,.782,.735,.054,1,64)
annulus(.86,.067,0,.737,.713,.026,2,64)
annulus(.86,.049,0,.701,.619,.045,0,64)
annulus(.86,.068,0,.647,.616,.021,1,64)
annulus(.86,-.052,0,.752,.714,.038,1,64)
piece(.064,0,0,.273,.171,.424,1,.031)
piece(0,0,0,.126,.145,.542,2,.024)
piece(1.656,.017,0,.182,.188,.25,1,.029)
piece(1.69,.112,0,.07,.031,.18,3,.012)
save('SM_P18_PortCollar')
# Discrete cyan witness marks on the outer edge, attached to the pivot.
for side in (-1,1):
    for a in (-.19,0,.19):
        x=.86+.684*math.sin(a)
        z=side*.684*math.cos(a)
        piece(x,.085,z,.102,.023,.029,4,.007,2)
        bpy.context.object.rotation_euler.y=side*a
save('SM_P18_PortReady')
