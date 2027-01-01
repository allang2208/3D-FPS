from scope06 import *
import numpy as np
h=Q.parent/'Harvest/AR06'
data=read(h/'models.json')
for k,m in data.items():
 assert m['package_sha']==sha(C/(m['asset'][6:]+'.uasset'))
 assert m['sha']==sha(h/m['file'])
out={}
for i in range(3):
 for g in ('RL','BL','FL','angled','canted','vertical','tactical_vertical','prism'):
  f=(C/f'Weapons/TacticalDevices20260913/DirectFit20261219/M16A2/SM_M16_R3_{i}_{g}.uasset') if g!='angled' else C/f'Weapons/ResonanceGrip_20261220/Meshes/SM_HRX8M_M16_R3_{i}.uasset'
  out[f.as_posix()]=sha(f) if f.exists() else None
print('absent',[p for p,v in out.items() if not v])
def index(d,pattern):return {p.as_posix():sha(p) for p in d.rglob(pattern) if p.is_file()}
src={}
for n in ('M16AstralOrrery_20261215','M16DawnVerdict_20261214'):
 src[n]=[index(F/n/'Textures','*'),index(W/n/'Audio','*.wav'),index(W/n/'VFX','*'),index(F/n/'IconsRaw','*')]
 print(n,[len(x) for x in src[n]])
a,b=[np.fromfile(x/'lower.src','f',offset=4).reshape(-1,6) for x in [Q/'Fit3'/R.parent.name/'Game_R3/Source',R/'Source']]
sights=W/'LegendaryIronSightAudit_20261225'
prx=W/'PrismUniform_20261223/prism_uniform_20261223_receipt.json'
dump('layers06.json',dict(geometry=data,current_slots=out,astral_lower_delta_cm=np.abs(a-b).max(0).tolist(),source=src,irons=index(sights,'*M16*'),prx={str(prx):sha(prx)},icons=index(C/'UI','*M16*.uasset')))
