"""Read the production serpent sequences, with no world, animation tick or asset write."""
from pathlib import Path
import json,sys,os
sys.dont_write_bytecode=True
tools=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(tools/'Build'))
from ue_python_queue import require_ue_ticket
require_ue_ticket(__file__)
import unreal as ue

root=Path(os.getenv('FPSGAME_DATA',(tools.parent/'Content').resolve().parent))
out=root/'ArtProduction/BelltailSerpent/CombatAlignment_20261230'
base='/Game/Monsters/BelltailSerpent'
opts=ue.AnimPoseEvaluationOptions()
opts.optional_skeletal_mesh=ue.load_asset(base+'/SK_BelltailSerpent')
opts.incorporate_root_motion_into_pose=False
ext=ue.AnimPoseExtensions
space=ue.AnimPoseSpaces.WORLD
points={'left':('head',(8.1615,276.5534,12.1151)),'right':('head',(-8.4043,276.5604,12.1246)),
        'upper':('head',(0,290.5508,31.0163)),'lower':('jaw',(0,278.5232,-11.3716)),
        'head':('head',None),'hammer':('tail_hammer',None),'tip':('tail_hammer_tip',None),
        'neck':('neck_collar',None),'throat':('throat_core',None),'belly':('abdomen_05',None)}
groups={'V5/A_BT51_':'FangBite CoilLunge TailHammerSweep TailSlamDoubleBite SonicShriek TailDrum',
        'V5/A_BT5_':'Idle Slither Pursuit IdleToSlither SlitherToIdle HitReact Pushback IdleToStun Stun Stun_WeakpointOpen StunToIdle Death',
        'A_Belltail_':'Awaken'}
result={}
for prefix,names in groups.items():
    for move in names.split():
        seq=ue.load_asset(base+'/Animations/'+prefix+move)
        if not seq:raise RuntimeError(move)
        count=round(seq.get_play_length()*60)
        record=result[move]=dict(asset=seq.get_path_name(),intervals=count,frames=[])
        for i in range(count+1):
            pose=ext.get_anim_pose_at_time(seq,min(seq.get_play_length(),i/60.),opts)
            row={}
            for name,(bone,xyz) in points.items():
                t=ext.get_bone_pose(pose,bone,space)
                p=t.translation
                if xyz:
                    ref=ext.get_ref_bone_pose(pose,bone,space)
                    p=t.transform_location(ref.inverse_transform_location(ue.Vector(*xyz)))
                row[name]=[round(x,4) for x in (p.y,-p.x,p.z)]
            record['frames'].append(row)
out.mkdir(parents=True,exist_ok=True)
(out/'sequences.json').write_text(json.dumps(result,separators=(',',':')),encoding='utf8')
print('Belltail production pose samples',sum(len(r['frames']) for r in result.values()))
