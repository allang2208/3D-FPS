"""Load the original local compact V5 takes and their own meshes, independently of the new rig."""
from pathlib import Path
import numpy as np,bpy,json
tool=Path(__file__).resolve().parent
pr=tool.parents[1];job=pr/'Work'/tool.name
ori=pr/'SourceAssets/DualPistolQuickCombat20260920/SpinRecoveryV5/M1911'
for side in 'rl':
    bpy.ops.wm.open_mainfile(filepath=str(ori/side/f'M1911_{side}_QuickCombat_Editable.blend'),load_ui=False)
    scene=bpy.context.scene
    rig=bpy.data.objects['SK_M1911_Manny'];rig.data.pose_position='POSE'
    names=[b.name for b in rig.data.bones]
    parents=[b.parent.name if b.parent else '' for b in rig.data.bones]
    print(side,len(names),list(rig.scale),len(scene.objects))
    vertices=[];faces=[];slots=[];corners=[];bindings=[];materials=[];parts=[]
    for o in scene.objects:
        if o.type!='MESH' or not o.name.startswith('M1911_') or len(o.vertex_groups)!=1 or not o.material_slots[0].name.startswith('M_M1911_Hero_'):continue
        k=o.vertex_groups[0].name
        surf=o.material_slots[0].name.removeprefix('M_M1911_Hero_')
        if surf not in materials:materials.append(surf)
        m=o.data
        m.calc_loop_triangles()
        local=rig.matrix_world.inverted()@o.matrix_world
        pts=np.array([local@v.co for v in m.vertices],float)*100.
        faces.append(np.array([list(t.vertices) for t in m.loop_triangles])+sum(map(len,vertices)))
        uv=np.asarray([list(t.uv) for t in m.uv_layers.active.data])
        corners.append(uv[np.array([list(t.loops) for t in m.loop_triangles])])
        bindings.extend([names.index(k)]*len(pts));slots.extend([3+materials.index(surf)]*len(m.loop_triangles))
        vertices.append(pts);parts.append(o.name)
    v=np.vstack(vertices);print('V5',side,materials,len(vertices),v.min(0).round(2),v.max(0).round(2))
    np.savez(job/(side+'_gun.npz'),v=v,t=np.vstack(faces),uv=np.vstack(corners),owner=bindings,slot=slots,mats=materials,parts=parts)
    out=dict(names=names,parents=parents,rest=np.array([b.matrix_local for b in rig.data.bones],float))
    for lead in 'rl':
        for empty in [False,True]:
            tag='quickcombat'+('_left' if lead=='l' else '')+('_empty' if empty else '')
            a=bpy.data.actions[f'Dual_M1911_{side}_{tag}']
            rig.animation_data.action=a;rig.animation_data.action_slot=a.slots[0]
            m=[]
            for f in range(97):
                scene.frame_set(f//2,subframe=(f%2)*.5)
                m.append([np.array(rig.pose.bones[n].matrix,dtype=float) for n in names])
            out[tag]=np.array(m)
    for k in out:
        if k not in ('names','parents'):out[k][...,:3,3]*=100
    np.savez(job/(side+'_v5.npz'),**out)
    print('Sampled',side,flush=True)
