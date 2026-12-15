"""Measure the close pass between the two skinned claws in the working master."""
from pathlib import Path
import bpy, os, sys, json
import numpy as np
from mathutils.kdtree import KDTree
sys.path.insert(0,str(Path(__file__).parent))
from measure_strikes import mesh,scene,rig,geometry
out=Path(os.environ['CHOIR_BATCH'])
x,y,z=geometry(mesh).T
parts=[(x*side>95)&(y>65)&(z<140) for side in [1,-1]]
results={}
v4='V4' in sys.argv
right='right' in sys.argv
for version in ((4,) if right else (3,4) if v4 else (2,3)):
    clip=('RakeRight' if right else 'Rake')+'_V%d'%version
    rig.animation_data.action=bpy.data.actions['A_Choir_'+clip]
    rows=[]
    for i in (range(71) if version==4 else range(36,55)):
        scene.frame_set(i)
        p=geometry(mesh.evaluated_get(bpy.context.evaluated_depsgraph_get()))
        near,far=[p[m] for m in parts]
        if right:near,far=far,near
        tree=KDTree(len(far))
        for j,v in enumerate(far):tree.insert(v,j)
        tree.balance()
        gap=min(tree.find(v)[2] for v in near)
        if version==4 and i in (21,25,29,32,36,40):
            k=int(p[:,2].argmin())
            weights=[(mesh.vertex_groups[g.group].name,round(g.weight,3)) for g in mesh.data.vertices[k].groups]
            print('RAKE floor',i,p[k].round(2).tolist(),weights,flush=True)
        rows.append(dict(frame=i,nearest_points_cm=gap,min_z_cm=float(near[:,2].min()),surface_floor_cm=float(p[:,2].min())))
    results[clip]=rows
    print('RAKE',version,'closest surfaces',min(rows,key=lambda k:k['nearest_points_cm']),'min height',min(r['min_z_cm'] for r in rows))
if not v4:
    rig.animation_data.action=bpy.data.actions['A_Choir_Bite_V3']
    floor=[]
    for i in range(63):
        scene.frame_set(i)
        p=geometry(mesh.evaluated_get(bpy.context.evaluated_depsgraph_get()))
        floor.append(float(p[:,2].min()))
    print('BITE min z',min(floor),'at',floor.index(min(floor)))
    results['Bite_V3_min_z_cm']=floor
(out/'claw_clearance.json').write_text(json.dumps(results,indent=2),encoding='utf8')
