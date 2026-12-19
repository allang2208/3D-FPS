"""Resolve the actual 1P clip names, not a wildcard match on similarly named retired takes."""
import json,re,itertools
from pathlib import Path
tool=Path(__file__).resolve().parent
proj=tool.parents[1]
w=proj/'Work'/tool.name
weapons=proj/'Content/Weapons'
clips=set()
pairs=[]
def clip(path):clips.add(path+'.uasset')
names={'M1911':'N9','PitViper2011':'PitViper2011','DesertEagle':'DE50','G18':'G18'}
for main,off in itertools.product(names,repeat=2):
    pairs.append([main,off])
for weap,name in names.items():
    for side in ('r','l'):
        stem=f'A_Dual_{name}_{side}_'
        roles='idle idle_empty fire fire_last sprint sprint_empty reload reload_empty inspect inspect_empty equip equip_empty yield yield_empty holster holster_empty'.split()
        roles.extend('quickcombat'+l+m+e for l in ('','_left') for m in ('','_fitted','_long') for e in ('','_empty'))
        for k in roles:
            strike=k.startswith('quickcombat') and (('_left' in k)==(side=='l'))
            if name=='G18':
                if k.startswith(('quickcombat','equip','holster','yield')):
                    if strike:clip(f'G18/DualSpinR3_20261218/{side}/Animations/'+stem+k)
                    clip(f'G18/DualActions_20261218/{side}/Animations/'+stem+k)
                else:
                    for m in (['','_xmaglrg','_drum'] if k.startswith(('reload','inspect')) else ['']):
                        clip(f'G18/X13_R2_20261218/Dual/{side}/Animations/'+stem+k+m)
            else:
                if not strike or name=='DE50':k=k.replace('_fitted','').replace('_long','')
                clip(f'PistolFamily/R3/{weap}/{side}/Animations/'+stem+k)
                if k.startswith('sprint'):clip(f'PairSprintV5_20261218/{weap}/{side}/'+stem+k)
    for where in ['Single','Left']:
        if name=='DE50' and where=='Left':continue
        roles='idle idle_empty equip_charge equip_charge_empty fire fire_last aim aim_empty aim_fire aim_fire_last inspect inspect_empty sprint sprint_empty reload reload_empty quickcombat quickcombat_empty'.split()
        if name=='G18':roles+=['equip','equip_empty','tactical_sprint','tactical_sprint_empty']
        for k in roles:
            # Lone left N9/Viper ADS uses ConfigureLoneSight and the regular fire clip.
            if where=='Left' and name in ('N9','PitViper2011') and k.startswith('aim'):continue
            if name=='DE50':
                if k.startswith('aim'):continue
                folder='DesertEagle/'+('R13' if k.startswith('inspect') else 'R12')
            elif name=='G18':folder='G18/X13_R2_20261218'
            elif name=='N9' and where=='Single':folder='NightjarN9/R5'
            else:folder='PistolFamily/R3/'+weap
            for m in (['','_xmaglrg','_drum'] if name=='G18' and k.startswith(('reload','inspect')) else ['']):
                clip(f'{folder}/{where}/Animations/A_{name}_{k}{m}')
                if name=='G18' and where=='Single' and k.startswith('reload'):clip(f'{folder}/{where}/Animations/A_G18_aim_{k}{m}')
        if name in ('N9','PitViper2011'):
            for dry in ('','_empty'):clip(f'PistolTactical20261218/{weap}/{where}/A_{name}_tactical_sprint{dry}')
for role,n,dry in itertools.product(('miss','hit'),range(1,4),('','_empty')):
    for tag,stem in [('DesertEagle','DE50'),('PitViper2011','PitViper2011'),('M1911','N9')]:
        for hand in (['Single'] if tag=='DesertEagle' else ['Single','Left']):
            clip(f'PistolFamily/R3/Melee_20261219/{tag}/{hand}/Animations/A_{stem}_melee_{role}_{n:02}{dry}')
    if not dry:clip(f'G18/X13_R2_20261218/Single/Animations/A_G18_melee_{role}_{n:02}')
ini=(proj/'Config/DefaultGame.ini').read_text(encoding='utf-8-sig')
cook=re.findall(r'^\+DirectoriesToAlwaysCook=\(Path="/Game/Weapons/([^"]+)"\)',ini,re.M)
waves=set()
for family,prefix,groups in [('NightjarN9/R5','N9',dict(Equip=2,EquipEmpty=1,Inspect=20,InspectEmpty=19,Reload=9,Empty=9)),
    ('DesertEagle/R12','DE50',dict(Equip=3,Reload=6,Empty=8,Inspect=11))]:
    for group,n in groups.items():
        for i in range(n):waves.add(f'{family}/Audio/S_{prefix}_{group}{i}.uasset')
    waves.add(f'{family}/Audio/S_{prefix}_FireLast.uasset')
for k in ('G18X13Bank.inl','G18WeaponAssets.h'):
    for s in re.findall(r'/Game/Weapons/([^".]+/S_[^".]+)',(proj/'Source/FPSGAME/Weapons'/k).read_text()):
        waves.add(s+'.uasset')
all_files=clips|waves
report=dict(ordered_pairs=pairs,clip_paths=sorted(clips),wave_paths=sorted(waves),missing=sorted(s for s in all_files if not (weapons/s).is_file()),
    cook_gaps=sorted(s for s in all_files if not any(s.startswith(r+'/') for r in cook)))
(w/'inventory.json').write_text(json.dumps(report,indent=2))
for k,x in report.items():print(k,len(x),x[:10] if k in ('missing','cook_gaps') else '')
