"""Blender -b -t 2 --factory-startup --disable-autoexec --offline-mode --python-exit-code 1 -P actions.py -- <Weapons> <new directory>"""
from pathlib import Path
import sys,bpy,numpy as np,json,hashlib
args=sys.argv[sys.argv.index('--')+1:]
root,dest=map(Path,args[:2])
shared=args[2:]==['--shared']
dest=dest.resolve();root=root.resolve()
dest.mkdir(parents=True,exist_ok=False)
def fingerprint(action):
    h=hashlib.sha256()
    count=points=0
    for layer in action.layers:
        for strip in layer.strips:
            for bag in strip.channelbags:
                for f in bag.fcurves:
                    h.update(json.dumps([f.data_path,f.array_index,f.extrapolation]).encode())
                    n=len(f.keyframe_points)
                    count+=1
                    points+=n
                    for attr in ('co','handle_left','handle_right','interpolation'):
                        values=np.empty(n,dtype='i4') if attr=='interpolation' else np.empty(n*2,dtype='f4')
                        f.keyframe_points.foreach_get(attr,values)
                        h.update(values.tobytes())
    return dict(curves=count,keys=points,frames=list(action.frame_range),signature=h.hexdigest())
def extract(path):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    with bpy.data.libraries.load(str(path),link=False) as (src,out):
        out.actions=[n for n in src.actions if shared or n.startswith(('N9_','A_Dual1911_'))]
    if any(a.library for a in out.actions) or not out.actions:raise RuntimeError(str(path))
    return {a.name:fingerprint(a) for a in out.actions}
evidence={}
sources=[('R5','NightjarN9_20261217/R5/Animation/N9_V9_ActionLibrary_R5.blend'),('MW19','Dual1911_MW19_20261220/Master/Dual1911_MW19_V9_R2.blend')]
if shared:
    sources=[('Mix','DualPistolFit_20261217/R3/Master/Dual_V9_Whip_R3.blend')]
    for side in ['Single','Left']:
        sources.extend([('Melee'+side,f'PistolMeleeR2_20261219/Motion/Export/M1911/{side}/N9_{side}_Bash.blend'),
                        ('Tactical'+side,f'PistolTactical_20261218/Export/M1911/{side}/N9_Tactical.blend')])
for branch,p in sources:
    original=extract(root/p)
    result=dest/(branch+'_actions.blend')
    bpy.data.libraries.write(str(result),set(bpy.data.actions),fake_user=True,compress=True)
    if original!=extract(result):raise RuntimeError(branch+' curves changed')
    evidence[branch]=dict(source=p,sha256=hashlib.sha256((root/p).read_bytes()).hexdigest(),actions=original)
    print(branch,len(original),sum(v['keys'] for v in original.values()),flush=True)
(dest/'actions.json').write_text(json.dumps(evidence,indent=1),encoding='utf8')
