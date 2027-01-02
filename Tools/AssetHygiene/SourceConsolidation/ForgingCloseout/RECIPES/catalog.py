"""Build an immutable candidate from current forging data. Never modify the source project."""
from pathlib import Path
import datetime,hashlib,json,os,re,shutil,sys,uuid
from collections import Counter
BASE=Path(__file__).resolve().parent
PROJECT=BASE.parents[4]
ROOT='/Game/Props/ForgeInteraction20260927/'
PROFILES={'sword':'SM_ForgeBlank','tang_dao':'BlankVariants20261015/SM_ForgeDaoBlank',
          'warhammer':'HammerRefine20261024/SM_ForgeHammerBlank','single_handed':'SingleHanded20261024/SM_ForgeSingleHandedBlank'}
TOOLS=['SM_ForgeHammer','SM_ForgeTongs','SM_ForgeRing','SM_ForgeSpark']
GUARD='HammerRefine20261024/SM_ForgeHammerGuide'
SCOPES={'single':('single_handed',),'hammer':('warhammer',),'variants':('tang_dao','warhammer'),
        'base':('sword',),'all':tuple(PROFILES)}
def need(x,msg):
    if not x:raise ValueError(str(msg))
def digest(data):return hashlib.sha256(data).hexdigest()
def sha(p):
    with p.open('rb')as f:return hashlib.sha256(f.read()).hexdigest()
def decode(data):
    def obj(pairs):
        d={}
        for k,v in pairs:
            need(k not in d,'Duplicate JSON field '+k);d[k]=v
        return d
    return json.loads(data.decode('utf-8-sig'),object_pairs_hook=obj)
def read(p):return decode(p.read_bytes())
def source_name(k):
    return {'sword':'ForgeInteraction20260927','tang_dao':'ForgeBlankVariants20261015/Export',
            'warhammer':'ForgeHammerRefine20261024/Export','single_handed':'ForgeAllMelee20261024/Export'}[k]
def inputs():
    paths=['Content/ColdSteelData/'+name+'.json' for name in ('items','crafting-recipes','forge-blanks','forging-recipes','forge-grip')]
    paths+=['SourceAssets/'+s for s in ('ForgeAllMelee20261024/single_handed_profile.json','ForgeHammerRefine20261024/profiles.json',
        'ForgeBlankVariants20261015/profiles.json','ForgeHammerRefine20261024/authored.json','ForgeAllMelee20261024/authored.json')]
    for k,name in PROFILES.items():
        paths.extend('SourceAssets/'+source_name(k)+'/'+Path(name).name+str(n)+'.fbx'for n in range(3))
    paths.extend('SourceAssets/ForgeInteraction20260927/'+s+'.fbx'for s in TOOLS)
    paths+=['SourceAssets/ForgeHammerRefine20261024/Export/SM_ForgeHammerGuide.fbx',
            'SourceAssets/ForgeInteraction20260927/ForgeHammerImpact.wav']
    return paths
