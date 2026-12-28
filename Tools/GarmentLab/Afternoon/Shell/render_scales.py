"""Photograph the saved R6 WhiteDragon in place. No changes are saved in the blend."""
import bpy, math, sys, os
from pathlib import Path
from mathutils import Vector
from math import sin,cos,radians

dest, *views=sys.argv[sys.argv.index('--')+1:]
out=Path(dest)
out.mkdir(parents=True,exist_ok=True)
sc=bpy.context.scene
for key,hide in [('Traveler',True),('WhiteDragon',False)]:
    if hide and key not in bpy.data.collections:continue
    group=bpy.data.collections[key]
    group.hide_render=group.hide_viewport=hide
sc.render.engine='CYCLES'
sc.cycles.device='CPU'
sc.cycles.use_denoising=True
sc.cycles.denoiser='OPENIMAGEDENOISE'
sc.cycles.samples=int(os.environ.get('AF_SAMPLES','18'))
sc.cycles.max_bounces=5
sc.cycles.diffuse_bounces=2
sc.cycles.glossy_bounces=3
sc.cycles.use_adaptive_sampling=True
sc.cycles.adaptive_threshold=.018
sc.cycles.adaptive_min_samples=4
sc.render.use_persistent_data=True
sc.render.resolution_percentage=int(os.environ.get('AF_RES','100'))
sc.render.image_settings.file_format='PNG'
sc.render.image_settings.color_mode='RGB'
sc.view_settings.view_transform='AgX'
sc.view_settings.look='AgX - Medium High Contrast'
sc.view_settings.exposure=0.
sc.world=bpy.data.worlds.new('Studio')
sc.world.use_nodes=True
tree=sc.world.node_tree
def worldnode(t):return tree.nodes.new('ShaderNode'+t)
sky=tree.nodes.get('Background')
sky.inputs[0].default_value=(.56,.65,.79,1)
sky.inputs[1].default_value=.31
# Use a separate camera background. Reflection and fill remain constant across views.
path=worldnode('LightPath')
screen=worldnode('TexCoord')
dist=worldnode('VectorMath')
dist.operation='DISTANCE'
dist.inputs[1].default_value=(.43,.61,0)
tree.links.new(screen.outputs['Window'],dist.inputs[0])
grad=worldnode('ValToRGB')
grad.color_ramp.elements[0].color=(.11,.166,.213,1)
grad.color_ramp.elements[1].position=.83
grad.color_ramp.elements[1].color=(.012,.021,.036,1)
grad.color_ramp.interpolation='EASE'
tree.links.new(dist.outputs['Value'],grad.inputs[0])
bg=worldnode('Background')
tree.links.new(grad.outputs[0],bg.inputs[0])
blend=worldnode('MixShader')
tree.links.new(path.outputs['Is Camera Ray'],blend.inputs[0])
tree.links.new(sky.outputs[0],blend.inputs[1])
tree.links.new(bg.outputs[0],blend.inputs[2])
tree.links.new(blend.outputs[0],tree.nodes.get('World Output').inputs[0])
def aim(obj,dest):obj.rotation_euler=(Vector(dest)-obj.location).to_track_quat('-Z','Y').to_euler()
def light(name,location,color,size,target):
    lamp=bpy.data.lights.new(name,'AREA')
    lamp.shape='RECTANGLE'
    lamp.size= size[0]
    lamp.size_y=size[1]
    lamp.color=color
    ob=bpy.data.objects.new(name,lamp)
    sc.collection.objects.link(ob)
    ob.location=location
    aim(ob,target)
    return ob
