"""Offline close-up of the same keyed Blender receiver. The time changes are for the viewing copy only."""
from pathlib import Path
import bpy as b
import json,os,math
Z=Path(__file__).resolve().parent;W=Z.parents[1]/'Work'/Z.name/'Photo05';F=Path(os.getenv('FPS_ART_PRODUCTION','F:/FPSGAMEData/ArtProduction'))
A=F/'SourceAssets/Weapons'/Z.name/'Photo05'
b.ops.wm.open_mainfile(filepath=str(A/'S12K_Photo05.blend'))
sc=b.context.scene;sc.render.engine='CYCLES'
prefs=b.context.preferences.addons['cycles'].preferences;prefs.compute_device_type='OPTIX';prefs.refresh_devices()
for d in prefs.devices:d.use=d.type=='OPTIX'
sc.cycles.device='GPU' if any(d.use for d in prefs.devices) else 'CPU'
sc.cycles.samples=11;sc.cycles.adaptive_threshold=.032;sc.cycles.use_denoising=True
sc.render.use_persistent_data=True;sc.render.use_motion_blur=False
sc.render.resolution_x=1280;sc.render.resolution_y=720;sc.render.resolution_percentage=100
sc.camera=b.data.objects['05 | Action close-up']
b.data.objects['05 | narrow fill'].hide_render=False
timeline=json.loads((W/'timeline.json').read_text('utf8'))
folder=W/'MotionFrames';folder.mkdir(exist_ok=True)
# 30 fps export. 240 Hz samples, 2 per video frame for the draw, 1 for the detail pass.
seq=[]
for clip,frames in [('idle',[0]*11),('draw_first',range(121,212,2)),('idle',[0]*9),('fire',range(0,30)),('idle',[0]*11),('fire_ads',range(0,50,8)),('idle',[0]*5),('fire_ads',range(0,50,8)),('idle',[0]*19)]:
 for i in frames:
  frame=1. if clip=='idle' else timeline[clip]['first']+i/4
  sc.frame_set(int(frame),subframe=frame-int(frame))
  v=b.data.objects['WPN_bolt | R2 compressed'].location.y
  tag='d%07d'%(10000+round(10000*v))
  file=folder/(tag+'.png')
  seq.append(dict(role=clip,frame=frame,file=file.name))
  if file.exists():continue
  sc.render.filepath=str(file);b.ops.render.render(write_still=True)
(W/'motion_frames.json').write_text(json.dumps(seq,indent=1),'utf8')
print('CLIP',len(seq),len({r['file'] for r in seq}),flush=True)
