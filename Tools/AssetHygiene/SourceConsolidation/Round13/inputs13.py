"""Per-project support archives. Includes newest approved outputs, original production recipes and the approved A list."""
from r13 import *
W=F/'Weapons'
ICON=UE/'ColdSteelData/AttachmentIcons20260913'
TRACKS=W/'M4FamilyReloadAndTossFix_20261229'
STUDY=ROOT/'Tools/DE50XViewStudy_R4_20261216'
WPN=ROOT/'Source/FPSGAME/Weapons'
def icon_jobs():
    records=load(folder('Icons')/'import_receipt.json')
    framed={row['key']:ROOT/row['source'] for row in load(D/'RemainingFramedIcons20260930/deploy_result.json')}
    lookup={sha(x):x for p in [D/'RuneSymbolIcons20261009/Masters',D/'HighlandRidgeIcon20261106'] for x in p.glob('*.png')}
    jobs={}
    for row in records:
        key=row['key'];png=ICON/(key+'.png');u=png.with_suffix('.uasset')
        require(Path(row['png']).resolve()==png and u.is_file() and row['saved'],key)
        h=sha(png);src=framed[key]
        if sha(src)!=h:src=lookup[h]
        require(sha(src)==h and plain(src),src)
        jobs[key]=dict(master=src.relative_to(D).as_posix(),png=h,package=sha(u))
    require(len(jobs)==130,'icon scope')
    return jobs
def deps(g):
    paths={}
    def add(root,item,code=False):
        for p in files(root/item):
            if '__pycache__' in p.parts or p.suffix=='.pyc':continue
            if code and p.suffix.lower() not in ('.py','.ps1','.md','.cpp','.h','.inl','.json','.txt','.csv'):continue
            name={D:'SourceAssets/',F:'External/',UE:'Content/',ROOT:'',REVIEW:'Scope/'}[root]+p.relative_to(root).as_posix()
            require(not p.is_relative_to(folder(g)),p)
            paths[name]=p
    for n in ('retirement-files.csv','retirement-priority.csv'):add(REVIEW,n)
    def src(*names):
        for n in names:add(D,n)
    def external(*names):
        for n in names:add(F,'Weapons/'+n)
    def weapon(*names):
        for n in names:add(UE,'Weapons/'+n)
    def tools(*names):
        for n in names:add(ROOT,'Tools/'+n,True)
    def code(*names):
        for n in names:add(ROOT,'Source/FPSGAME/'+n,True)
    if g=='LMG':
        external('LMG201_MW19_GMod_20261222','LMG201Upgrade_V3_20261221','LMG201Upgrade_20261221')
        src('LMG20120260927/Magazine24')
        weapon('LMG201_MW19_R5','LMG201/Magazine24','LMG201/Cover10','LMG201Upgrade_20261221')
        tools('LMG201_MW19_GMod_20261222','LMG201_MW19_Game_20261222')
        code('Weapons/LMG201MW19Assets.h','Weapons/LMG201Attachments.h')
        add(ROOT,'Docs/Weapons/pkm-201-arm-hinge-20260930.md')
    if g=='Icons':
        src('RuneSymbolIcons20261009','HighlandRidgeIcon20261106','RemainingFramedIcons20260930')
        tools('AssetPipeline/deploy_remaining_framed_icons_20260930.py','AssetPipeline/import_remaining_framed_icons_20260930.py')
        for key in icon_jobs():
            for ext in ('.uasset','.png'):add(UE,(ICON/(key+ext)).relative_to(UE))
    if g=='Hammer':
        src('SteelWarhammer20261014/QuickCombatLeftWristV7')
        weapon('SteelWarhammer20261014')
        code('Production/WarhammerQuickCombatMotion.h','Skills/WarhammerQuickCombat.cpp','Production/WarhammerQuickReferenceCamera.h')
        for v in load(folder(g)/'Backup/manifest.json')['files']:
            p=Path(v['original']).resolve(strict=True)
            require(sha(Path(v['backup']))==v['sha256'],p)
            if not p.is_relative_to(folder(g)):add(UE if p.is_relative_to(UE)else ROOT,p)
    if g=='Staff':
        external('ApprenticeStaff20261204','ApprenticeStaffHeadRedesign20261206','ApprenticeStaffFramedIcons20261205')
        tools('Weapons/ApprenticeStaffUpgrade20261204')
        weapon('ApprenticeStaff20260927')
    if g=='M4':
        external('M4FamilyReloadAndTossFix_20261229','M4A1_MW19_20261217')
        tools('Weapons/M4FamilyReloadAndTossFix_20261229','M4A1_MW19_Game_20261218','M4A1_MW19_GMod_20261217')
        weapon('M4A1_MW19_R8','M4HK416Replica/SK_M4_HK416_Skeleton.uasset')
        code('Weapons/M4A1MW19Assets.h')
    if g=='Eagle':
        external('DesertEagleRearOptic_20261230','DesertEagleFerro_20261227','DesertEagleSovereignPyre_20261227','DesertEagleGunsmith_20261227')
        weapon('DesertEagle');code('Weapons/DesertEagleAssets.h','Weapons/DesertEagleCamera.inl')
        for t in (ROOT/'Tools').iterdir():
            if t.is_dir()and t.name.startswith(('DE50X','IndexFit_20261217','DesertEagle')):tools(t.name)
        tools('Weapons/DesertEagleRearOptic_20261230','Weapons/DesertEagleSovereignPyre_20261227','Weapons/DesertEagleFerro_20261227')
    if g in CATS:
        root=base(g)
        add(root,idx(g))
        doc=load(idx(g))
        for rel,d in doc['sources'].items():
            if not (root/rel).is_relative_to(folder(g)) and (('External/'if root==F else 'SourceAssets/')+rel) not in paths:continue
            add(root,d['recipe'])
            rec=json.loads(zlib.decompress((root/d['recipe']).read_bytes()))
            for _,pic,_,_ in rec['images']:add(root,pic)
            for n in d['dependencies']:add(root,doc['shared'][n]['source'])
    for n in ('checkout.py','restore_collection.py','rebuild.py'):
        add(ROOT,HERE.parent/n)
    return paths
if __name__=='__main__':
    for g in sys.argv[2:]:
        try:
            fileset=deps(g);size=sum(p.stat().st_size for p in fileset.values())
            print(now(),g,len(fileset),size,flush=True)
            if sys.argv[1]=='backup':
                require(shutil.disk_usage(NAS.parent).free>size+2**30,'capacity')
                archive(g,'Inputs',fileset)
        except Exception as e:
            if sys.argv[1]=='backup':raise
            print(g,str(e)[:220],flush=True)
