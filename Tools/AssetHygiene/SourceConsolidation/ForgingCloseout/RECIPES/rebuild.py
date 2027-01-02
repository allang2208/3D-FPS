"""Regenerate the forging application table using only staged production inputs."""
from pathlib import Path
import ast,datetime,subprocess,sys,shutil,json,hashlib,os,re
sys.path.insert(0,str(Path(__file__).resolve().parent))
import catalog
from catalog import PROJECT,BASE,need,sha,read

SCRIPTS={'prepare_all_melee':'all','import_all_melee':'single','import_hammer_refinement':'hammer',
         'import_blank_variants':'variants','import_forge':'base'}
def rel(p):return p.relative_to(PROJECT).as_posix()
def invoke(script,root):
    env={**os.environ,'PYTHONDONTWRITEBYTECODE':'1'}
    subprocess.run([sys.executable,'-I','-B','-X','utf8',str(script)],cwd=root,env=env,check=True)
def main(stage,label):
    need(stage in ('trial','official')and re.fullmatch('[a-zA-Z0-9_-]{1,44}',label),'stage,batch')
    run=PROJECT/'Work/ForgeRecipes-01a2cd38'/label
    need(not run.exists()and run.resolve()==run,run)
    folder=run/'isolated'
    program=[BASE/q for q in ['rebuild.py','approved.json','stage_host.py','catalog.py']]+[PROJECT/'Tools/Forging'/(s+'.py')for s in SCRIPTS]
    pinned=read(BASE/'approved.json')['digests']
    tools={rel(p):sha(p)for p in program}
    inputs={}
    for name,h in {**tools,**pinned}.items():
        source=PROJECT/name
        need(sha(source)==h,name)
        dst=folder/name
        dst.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(source,dst)
        need(sha(dst)==h,name)
        if name in pinned:inputs[source.resolve().as_posix()]=h
    # No Content packages, old archive, stale recipe plan or Unreal modules are staged.
    out=folder/'Work/ForgePrepared'
    builds={}
    for name,scope in SCRIPTS.items():
        before=set(out.glob('*'))
        invoke(folder/'Tools/Forging'/(name+'.py'),folder)
        produced,=set(out.glob('*'))-before
        plan=read(produced/'ready.json')
        need(not plan['additions']and not plan['liveWrites']and plan==catalog.check(PROJECT,scope),name)
        need(not list((produced/'Host/Content').iterdir()),name)
        need(all(sha(produced/'Files'/Path(v['path']).name)==v['sha256']for v in plan['modelSources'].values()),name)
        builds[name]=dict(sha256=sha(produced/'ready.json'),models=len(plan['modelSources']),scope=plan['scope'])
    need(all(sha(folder/n)==h==sha(PROJECT/n)for n,h in pinned.items()),'source changed')
    aggregate=catalog.check(PROJECT,'all')
    need(len(aggregate['coverage'])==13 and len(aggregate['modelSources'])==17,'coverage')
    # A stale plan may be observed for diagnosis only, never merged.
    prior=PROJECT/'SourceAssets/ForgeAllMelee20261024/recipe_plan.json'
    old=read(prior);inputs[prior.as_posix()]=sha(prior)
    recipes={x['id']:x for x in read(folder/'Content/ColdSteelData/forging-recipes.json')['recipes']}
    conflict=[x['id']for x in old['additions']if x['id']in recipes and x!=recipes[x['id']]]
    # Feed an invalid last recipe to a separate scratch copy. A rejected run
    # must create neither a new candidate nor a modified input.
    reject=run/'rejected'
    stock=folder/'Content/ColdSteelData/forging-recipes.json'
    for n in pinned:
        q=reject/n;q.parent.mkdir(exist_ok=True,parents=True);shutil.copyfile(folder/n,q)
    candidate=reject/'Content/ColdSteelData/forging-recipes.json'
    wrong=read(stock);wrong['recipes'][-1]['metal_count']=0
    candidate.write_text(json.dumps(wrong),encoding='utf8')
    def expect_rejection(reason):
        hashes={n:sha(reject/n)for n in pinned}
        try:catalog.generate(reject,'single',reject/'Work/Rejected')
        except ValueError as exc:observed=str(exc)
        else:raise ValueError('accepted bad catalog')
        need(not (reject/'Work').exists()and hashes=={n:sha(reject/n)for n in pinned},reason)
        return dict(reason=reason,diagnostic=observed,sourceUnchanged=True,candidateCreated=False)
    stops=[expect_rejection('invalid final metal count')]
    bad=read(stock);bad['recipes'][-1]['metal_count']+=1
    candidate.write_text(json.dumps(bad),encoding='utf8')
    stops.append(expect_rejection('well-formed but unapproved revision'))
    current=PROJECT/'Source/FPSGAME/Building/ForgingSystem.cpp'
    code=current.read_text(encoding='utf-8-sig')
    need('FixedQuantityBonuses[]={0.0,0.02,0.04,0.06,0.08,0.10}'in code and 'LegacyInputs' in code,current)
    inputs[current.as_posix()]=sha(current)
    packages={}
    for name,v in aggregate['modelSources'].items():
        p=PROJECT/'Content'/(name[6:]+'.uasset')
        need(p.is_file(),p)
        inputs[p.resolve().as_posix()]=sha(p);packages[name]=sha(p)
    for p in (BASE/'stage_host.py',BASE/'catalog.py'):
        ast.parse(p.read_bytes())
    result=dict(id='FG-RECIPES-R01',stage=stage,at=datetime.datetime.now().astimezone().isoformat(),passed=True,
         tools=tools,inputs=dict(files=inputs),batches=builds,catalog=aggregate,packages=packages,
         oldRecipeConflicts=conflict,stops=stops,assetImportRun=False,runtimeTested=False)
    with (run/'evidence.json').open('x',encoding='utf8')as f:json.dump(result,f,ensure_ascii=False,indent=2)
    print('PASS',stage,builds,conflict)
if __name__=='__main__':main(*sys.argv[1:])
