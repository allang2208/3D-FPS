from pathlib import Path
import re,json
w=Path(__file__).resolve().parent;r=w.parents[2];g=r/'Source/FPSGAME';c=r/'Content'
files=['NPC/MountainObservatoryScientist.cpp','NPC/MountainObservatoryAssistant.cpp','WorldGeneration/QuarryWorkerActor.cpp','WorldGeneration/LumberMillWorkerActor.cpp','Fishing/FishingVisuals.cpp']
files+=['WorldGeneration/'+f.name for f in (g/'WorldGeneration').glob('Outpost*.h')]
assets=set()
for f in files:
 for p in re.findall(r'"(/Game/[^"]+)"',(g/f).read_text(encoding='utf-8-sig')):
  if p.split('/')[-1].startswith(('SK_','SM_','A_','AS_','SW_Site','SW_QRY','ATT_QRY')):assets.add(p.split('.')[0])
v=c/'ForestPathStudy/VillageRegion'
for sub in ['FishingCabin','Quarry/WorkersR2','LumberMill/Arch','Quarry/Arch']:
 for a in (v/sub).rglob('*.uasset'):
  if a.stem.startswith(('SM_FC_','SK_FC_Fisher','SM_QRY_MasonBench','SM_LM_SawbuckStation','SM_LM_ChoppingStump','SM_QRY_MiningRockSeam','A_WF2_Bench','SW_QRY_MasonTap','ATT_QRY_MasonTap')) and 'Skeleton' not in a.stem and 'Physics' not in a.stem:assets.add('/Game/'+a.relative_to(c).with_suffix('').as_posix())
horses='/Game/WorldGeneration/TemperateHills/VillageStable/Horses/'
for n in re.findall(r'TEXT\("((?:A_Jason|SK_Stable|A_Warhorse)[\w]+)"\)',(g/'WorldGeneration/FishingCabinView.cpp').read_text()):assets.add(horses+('Animations/' if n.startswith('A_War') else 'RiderTransferR18/' if n.startswith('A_') else '')+n)
assets={a for a in assets if not any(s in a for s in ['/Witch','/Wagon'])}
for snd in (v/'FishingCabin/Audio').glob('*.uasset'):assets.add('/Game/'+snd.relative_to(c).with_suffix('').as_posix())
for a in sorted(assets):
 if not (c/(a[6:]+'.uasset')).is_file():print('missing',a)
print(len(assets));(w/'paths.txt').write_text('\n'.join(sorted(assets)),encoding='utf8')
