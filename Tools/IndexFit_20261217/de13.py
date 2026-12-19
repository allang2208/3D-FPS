"""Keep R12 NLA, prop, sound and camera intact. Replace only local contact key coordinates."""
from pathlib import Path
import numpy as np,bpy,json
tool=Path(__file__).resolve().parent;work=tool.parents[1]/'Work'/tool.name
out=work/'DE13'
d=np.load(out/'V9_Index_R13.npz');zone=d['zone']
bpy.ops.wm.open_mainfile(filepath=str(d['base']),load_ui=False)
bpy.context.preferences.filepaths.save_version=0
sc=bpy.context.scene;sc.name='DE-50X + V9   /   R13'
hands=bpy.data.objects['V9_Surface']
keys=hands.data.shape_keys
buf=np.empty((len(hands.data.vertices),3),'f')
for i,pts in zip(d['ids'],d['coords']):
    key=keys.key_blocks['R10_Inspect_%03d'%(i+1)]
    key.data.foreach_get('co',buf.ravel());buf[zone]=pts
    key.data.foreach_set('co',buf.ravel())
sc['R13']='V9 / inspect • right index, skin only. R12 timing retained.'
sc.frame_set(5445)
bpy.ops.wm.save_as_mainfile(filepath=str(out/'DE50X_V9_Standard_R13.blend'),compress=True,relative_remap=False)
print('Saved R13',len(d['ids']))
