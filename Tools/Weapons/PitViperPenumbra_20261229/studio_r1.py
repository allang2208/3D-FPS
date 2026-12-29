"""DEB-01 studio and single-sided inspection. The authoring files are read only."""
from pathlib import Path
import bpy, sys, json, math
from mathutils import Vector, Quaternion
args=sys.argv[sys.argv.index('--')+1:]
base,out=map(Path,args[:2])
revision=next((v for v in ('R4','R3','R2') if base.name.startswith('Model_'+v)),'R1')
master=base/f'Master/PitViper2011_DEB01_{revision}.blend'
game=base/'GameMesh/PitViper2011_DEB01_Game.blend'
art=out/'Passes';art.mkdir(exist_ok=True,parents=True)
specs={
 'Hero':((0,-43.24,-18.93),(490,-214,157),286,-.115,2520,1740),
 'Port':((0,-43.24,-34.43),(410,0,0),284,0,2440,1504),
 'Rear':((6,17,21.0),(341,385,223),121,0.045,1600,1050),
 'Nose':((0,-138.8,17.1),(307,-215,139),96,-.125,1500,1000),
 'Display':((9,14.1,20.75),(407,73,96),88,.025,1500,1000),
 'Grip':((6,35,-54),(450,-103,92),101,-.17,1500,1100),
 'Other':((0,-43.24,-34.43),(-410,0,0),284,0,2220,1368),
 'Lever':((10,0,0),(436,-83,45),87,.066,1460,940)
}
if revision in ('R3','R4'):
    specs.update({
      'TabSide':((0,42.839,7.262),(410,0,0),64.09,0.,1768,1462),
      'TabRear':((8,43.65,6.81),(355,354,198),65.1,.015,1768,1462),
      'TabRight':((0,42.839,7.262),(-410,0,0),64.09,0.,1650,1364),
      'TabDetail':((12,45.,4.),(468,76,102),56.1,0.,1728,1152)})
if revision=='R4':
    specs.update({
      'FrontCorner':((14.8,36.91,9.23),(430,-208,180),26.1,-.12,1512,966),
      'TailCorner':((13.8,54.19,5.5),(396,248,150),26.,-.065,1512,966),
      'PadCorner':((11.5,57.35,-1.48),(475,162,83),31.8,.028,1512,966)})
def gpu(sc):
    sc.render.engine='CYCLES'
    pref=bpy.context.preferences.addons['cycles'].preferences
    pref.compute_device_type='OPTIX';pref.refresh_devices()
    sc.cycles.device='CPU'
    for device in pref.devices:
        device.use=device.type=='OPTIX'
        if device.use:sc.cycles.device='GPU'
    sc.cycles.use_adaptive_sampling=True;sc.cycles.adaptive_threshold=.037
    sc.cycles.samples=24 if sc.cycles.device=='GPU' else 12
    sc.cycles.use_denoising=True;sc.cycles.max_bounces=4;sc.cycles.transparent_max_bounces=32
    sc.render.film_transparent=True;sc.render.image_settings.file_format='PNG'
    sc.render.image_settings.color_mode='RGBA';sc.render.resolution_percentage=100
    sc.render.use_persistent_data=True
    sc.view_settings.view_transform='Khronos PBR Neutral'
    sc.view_settings.exposure=-.5;sc.view_settings.gamma=1.09
def setup(kind):
    src=master if kind=='Master' else game
    bpy.ops.wm.open_mainfile(filepath=str(src),load_ui=False)
    sc=bpy.context.scene
    if kind!='Master':
        with bpy.data.libraries.load(str(master),link=False) as (lib,dst):
            dst.collections=[x for x in lib.collections if 'Luminaires' in x]
            dst.worlds=['Reflector']
        for col in dst.collections:sc.collection.children.link(col)
        sc.world=dst.worlds[0]
        for c in sc.collection.children:
            if c.name.startswith('LOD'):c.hide_viewport=c.hide_render=not c.name.startswith('LOD0')
    gpu(sc)
    cam=bpy.data.cameras.new('Inspection')
    obj=bpy.data.objects.new('Inspection',cam);sc.collection.objects.link(obj)
    cam.type='ORTHO';cam.clip_end=5000;sc.camera=obj
    print('DEB01 source',str(src),sc.cycles.device,'lights',sum(ob.type=='LIGHT' for ob in sc.objects),flush=True)
    return sc,obj
def cull():
    # Additional comparison pass only. Backfacing polygons become transparent to the inspection camera.
    for m in bpy.data.materials:
        if not m.node_tree:continue
        t=m.node_tree
        for node in list(t.nodes):
            if node.type!='OUTPUT_MATERIAL' or not node.inputs['Surface'].links:continue
            original=node.inputs['Surface'].links[0].from_socket
            geom=t.nodes.new('ShaderNodeNewGeometry');transparent=t.nodes.new('ShaderNodeBsdfTransparent')
            mix=t.nodes.new('ShaderNodeMixShader')
            t.links.new(geom.outputs['Backfacing'],mix.inputs[0])
            t.links.new(original,mix.inputs[1]);t.links.new(transparent.outputs[0],mix.inputs[2])
            t.links.new(mix.outputs[0],node.inputs['Surface'])
def shot(sc,obj,kind,view):
    target,offset,scale,roll,w,h=specs[view]
    obj.location=Vector(target)+Vector(offset)
    obj.rotation_euler=((-Vector(offset)).to_track_quat('-Z','Y')@Quaternion((0,0,1),roll)).to_euler()
    obj.data.ortho_scale=scale
    sc.render.resolution_x=w;sc.render.resolution_y=h
    sc.render.filepath=str(art/(kind+'_'+view+'.png'))
    bpy.ops.render.render(write_still=True)
    print('DEB01 rendered',kind,view,flush=True)
for kind in ['LOD0','Master']:
    if kind not in args and 'both' not in args:continue
    sc,cam=setup(kind)
    for v in specs:
        if 'all' in args or v in args:shot(sc,cam,kind,v)
    if kind=='LOD0' and ('all' in args or 'Cull' in args):
        cull()
        for v in (('Rear','Port','TabSide') if revision in ('R3','R4') else ('Rear','Port')):
            shot(sc,cam,'Cull',v)
(out/'studio.json').write_text(json.dumps(dict(master=str(master),game=str(game),views=specs,diagnostic='Cull uses transparent backfaces in memory only'),indent=2))
