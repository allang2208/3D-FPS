"""Photograph a saved PBR collection in a temporary Cycles studio. Never save over the .blend.
blender -b --factory-startup --disable-autoexec -P render_model.py -- <model directory> <review folder> [camera ...]
"""
from pathlib import Path
from mathutils import Vector
import bpy,sys,json
arg=sys.argv[sys.argv.index('--')+1:]
source=Path(arg[0]).resolve()/'RL01_Master.blend'
out=Path(arg[1]).resolve()
out.mkdir(parents=True,exist_ok=True)
(out/'Inline').mkdir(exist_ok=True)
bpy.ops.wm.open_mainfile(filepath=str(source),load_ui=False,use_scripts=False)
s=bpy.context.scene
principal=next(c for c in s.collection.children if 'PBR' in c.name)
for c in s.collection.children:
    c.hide_render=c!=principal
parts=[o for o in principal.all_objects if o.type=='MESH']
mats={m for o in parts for m in o.data.materials if m}
receipts={'source':str(source),'collection':principal.name,'mesh_parts':len(parts),'materials':{},'views':{}}
for mat in mats:
    images={}
    for node in mat.node_tree.nodes:
        if node.type!='TEX_IMAGE' or not node.image or not any(o.is_linked for o in node.outputs):continue
        im=node.image
        path=Path(bpy.path.abspath(im.filepath)).resolve()
        if not path.is_file() or list(im.size)!=[4096,4096]:
            raise RuntimeError(str((path,list(im.size))))
        images[node.name]=[path.name,list(im.size),im.colorspace_settings.name]
    receipts['materials'][mat.name]=images
    if not {'BaseColor','ORM','NormalGL','Emissive'}.issubset(images):raise RuntimeError(mat.name)
print(json.dumps(receipts),flush=True)
rig=bpy.data.collections.new('Review studio')
s.collection.children.link(rig)
def link(o):rig.objects.link(o);return o
def mm(v):return Vector(v)*.001
world=bpy.data.worlds.new('Neutral tent')
s.world=world;world.use_nodes=True
world.node_tree.nodes['Background'].inputs[0].default_value=(.68,.746,.83,1)
world.node_tree.nodes['Background'].inputs[1].default_value=.46
def box(label,pos,w,h,energy,color,target=(0,0,0)):
    dat=bpy.data.lights.new(label,'AREA');dat.color=color;dat.shape='RECTANGLE'
    dat.size=w*.001;dat.size_y=h*.001;dat.energy=energy*1.e-6
    ob=link(bpy.data.objects.new(label,dat));ob.location=mm(pos)
    ob.rotation_euler=(mm(target)-ob.location).to_track_quat('-Z','Y').to_euler()
    return ob
box('Silk',(-60,-76,115),142,60,182000,(1,.967,.92))
box('Edge strip',(56,53,74),112,14,184000,(.745,.88,1))
box('Ceiling',(29,46,116),101,80,83000,(1,.99,.975))
box('Side card',(56,-94,12),93,76,73000,(.88,.93,1))
box('Aperture',(-96,44,5),24,93,34500,(1,.95,.91))
box('Nose',(-119,-40,33),57,84,54000,(.855,.922,1))
box('Heel',(105,7,23),17,78,47500,(1,.904,.81))
box('Lens',(-83,71,-23),29,8,6400,(1,.895,.82))
box('Foot',(-34,-80,-18),110,14,11050,(.85,.93,1))
# Only a seamless studio floor is added. No changes to part materials, subdivision, textures, or geometry.
floor_z=min((o.matrix_world@Vector(p)).z for o in parts for p in o.bound_box)-.00001
me=bpy.data.meshes.new('Sweep')
me.from_pydata([(x,y,floor_z) for x,y in [(-5,-5),(5,-5),(5,5),(-5,5)]],[],[(0,1,2,3)])
base=link(bpy.data.objects.new('Slate grey',me))
paper=bpy.data.materials.new('Pearl grey');paper.use_nodes=True
bs=paper.node_tree.nodes['Principled BSDF'];bs.inputs['Base Color'].default_value=(.165,.184,.207,1);bs.inputs['Roughness'].default_value=.83
me.materials.append(paper)
s.render.engine='CYCLES'
prefs=bpy.context.preferences.addons['cycles'].preferences
prefs.compute_device_type='OPTIX'
devices=prefs.get_devices_for_type('OPTIX')
if any(d.type=='OPTIX' for d in devices):
    for d in devices:d.use=d.type=='OPTIX'
    s.cycles.device='GPU'