def collect(source,mode='all'):
    need(mode in SCOPES,'Unknown forging branch')
    records={}
    def obtain(rel):
        need('..'not in Path(rel).parts and not Path(rel).is_absolute(),rel)
        data=(source/rel).read_bytes()
        records[rel]=digest(data)
        return data
    ui=lambda name:decode(obtain('Content/ColdSteelData/'+name+'.json'))
    art=lambda name:decode(obtain('SourceAssets/'+name+'.json'))
    products=ui('items')
    recipes=ui('forging-recipes')
    catalog=recipes['recipes']
    variants=ui('forge-blanks')['profiles']
    grip=ui('forge-grip')
    general=ui('crafting-recipes')['recipes']
    need(set(variants)==set(PROFILES),'unrecognized blank profile set')
    need(0<grip['contact_seconds']<grip['stroke_seconds'],'invalid strike timing')
    old=art('ForgeBlankVariants20261015/profiles')['profiles']
    hammer=art('ForgeHammerRefine20261024/profiles')['profiles']
    one=art('ForgeAllMelee20261024/single_handed_profile')
    need({'sword':old['sword'],'tang_dao':old['tang_dao'],'warhammer':hammer['warhammer'],'single_handed':one}==variants,
         'Authoring and runtime profiles differ. Reconcile the revision before staging.')
    sources={}
    def mesh(k,name):
        item='SourceAssets/'+source_name(k)+'/'+Path(name).name+'.fbx'
        payload=obtain(item)
        need(payload.startswith(b'Kaydara FBX Binary')and len(payload)>1024,item)
        sources[ROOT+name]=dict(path=item,profile=k,sha256=records[item])
    for k,title in PROFILES.items():
        profile=variants[k]
        need(len(profile['stages'])==3 and len(profile['points'])==8,k)
        for i,s in enumerate(profile['stages']):
            name=title+str(i)
            need(s['mesh']==ROOT+name and len(s['sections'])>=2,s['mesh'])
            mesh(k,name)
    for name in TOOLS:mesh('sword',name)
    mesh('warhammer',GUARD)
    for directory,profile in [('ForgeHammerRefine20261024','warhammer'),('ForgeAllMelee20261024','single_handed')]:
        artset=art(directory+'/authored')['assets']
        planned={k for k,row in sources.items() if row['profile']==profile}
        need(len(artset)==len(planned)and {r['mesh']for r in artset}==planned,'unexpected target set '+directory)
        for r in artset:
            need(Path(r['file']).name==Path(sources[r['mesh']]['path']).name,r['mesh'])
    sound='SourceAssets/ForgeInteraction20260927/ForgeHammerImpact.wav'
    wave=obtain(sound)
    need(wave[:4]==b'RIFF'and wave[8:12]==b'WAVE',sound)
    tiers=recipes['metals'];need(len(tiers)==len({x['item']for x in tiers})==5,'metal set')
    need(all(x['item']in products for x in tiers),'missing metal definitions')
    ids=set();outputs=set();cases=[]
    for r in catalog:
        rid=r['id'];out=r['output'];k=r.get('blank','sword')
        need(rid not in ids and out not in outputs and out in products and k in variants,rid)
        ids.add(rid);outputs.add(out)
        need(r['inputs'] and type(r['metal_count'])is int and 1<=r['metal_count']<=9999,rid)
        for materials in [r['inputs'],r.get('legacy_inputs',[])]:
            need(len({x['item']for x in materials})==len(materials)and all(x['item']in products and type(x['count'])is int and x['count']>0 for x in materials),rid)
        plans=[name for name,v in products.items()if v.get('craft_recipe')==rid]
        need(len(plans)==1 and products[plans[0]]['craft_output']==out,rid)
        need(r['mold'].startswith('Icons/')and obtain('Content/ColdSteelData/'+r['mold']).startswith(b'\x89PNG'),rid)
        if 'fixed_metal'in r or 'metal_step'in r:
            need(r['fixed_metal']in products and type(r['metal_step'])is int and r['metal_step']>0,rid)
            choices=[dict(item=r['fixed_metal'],count=r['metal_count']+n*r['metal_step'],damage_bonus=n/50)for n in range(6)]
        else:
            choices=[dict(v,count=r['metal_count'])for v in tiers]
        cases.append(dict(recipe=rid,output=out,name=products[out]['name'],design=plans[0],profile=k,points=variants[k]['points'],
                          mold=r['mold'],metalOptions=choices,currentInputs=r['inputs'],legacyRefundInputs=r.get('legacy_inputs',[])))
    other={r['output']['item']:r['id']for r in general if r.get('output',{}).get('item') in products}
    outside={key for key,row in products.items()if row.get('category')=='weapon_melee'}-outputs
    need(outside<=other.keys(),'melee definitions not covered: '+repr(outside-other.keys()))
    return dict(format=1,scope=mode,coverage=cases,existingOtherRoutes={k:other[k]for k in sorted(outside)},
                modelSources={k:v for k,v in sources.items()if v['profile']in SCOPES[mode]},audio=sound if mode in ('all','base')else None,
                digest=records,additions=[],liveWrites=False)
def check(source,mode):
    result=collect(source,mode)
    stamp=read(BASE/'approved.json')
    need(stamp['scope']=='FG-RECIPES-R01'and stamp['digests']==result['digest'],
         'Current inputs changed. Review against the live recipe catalog and issue a new input manifest before publication.')
    return result
def generate(source,mode,job):
    # Every dependency and plan is checked before allocating a new candidate.
    plan=check(source,mode)
    need(not job.exists()and job.resolve()==job,job)
    job.mkdir(parents=True)
    (job/'Files').mkdir()
    for rec in list(plan['modelSources'].values())+([{'path':plan['audio']}]if plan['audio']else []):
        rel=rec['path']
        target=job/'Files'/Path(rel).name
        with (source/rel).open('rb')as a,target.open('xb')as b:shutil.copyfileobj(a,b)
        need(sha(target)==plan['digest'][rel],rel)
    need(all(sha(source/p)==h for p,h in plan['digest'].items()),'concurrent input update')
    host=job/'Host'
    (host/'Content').mkdir(parents=True)
    descriptor=dict(FileVersion=3,EngineAssociation='5.8',
                    Plugins=[dict(Name=n,Enabled=True)for n in ('PythonScriptPlugin','EditorScriptingUtilities')])
    with (host/'ForgeCandidates.uproject').open('x',encoding='utf8')as f:json.dump(descriptor,f)
    # Readiness marker is created last. Never merge into Content or modify config.
    tmp=job/'plan.pending'
    with tmp.open('x',encoding='utf8')as f:json.dump(plan,f,ensure_ascii=False,indent=2)
    need(read(tmp)==plan,'candidate readback')
    tmp.rename(job/'ready.json')
    return plan
def main(mode='all'):
    job=PROJECT/'Work/ForgePrepared'/('Batch-'+uuid.uuid4().hex)
    report=generate(PROJECT,mode,job)
    print('Forge candidate only. No UE assets or game data changed.',len(report['modelSources']),job/'ready.json')
if __name__=='__main__':main()
