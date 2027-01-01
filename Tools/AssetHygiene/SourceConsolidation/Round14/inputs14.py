"""Current upstream, protected branches and downstream consumers. Never follow a content junction."""
from r14 import *
HISTORY=REC.parent/'Consolidation-20261231-1538/A762'
NINE=REC.parent/'Consolidation-20261231-1316'
TWIST=D/'AKMA762GripTwist20260925'
SUPPORT=D/'A762EmptySupport20260922'
CHARGE=D/'A762RightCharge20260922'
POTION=D/'PotionUse20260926'
SVD=D/'SVDMagazineFit20260923'
REPAIR=D/'SVDReloadHandRepair20260923'
contact=ROOT/'Tools/Weapons/ReloadStages20260922'
def extras():
    prior=load(HISTORY/'inputs-manifest.json')
    out={}
    def take(p):
        if p.is_relative_to(SRC) or '__pycache__' in p.parts or p.suffix=='.pyc':return
        require(plain(p),p)
        for root,prefix in ((D,'SourceAssets/'),(F,'External/'),(UE,'Content/'),(ROOT,''),(REC.parent,'Related/')):
            if p.is_relative_to(root):
                out[prefix+p.relative_to(root).as_posix()]=p;return
        raise ValueError(p)
    for row in prior.values():
        if not row['stream']:take(Path(row['path']))
    for folder in (SVD,REPAIR,POTION,TWIST,SUPPORT,CHARGE):
        for p in files(folder):take(p)
    for rel in ('SVDNaturalGrasp20260923/inputs.json','SVDContactWrap20260923/grasp_fit.json',
            'MannyGraspDonor20260912/Opening/0.8/aligned_fit.json','ModularOutfit20260925/BarePalmV7/Editable/AKM_BareArmsV7.blend',
            'A762Meshy20260920/Integration/authoring.json','A762Meshy20260920/Accessories05/animations.json',
            'A762Meshy20260920/Accessories05/A762_AccessoryReady_Editable.blend'):
        take(D/rel)
    for p in files(UE/'Weapons/AKMIntegration'):take(p)
    for p in (UE/'ColdSteelData/potion_use_motion.json',HISTORY/'routes-after.json',HISTORY/'preserved.json',
              REVIEW/'retirement-files.csv',REVIEW/'retirement-priority.csv'):take(p)
    for p in (D/LIB/'Editions').glob('*.json'):
        if p==INDEX:continue
        doc=load(p)
        for n,r in doc.get('sources',{}).items():
            if 'SourceAssets/'+n not in out or not r.get('recipe'):continue
            take(p);take(D/r['recipe'])
            meta=json.loads(zlib.decompress((D/r['recipe']).read_bytes()))
            for _,im,_,_ in meta['images']:take(D/im)
            for dep in r['dependencies']:take(D/doc['shared'][dep]['source'])
    for name in ('checkout.py','restore_collection.py','rebuild.py'):take(HERE.parent/name)
    return out
if __name__=='__main__':
    sources=extras()
    size=sum(p.stat().st_size for p in sources.values())
    print(now(),len(sources),size,flush=True)
    if sys.argv[1]=='backup':
        require(shutil.disk_usage(NAS.parent).free>size+6*2**30,'Y capacity')
        archive(GROUP,'Inputs',sources)