key=light('Window',(-1.59,-1.88,3.05),(1,.90,.78),(1.44,1.73),(0,0,1.19))
fill=light('Bounce',(1.7,-1.77,1.79),(.72,.84,1),(1.78,2.15),(0,0,1.22))
rim=light('Back strip',(.86,1.47,2.55),(.71,.84,1),(.7,1.91),(0,0,1.38))
grazing=light('Raking strip',(-1.5,-.38,1.79),(1,.92,.82),(.29,1.08),(0,-.10,1.18))
cam=bpy.data.objects.new('Shell review',bpy.data.cameras.new('Shell review'))
sc.collection.objects.link(cam)
sc.camera=cam
cam.data.clip_start=.008
cam.data.sensor_fit='HORIZONTAL'
cam.data.lens=93
# Aim point, yaw from front, elevation, field width in metres, pixel dimensions, light scheme.
shots={
    'portrait':((0,-.045,1.276),-16,2,.855,1280,1560,'soft'),
    'chest':((0,-.151,1.156),-4,-5,.367,1500,988,'soft'),
    'shoulder':((-.286,.004,1.217),-66,9,.236,1296,1040,'side'),
    'flank':((-.076,-.153,.967),-23,5,.283,1280,1170,'soft'),
    'grazing':((-.069,-.158,1.145),-32,-8,.207,1440,1024,'edge'),
    'standing':((0,0,.835),-12,1.8,1.278,1120,1740,'soft'),
    'detail':((-.064,-.16,1.155),-51,-12,.139,1440,1040,'side'),
    'diffuse':((-.064,-.16,1.155),-51,-12,.139,1440,1040,'soft'),
    'front':((0,-.047,1.307),0,1.5,.948,1500,1510,'soft'),
    'back':((0,0,1.262),-151,5,.983,1200,1350,'soft'),
    'right':((0,-.03,1.259),37,3,.856,1152,1376,'soft'),
    'relaxed':((0,-.023,1.25),-23,1.8,.889,1260,1550,'soft'),
    'silhouette':((0,0,.842),16,1.4,1.273,1120,1740,'soft'),
    'ankle':((.15,-.06,.194),-33,8,.355,1080,1390,'soft'),
    'boots':((0,-.052,.189),15,5,.598,1420,1160,'soft'),
    'outside':((.159,-.061,.179),79,4,.398,1220,1310,'soft'),
    'underarm':((.161,-.041,1.119),48,-3,.558,1320,1280,'soft'),
    'backplate':((0,.065,1.069),-168,1,.574,1380,1036,'soft'),
    'skirt':((0,-.076,.713),-12,2,.672,1440,1210,'soft'),
    'split':((-.185,-.063,.672),-59,-1,.422,1230,1330,'edge'),
    'astern':((0,.08,.694),147,2,.758,1300,1270,'soft'),
    'wake':((0,-.146,.73),-7,-4,.358,1468,948,'soft'),
    'sweep':((.17,-.09,.706),48,0,.488,1284,1380,'soft'),
}
profile=[(-4,-.002),(1,-.002)]
for j in range(1,33):
    a=j*math.pi/64
    profile.append((1+1.24*sin(a),1.238-1.24*cos(a)))
profile.append((2.24,6))
geo=bpy.data.meshes.new('Cyclorama')
geo.from_pydata([(x,y,z) for y,z in profile for x in (-6,6)],[],
                [(j,j+1,j+3,j+2) for j in range(0,2*(len(profile)-1),2)])
geo.update()
for poly in geo.polygons:poly.use_smooth=True
sweep=bpy.data.objects.new('Studio floor',geo)
sc.collection.objects.link(sweep)
mat=bpy.data.materials.new('Slate')
mat.use_nodes=True
bs=mat.node_tree.nodes.get('Principled BSDF')
bs.inputs['Base Color'].default_value=(.055,.085,.126,1)
bs.inputs['Roughness'].default_value=.86
geo.materials.append(mat)
def arm_pose(on):
    # A display pose in memory only. Keep the native bone lengths, meshes and authored weights.
    from mathutils import Matrix
    arm=bpy.data.objects['Kaitlin']
    for side,sign in [('l',1),('r',-1)]:
        for name,tilt,flex in [('upperarm',15 if sign>0 else 21,-1),('lowerarm',0,-4)]:
            bone=arm.pose.bones[name+'_'+side]
            bone.matrix_basis=Matrix.Identity(4)
            bpy.context.view_layer.update()
            if on:
                centre=Matrix.Translation(bone.head)
                turn=Matrix.Rotation(radians(tilt*sign),4,'Y')@Matrix.Rotation(radians(flex),4,'X')
                bone.matrix=centre@turn@centre.inverted()@bone.matrix
                bpy.context.view_layer.update()
posed=False
for view in views:
    target,yaw,elev,width,w,h,style=shots[view]
    if (view in ('relaxed','silhouette'))!=posed:
        posed=not posed
        arm_pose(posed)
    sweep.hide_render=view not in ('standing','silhouette','boots','outside','ankle')
    if style=='side':
        grazing.location=(-.64,.52,2.47) if view=='shoulder' else (.67,-.42,1.96)
        aim(grazing,target)
    else:
        grazing.location=(-1.5,-.38,1.79)
        aim(grazing,(0,-.10,1.18))
    sky.inputs[1].default_value=.16 if style=='side' else .31
    sc.view_settings.exposure=-.25 if view=='detail' else -.32 if style=='soft' else -.49
    for obj,value in zip((key,fill,rim,grazing),{'soft':(179,78,170,0),'edge':(54,48,90,84),'side':(29,31,43,65)}[style]):
        obj.data.energy=value
    target=Vector(target)
    a=radians(yaw);b=radians(elev)
    distance=cam.data.lens*width/cam.data.sensor_width
    cam.location=target+distance*Vector((sin(a)*cos(b),-cos(a)*cos(b),sin(b)))
    aim(cam,target)
    sc.render.resolution_x=w;sc.render.resolution_y=h
    sc.render.filepath=str(out/(view+'.png'))
    print('RENDER',view,flush=True)
    bpy.ops.render.render(write_still=True)
