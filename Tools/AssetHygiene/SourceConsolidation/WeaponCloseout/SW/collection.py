"""Derive a scoped successor to the legacy collection in Work; no in-place write."""
import sys,copy
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from inspect_chain import *
def candidate(index):
    plan=copy.deepcopy(index)
    obsolete=[];recipes=[]
    for n,s in index['sources'].items():
        if Path(n).parts[1]not in ('InspectDownstrokeV81','InspectRhythmContactV80'):continue
        require=lambda a,b:need(a,b)
        require(sha(ROOT/'SourceAssets'/n)==s['sha256'],n)
        require(sha(ROOT/'SourceAssets'/s['recipe'])==s['recipe_sha256'],n)
        obsolete.append('SourceAssets/'+n)
        recipes.append('SourceAssets/'+s['recipe'])
        del plan['sources'][n]
    need(len(obsolete)==4 and len(plan['sources'])==43,obsolete)
    plan['groups']={k:[n for n in v if n in plan['sources']]for k,v in index['groups'].items()}
    other=set()
    for n,s in plan['sources'].items():
        recipe=ROOT/'SourceAssets'/s['recipe']
        need(sha(recipe)==s['recipe_sha256'],recipe)
        for _,path,*_ in json.loads(zlib.decompress(recipe.read_bytes()))['images']:other.add(path)
    need(other==set(plan['images']),'Shared image pool changed')
    plan['revision']='WeaponCloseout-20270101-0252/B04'
    plan['retired_b04']=dict(removed=4,previous=index['revision'],source='Tools/AssetHygiene/SourceConsolidation/WeaponCloseout/SW/B04.json')
    return plan,obsolete,recipes
def prepare():
    baseline=read(WORK/'Approved/controls.json')
    ctrl=read(WORK/'Inspect01/inputs.json')
    compare={n:read(WORK/'Inspect01'/(n+'.compare.json'))for n in baseline['branches']}
    for tag,t in compare.items():
        need(t['same_fbx'] and t['new']==baseline['branches'][tag]['fbx'] and t['report']==baseline['branches'][tag]['report'],tag)
    plan,ret,rec=candidate(read(ROOT/INDEX))
    temp=WORK/'NextCollection';temp.mkdir()
    dst=temp/INDEX.name
    dump(dst,plan)
    source=set(ctrl)|set(baseline['inputs'])
    source.update(pct(p) for p in (HERE/'collection.py',HERE/'inspect_chain.py',HERE/'inspect_baseline.py',ROOT/'Source/FPSGAME/Weapons/RuneSwordInspectFeel.h',ROOT/'SourceAssets/SwordIdleClose20260926/author_idle_close.py'))
    for p in (V82,V85):
        source.update(pct(q)for q in (ROOT/p).rglob('*') if q.is_file() and q.suffix in ('.md','.json','.fbx','.py') and not set(q.parts).intersection(('Work','BeforeV82','BeforeV85','__pycache__')))
    source.update(pct(q)for q in (ROOT/SRC/'BackDrawEquipV23').glob('*') if q.is_file() and q.suffix in ('.md','.py','.json','.blend'))
    m=dict(id='B04',inputs=sorted(source),controls=ctrl,baseline=baseline['branches'],reconstructed=compare,
        retire=ret,retire_recipes=rec,collection=INDEX.as_posix(),prior_sha256=sha(ROOT/INDEX),successor_sha256=sha(dst),
        companion_archives=[pct(q)for folder in ('InspectDownstrokeV81','InspectRhythmContactV80')for q in (ROOT/SRC/folder).rglob('*') if q.is_file()and '__pycache__'not in q.parts],
        command='python -I -B -X utf8 '+pct(HERE/'inspect_chain.py')+' NEW_LABEL',notes='B04 scope only. Keep V23 Equip, current V82/V85 templates, production V5 handoff, other 43 scenes and all shared images.')
    dump(HERE/'B04.json',m)
    print('New collection candidate',len(plan['sources']),len(plan['images']),sha(dst),flush=True)
if __name__=='__main__':
    if len(sys.argv)==1:prepare()
    else:
        need(re.fullmatch('[a-zA-Z0-9_-]{1,45}',sys.argv[1]),sys.argv[1])
        d=WORK/sys.argv[1];d.mkdir(parents=True)
        plan,ret,rec=candidate(read(ROOT/INDEX));dump(d/INDEX.name,plan)
        need(sha(d/INDEX.name)==read(HERE/'B04.json')['successor_sha256'],'unrecognized collection change')
