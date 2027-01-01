"""Identify current releases by the authoritative records, not by source basename."""
from inputs12 import *
def current(g):
    result={'group':g,'branches':{},'links':links(g)}
    def note(role,paths):
        group={}
        for p in paths:
            require(plain(p) and p.is_file() and p.stat().st_size>0,p)
            if p.is_relative_to(UE):key='Content/'+p.relative_to(UE).as_posix()
            elif p.is_relative_to(F):key='External/'+p.relative_to(F).as_posix()
            elif p.is_relative_to(D):key='SourceAssets/'+p.relative_to(D).as_posix()
            else:raise RuntimeError(str(p))
            require(key not in group and p not in {base(g)/n for n in TARGETS[g]},key)
            group[key]=sha(p)
        require(group,role)
        result['branches'][role]=group
    def pack(path):return UE/(path[6:].split('.')[0]+'.uasset')
    if g=='Viper':
        fixes=load(W/'PitViperZFightFix_20261227/ue5_import_receipt.json')
        require(fixes['PASS'] and len(fixes['skeletal'])==7 and all(a['PASS'] for a in fixes['skeletal'].values()),g)
        note('grip_zfight_7',[pack(row['ue_path']) for row in fixes['skeletal'].values()])
        master=W/'PitViperV2_20261218/Body.blend'
        note('retained_precise_body',[master])
        inspect=load(W/'ViperInspectRound_20261229/published.json')['saved']
        require(len(inspect)==2 and all(sha(pack(row['package']))==row['sha256'] for row in inspect),'changed inspection round')
        note('inspection',[pack(row['package']) for row in inspect])
        for title in ('VenomBite_R5','VectorCalibration_R4'):
            note(title,files(UE/'Weapons/PitViper2011'/title))
        for title in ('PitViperVenomBite_20261228','PitViperPenumbra_20261229','ViperInspectRound_20261229'):
            note(title,files(W/title))
    elif g=='Eclipse':
        note('EclipseX_R3',files(UE/'Weapons/ASH12/EclipseX_R3'))
        note('Oden_EX',files(UE/'Weapons/ASH12/Oden_R1/EX'))
        require(len(result['branches']['Oden_EX'])==56 and all('A_ASH12_EX_' in n for n in result['branches']['Oden_EX']),g)
        note('signature_parts',files(UE/'Weapons/ASH12/Signature_20261217'))
        note('retained_R3',[W/'ASH12EclipseX_20261215/R3'/n for n in ['ASH12_EclipseX.blend','ASH12_EclipseX_Studio.blend']])
    elif g=='HK416':
        fixed=load(W/'HK416MagTopSealFix_20261230/ue5_import_receipt.json')
        parts=[e for kind in ('static','skeletal') for e in fixed[kind].values()]
        require(fixed['PASS'] and len(parts)==6 and all(row['PASS']for row in parts),g)
        note('mag_top_seal',[pack(e['ue_path'])for e in parts])
        note('seal_master',[W/'HK416MagTopSealFix_20261230/HK416_MagTopSeal_Master.blend'])
        approved=load(W/'M4FamilyReloadAndTossFix_20261229/Accepted_Final/accepted_manifest.json')
        clips={k:v for k,v in approved['files'].items() if '/HK416/' in k}
        require(approved['status']=='USER_APPROVED_FORMAL_VERSION' and len(clips)==6,g)
        require(all(sha(UE/k)==v['sha256'] for k,v in clips.items()),'HK416 reload differs from accepted version')
        note('accepted_reloads',[UE/k for k in clips])
        for name in ('SilentHunter_20261214','HeavyHydraulic_20261214'):note(name,files(UE/'Weapons/HK416'/name))
    elif g=='Spellbook':
        note('import_and_license',[D/'SpellbookEvildeer20261009'/n for n in ('source-import.blend','ATTRIBUTION.md')])
        note('binding_source',files(F/'Items/SpellbookEvildeer/20261212-Binding'))
        note('binding_live',files(UE/'Weapons/SpellbookEvildeer20261009/Binding20261212'))
        for part in ('MixedPistol_20261218','MixedSprintFlow_20261218'):note(part,files(W/part))
    else:raise RuntimeError(g)
    src=load(REC/g/'manifest.json');main=load(REC/g/'inputs-manifest.json')
    names={('External/' if base(g)==F else 'SourceAssets/')+k:v['sha256'] for k,v in src.items() if not v['stream']}
    names.update({k:v['sha256'] for k,v in main.items() if not v['stream']})
    for branch in result['branches'].values():
        for name,h in branch.items():require(names.get(name)==h,name)
    return result
def same_version(g):
    require(current(g)==load(REC/g/'version-before.json'),g+' release changed')
if __name__=='__main__':
    for g in sys.argv[2:]:
        version=current(g)
        print(g,[(k,len(x))for k,x in version['branches'].items()])
        if sys.argv[1]=='before':dump(REC/g/'version-before.json',version)
        if sys.argv[1]=='after':
            require(version==load(REC/g/'version-before.json'),g)
            dump(REC/g/'version-after.json',version)