s.cycles.samples=48;s.cycles.max_bounces=7;s.cycles.diffuse_bounces=3
s.cycles.use_denoising=True;s.cycles.adaptive_threshold=.019
s.render.use_simplify=False;s.render.film_transparent=False
s.render.resolution_percentage=100
s.render.image_settings.file_format='PNG'
s.render.image_settings.color_mode='RGB';s.render.image_settings.color_depth='8'
s.render.image_settings.compression=24
s.view_settings.view_transform='AgX';s.view_settings.look='AgX - Medium High Contrast'
s.view_settings.exposure=.13
cam=bpy.data.cameras.new('Studio')
o=link(bpy.data.objects.new('Studio',cam));s.camera=o
cam.clip_start=.0002;cam.clip_end=20;cam.sensor_fit='HORIZONTAL'
views={
    '01_Front':((-.97,-1,.502),105,(-2,0,-4.8),.287,2688),
    '02_Rear':((.917,-1,.60),105,(1,0,-4.6),.29,2688),
    '03_Optic':((-1,-.59,.24),57,(-31.8,-2,.65),.18,2560),
    '04_Controls':((-.32,-.51,1),76,(.6,-2,12),.226,2400),
}
if source.parent.name=='Model_R3':
    views.update({
        '05_Pad':((.33,-1,.87),30.2,(1,0,14.85),.124,2400),
        '06_Tail':((1,-.72,.23),35.5,(38.6,-1.0,0),.151,2560),
        '07_Saddle':((.48,-1,.34),16.9,(-13.4,-11,-22.20),.115,2400),
        '08_Case':((.51,-1,.28),29.0,(22.8,-14.4,.0),.142,2592),
    })
    # Grazing strips reveal the rounded rubber shoulders and the stepped recess.
    # Keep the original studio lighting for the R2-matched views.
    extra={
        '05_Pad': [box('Pad | cross light',(-55,18,39),13,53,22200,(1,.91,.8),(1,0,15))],
        '06_Tail': [box('Tail | edge',(61,61,20),17,61,37300,(.84,.94,1),(41,0,0)),
                    box('Tail | return',(88,-42,-9),52,31,13300,(1,.9,.78),(41,0,0))],
        '07_Saddle':[box('Socket | reveal',(-46,-80,-19),33,27,18100,(.89,.945,1),(-14,-11,-22)),
                     box('Socket | side',(41,-47,-9),10,38,16500,(1,.89,.75),(-14,-11,-22))],
        '08_Case':[box('Recess | rake',(76,-46,9),18,52,25000,(1,.92,.84),(24,-14,2)),
                   box('Recess | return',(-18,-94,-19),40,29,17200,(.85,.945,1),(24,-14,2))]
    }
else:extra={}
for name in (arg[2:] or views):
    for group,lights in extra.items():
        for light in lights:light.hide_render=(name!=group)
    direction,width,centre,distance,h=views[name]
    o.location=mm(centre)+Vector(direction).normalized()*distance
    o.rotation_euler=(-Vector(direction)).to_track_quat('-Z','Y').to_euler()
    cam.lens=distance*1000*36/width
    s.render.resolution_x=3840;s.render.resolution_y=h
    filename='RL01_'+source.parent.name.removeprefix('Model_')+'_'+name+'.png'
    s.render.filepath=str(out/filename)
    print('Render',filename,flush=True)
    bpy.ops.render.render(write_still=True)
    # Also deliver a smaller copy of the same unretouched camera frame for inline display.
    buf=bpy.data.images.load(str(out/filename),check_existing=False)
    buf.scale(1440,round(h*1440/3840))
    buf.filepath_raw=str(out/'Inline'/filename);buf.file_format='PNG';buf.save()
    bpy.data.images.remove(buf)
    receipts['views'][name]=dict(camera=direction,width_mm=width,centre_mm=centre,distance_m=distance,resolution=[3840,h],accent_lights=[l.name for l in extra.get(name,[])])
    (out/'frames.json').write_text(json.dumps(receipts,ensure_ascii=False,indent=2),encoding='utf8')
