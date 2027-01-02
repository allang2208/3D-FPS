"""Create HandBrain's R3 pre-roll in Blender memory without a persisted R2 scene."""
from pathlib import Path
import hashlib,numpy as np
HERE=Path(__file__).resolve().parent
def align(teeth):
    # The R2 author derives a local enamel centroid by iteration over a set.
    # Keep the R3-approved float coordinates for exactly one mesh. Guard against mesh changes.
    raw=(HERE/'enamel.f32').read_bytes()
    if hashlib.sha256(raw).hexdigest()!='3731905a0d175be3c0b58528e9e09894cff4c5cd0eead5cce9d064e661790822':
        raise ValueError('R3 enamel fingerprint changed')
    data=teeth.data
    if data.name!='Sphere' or len(data.vertices)!=1892:raise ValueError('R3 enamel topology changed')
    ref=np.frombuffer(raw,dtype='<f4')
    own=np.empty_like(ref);data.vertices.foreach_get('co',own)
    if np.max(np.abs(ref-own))>1.0e-6:raise ValueError('enamel shape changed, retain and revise as a new branch')
    data.vertices.foreach_set('co',ref)
    data.update()
def create(root):
    p=root/'Tools/HandBrain/R2/author.py'
    text=p.read_bytes()
    if hashlib.sha256(text).hexdigest()!='7572d9a194987905061a495fe6da42cc269790aab21ae491a50776daff6854e5':
        raise ValueError('R2 author revision changed; review the pre-roll first')
    block=text.decode('utf-8-sig').replace('\r\n','\n')
    cut="bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'HandBrain_CombatR2.blend'))"
    if block.count(cut)!=1:raise ValueError('missing R2 scene boundary')
    pre=block.split(cut)[0].replace("OUT = BASE / 'CombatR2'\nOUT.mkdir(exist_ok=True)\n",'')
    if any(n in pre for n in ('OUT','CombatR2','write_text','export_scene')):raise ValueError('non-readonly pre-roll')
    base={'__file__':str(p),'__name__':'b09_seed'}
    exec(compile(pre,str(p),'exec'),base)
    align(base['teeth'])
