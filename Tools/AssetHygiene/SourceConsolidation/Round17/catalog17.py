"""Partition saved scenes by their manufacturing role. Do not infer obsolescence from a name."""
from switch17 import *
def roles(g):
    b=baseline(g);old=legacy(g);s={n:[] for n in b if n.endswith('.blend') and n not in old}
    def role(p,why):
        n=rel(p)
        if n in s and why not in s[n]:s[n].append(why)
    for p in donor_files():role(p,'AKM to A762 shared upstream')
    for key,p in primary(g).items():role(p,'editable/'+key)
    for r0 in (D,F):
        for i in (r0/LIB/'Editions').glob('*.json'):
            row=load(plan(g)/rel(i)if (plan(g)/rel(i)).exists()else i)
            for tag in ('primary','sources','held','companions','preserved'):
                for n in row.get(tag,{}):
                    if not isinstance(n,str):continue
                    if rel(r0/n) in old:raise ValueError((i,n))
                    role(r0/n,i.stem+'/'+tag)
    for p in HAND.glob('*.blend'):role(p,'V10 common master')
    if g=='AKM':
        role(POLISH/'AKM_ResonanceGrip_Polished_Editable.blend','shared reference grip, not HRX-8M')
        for n in s:
            p=actual(n)
            if p.is_relative_to(D/'AKMReplacement')or p.name=='SK_AKM_Viewmodel_Source.blend':role(p,'FPSGAMECharacterInitialization fallback')
            if p.is_relative_to(D/'AKMOpticSteel20260911'):role(p,'direct UE optic source and icon fallback')
            if p.is_relative_to(LIBRARY/'R1'):role(p,'MW19 performer and retarget authoring, current runtime uses separate channels')
            if p.name=='SourceInspect.blend':role(p,'Soviet and MW19 geometry input')
            if p.name=='AKM_ExtMag_Continuous_Editable.blend':role(p,'40-round magazine fit input')
            if p.is_relative_to(D/LIB/'Shared'):role(p,'common rig')
    if g=='A762':
        role(D/'ExtMagContinuity20260919/AKM_ExtMag_Continuous_Editable.blend','AKM 40-round input, segregated from A762 V2')
        for x in load(R11/'accessories.json').values():role(Path(x['source']),'EX-01 protected reference, not used by new mounts')
        for n in s:
            p=actual(n)
            if p.is_relative_to(D/LIB/'Shared'):role(p,'common rig')
            if p.is_relative_to(P/'A762TacticalSeat_20261219'):role(p,'contact and tactical mount template')
            if p.parent.name in ('A762GripClearance20261001','A762ReceiverGrip20261001'):role(p,'R08/R09 grip contact dependency')
            if p.parent.name in ('A762ExtendedMagazine20261001','A762DrumNeck20260925','A762DrumJoint20260926'):role(p,'feed neck and seating interface for accessory reference')
    unresolved=[n for n,v in s.items()if not v]
    print('scenes',len(s),'unresolved',len(unresolved),unresolved[:18])
    if 'record'in sys.argv:
        require(not unresolved,unresolved[:3])
        d=dict(scenes={n:dict(uses=v,sha=b[n]['sha256'])for n,v in s.items()},
               declarations={n:dict(sha=row['sha256'],purpose='shared pose reference for tactical and rear-grip patches')for n,row in b.items()if 'AnimBackup_PreGripFix' in n and n not in old},
               retired_scenes={n:h for n,h in old.items()if n.endswith('.blend')})
        dump(record(g)/('scene-uses.json'if g=='AKM'else 'scene-final.json'),d)
if __name__=='__main__':roles(sys.argv[1])
