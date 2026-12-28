from pathlib import Path
import sys,json,bpy
sys.path.insert(0,str(Path(__file__).resolve().parent))
from paths import *
sc=bpy.context.scene
sc.render.resolution_x=1600;sc.render.resolution_y=900;sc.render.resolution_percentage=100
sc.render.engine='CYCLES';sc.cycles.samples=16;sc.cycles.use_denoising=True;sc.render.use_sequencer=False
prefs=bpy.context.preferences.addons['cycles'].preferences
prefs.compute_device_type='OPTIX';prefs.refresh_devices()
for d in prefs.devices:d.use=d.type=='OPTIX'
sc.cycles.device='GPU' if any(d.use for d in prefs.devices) else 'CPU'
report=dict(file=Path(bpy.data.filepath).name,frames=sc.frame_end,fps=sc.render.fps,
    assets=[dict(name=q.name,embedded=bool(q.packed_file)) for q in bpy.data.images if q.source=='FILE'],
    sound=[dict(name=s.name,packed=bool(s.packed_file)) for s in bpy.data.sounds],
    strips={o.name:len(o.animation_data.nla_tracks[0].strips) for o in sc.objects if o.animation_data and o.animation_data.nla_tracks},
    actions=[a.name for a in bpy.data.actions if len(a.slots)==7])
print(report['strips'],report['sound'],len(report['actions']),flush=True)
(FINAL/'Scene.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8')
for f in (2392,2519,1580):
    sc.frame_set(f);sc.render.filepath=str(MOV/f'Cycles_{f}.png')
    bpy.ops.render.render(write_still=True)
