from pathlib import Path
import json
root=Path(__file__).resolve().parents[3]
w=root/'Work/ResonancePose_20261220'
data=root/'Content/ColdSteelData'
def cfg(k):return json.loads((data/(k+'.json')).read_text('utf-8-sig'))
p=cfg('modular_outfits')['profiles']
(w/'hands.txt').write_text(''.join(f"{k}|{v.get('native_bare_skin') or '-'}|{v.get('gloves') or '-'}\n" for k,v in p.items()),encoding='utf8')
sets={
'svd':'SVDDragunov20260922/GripProfiles20261001/DA_SVD_Grip_angled',
'svch':'SVCH/Replacement20261018/ForegripFit20261019/DA_SVCH_Grip_angled',
'm249':'M249/CommonParts20261108/Profiles/DA_M249_angled',
'm870':'M870/CommonFurniture20261016/Profiles/DA_M870_angled',
'super90':'Super90/Foregrips20261007/Profiles/DA_Super90_angled',
'rsh12':'RSH12/Foregrips20261004/Profiles/DA_RSH12_angled',
'saiga12k':'Saiga12K/InspectClearance20261018/Profiles/DA_angled'}
orig={
'm4a1':'M4ForegripWristNatural/A_M4_Foregrip_idle',
'qbz191':'QBZ191/Refined20260913/Animations/angled/A_QBZ191_angled_idle',
'hk416':'HK416/Reworked20260930/Animations/angled/A_HK416_angled_idle',
'akm':'AKMIntegration/SovietFab/GripErgonomic/angled/A_AKM_angled_idle',
'a762':'A762/Accessories05/Animations/angled/A_A762_angled_idle',
'ash12':'ASH12/UniversalAttachments20260919/Animations/angled/A_ASH12_angled_idle',
'm16a2':'M16A2/UniversalAttachments20260920/Animations/angled/A_M16_angled_idle',
'lmg201':'LMG201/Accessories22/Animations/angled/A_LMG201_angled_idle',
'pkm_lowpoly':'PKMLowpoly20260922/Accessories14/Animations/angled/A_PKM_angled_idle',
'svd':'SVDDragunov20260922/Accessories20260923/Animations/A_SVD_angled_idle'}
rows=[];mapping={}
for gun in cfg('gunsmith')['weapons']:
    d=gun['id'];k=d[3:]
    if not any(o['id']=='angled_foregrip' for o in gun['options'].get('underbarrel',[])):continue
    for n,b in enumerate(gun['options'].get('body',[]) or [dict(id='false',name=k)]):
        j=k+'_'+str(n)
        def pkg(s):
            if not s:return '-'
            if not (root/'Content/Weapons'/(s+'.uasset')).exists():print('Missing',s);return '-'
            return '/Game/Weapons/'+s
        rows.append('|'.join([d,b['id'],j,pkg(sets.get(k,'AnimationProfiles20261001/'+d+'/DA_angled')),pkg(orig.get(k))]))
        mapping[j]=[d,b['id'],b['name']]
(w/'cases.txt').write_text('\n'.join(rows)+'\n',encoding='utf8')
(w/'cases.json').write_text(json.dumps(mapping,ensure_ascii=False,indent=2),encoding='utf8')
print(len(rows))
