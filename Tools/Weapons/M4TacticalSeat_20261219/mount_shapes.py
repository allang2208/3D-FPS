"""Read the editable guard sources and extract the active M4 light in the same local rail frame."""
from pathlib import Path
import bpy,numpy as np,sys,re,json
from mathutils import Matrix,Vector
root=Path(__file__).resolve().parents[3]
batch,output=map(lambda p:Path(p).resolve(),sys.argv[sys.argv.index('--')+1:])
fit=root/'SourceAssets/DualTactical20261008/FitReview/Repaired'
assets={'factory':root/'SourceAssets/M4HK416Replica20260910/M4_HK416_Adapted_Editable.blend','frost':batch/'M4FrostArcane_20261213/Source/M4_FrostArcane_Master.blend','energy':batch/'M4EnergyAccelerator_20261213/Source/M4_EnergyAccelerator_Master.blend'}
for k,p in assets.items():
    bpy.ops.wm.open_mainfile(filepath=str(p),load_ui=False,use_scripts=False)
    items=[o for o in bpy.context.scene.objects if o.type=='MESH']
    print(k,len(items),p)
    focus=sorted(items,key=lambda o:-len(o.data.vertices))
    candidates=focus[:4]+[o for o in focus[4:] if re.search(r'siderail|claw|shield|handguard|qd[_ ]|侧轨|护木|bottomrail|barrel_rail',o.name,re.I)]
    for ob in candidates[:16]:
        coords=np.array([tuple(ob.matrix_world@Vector(v)) for v in ob.bound_box])*1000
        print(ob.name,len(ob.data.vertices),coords.min(0).round(1),coords.max(0).round(1),len(ob.modifiers))
    print('materials',[m.name for m in focus[0].data.materials if m and re.search(r'handguard|rail|claw|silver|grip|battery|energy|barrel|shroud',m.name,re.I)][:16])
for i in [1,2]:
    bpy.ops.wm.open_mainfile(filepath=str(fit/f'M4-flashlight-{i}.blend'),load_ui=False,use_scripts=False)
    ob=next(o for o in bpy.context.scene.objects if o.type=='MESH')
    me=ob.data;me.calc_loop_triangles()
    T=Matrix(json.loads((fit/'manifest.json').read_text(encoding='utf8'))[f'M4-flashlight-{i}']['canonical']).inverted()
    x=np.array([tuple(T@(ob.matrix_world@v.co)*1000) for v in me.vertices])
    f=np.array([tuple(t.vertices) for t in me.loop_triangles])
    ids=np.array([t.material_index for t in me.loop_triangles])
    for j,m in enumerate(me.materials):
        v=x[np.unique(f[ids==j])]
        if len(v)>0:print(i,m.name,len(v),v.min(0).round(3),v.max(0).round(3))
    np.savez(output/f'Light{i}.npz',p=x,f=f,id=ids)
