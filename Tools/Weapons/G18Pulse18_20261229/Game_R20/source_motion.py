"""Read the authored root and muzzle paths from the existing 60 Hz hand masters.
These are the two donor clocks shared by the paired weapons, not new clips.
"""
from pathlib import Path
import bpy, json, os
src=Path(__file__).resolve().parent
art=Path(os.environ.get('FPS_ART_ROOT','F:/FPSGAMEData/ArtProduction/SourceAssets'))/'Weapons'
out=src.parents[3]/'Work'/src.parent.name/src.name
for family,stem,keys in [('Dual1911','1911',('reload','reload_empty','holster','equip')),('DualDW715','DW715',('single_0_1','speed_0','holster','equip'))]:
    base=art/(family+'_MW19_20261220')/'Master'
    bpy.ops.wm.open_mainfile(filepath=str(next(base.glob('*.blend'))),load_ui=False)
    scene=bpy.context.scene
    rigs=[o for o in scene.objects if o.type=='ARMATURE' and 'WPN_root' in o.pose.bones]
    print('RIG', [r.name for r in rigs],flush=True)
    for key in keys:
        tracks={}
        for side in 'RL':
            action=bpy.data.actions.get('A_'+family+'_'+side+'_'+key)
            if action is None: continue
            rig=next((r for r in rigs if r.name==action.slots[0].identifier[2:] or r.name.endswith('_'+side)),None)
            if not rig: continue
            rig.animation_data_create()
            rig.animation_data.action=action;rig.animation_data.action_slot=action.slots[0]
            tracks[side]=(rig,int(action.frame_range[1]))
        if not tracks:continue
        curves={s:[] for s in tracks}
        for frame in range(1,max(t[1] for t in tracks.values())+1):
            scene.frame_set(frame)
            for side,(r,n) in tracks.items():
                def at(bone):
                    p=r.matrix_world @ r.pose.bones[bone].matrix
                    return [round(x,5) for x in p.translation]
                tip=next((b for b in ['WPN_SOCKET_Muzzle','WPN_FrontSight','WPN_Barrel'] if b in r.pose.bones),None)
                curves[side].append(at('WPN_root')+at(tip))
        (out/(stem+'_'+key+'.json')).write_text(json.dumps(curves))
