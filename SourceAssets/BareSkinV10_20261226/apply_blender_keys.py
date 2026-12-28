"""Append the V10 correction tracks after the native rig is assembled, before FBX export."""
from pathlib import Path
import numpy as np

def attach(ob, source_count, key):
    data=np.load(Path(__file__).resolve().parent/'Master'/(key+'.npz'))
    arm=data['p']*[.01,-.01,.01]
    assert len(arm)==source_count and len(ob.data.vertices)>=source_count
    coords=np.empty(3*len(ob.data.vertices),'f')
    ob.data.vertices.foreach_get('co',coords);coords=coords.reshape(-1,3)
    if np.max(np.linalg.norm(coords[:source_count]-arm,axis=1))>.0006:raise ValueError('unexpected V10 arm vertex order')
    coords[:source_count]=arm
    ob.data.vertices.foreach_set('co',coords.ravel())
    ob.shape_key_add(name='Basis',from_mix=False)
    for name in data.files:
        if not name.startswith('JC_'):continue
        sk=ob.shape_key_add(name=name,from_mix=False);sk.value=0.
        posed=coords.copy()
        posed[:source_count]+=data[name]*[.01,-.01,.01]
        sk.data.foreach_set('co',posed.ravel())
    ob['skin_profile']='V10'
