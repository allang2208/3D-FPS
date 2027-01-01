"""Read-only role/attachment census for the January pistol review, separate from R19 rebuilds."""
from pathlib import Path
import sys,json,re,hashlib,math
from collections import Counter,defaultdict
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'CloseoutBoard'))
from pistol_scope import ROOT,MASTER,DATA,GUNS,collect,check,SRC
from manage import extract,read,LIVE
OUT=ROOT/'Docs/Production/PistolChecks-20270101'
TEMP=ROOT/'Work/PistolChecks-20270101'
CONTENT=DATA.parent
def save(p,d):
    p.parent.mkdir(exist_ok=True,parents=True)
    p.write_text(json.dumps(d,ensure_ascii=False,indent=1),encoding='utf-8')
def load(p):return json.loads(p.read_bytes())
def walk(o):
    if isinstance(o,dict):
        for v in o.values():yield from walk(v)
    if isinstance(o,list):
        for v in o:yield from walk(v)
    if isinstance(o,str)and o.startswith('/Game/'):yield o.split('.')[0]
def filehash(p):
    with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def path(p):return CONTENT/(p.removeprefix('/Game/')+'.uasset')
def package(p):
    q=path(p)
    if not q.is_file():return {'error':'missing'}
    with q.open('rb') as f:
        h=f.read(4)
        if h!=b'\xc1\x83\x2a\x9e':return {'error':'package header'}
    return dict(sha=filehash(q),size=q.stat().st_size)
def survey():
    d=collect()
    tasks,pr,mo=extract(read(LIVE))
    for old,tab in [(d['pairs'],pr),(d['mods'],mo)]:
        check({r[0]:r for r in old}=={r[0]:r[:-2] for r in tab},'catalog or sheet change')
    ids=dict(zip((x[0]for x in d['hosts']),GUNS))
    manifest={g:load(MASTER/(m+'.json')) for g,m in ids.items()}
    data=load(DATA/'gunsmith.json')
    indexed={t['id']:t for t in data['weapons']}
    bystem=defaultdict(list)
    for f in (CONTENT/'Weapons').rglob('SM*.uasset'):
        bystem[f.stem.lower()].append('/Game/'+f.relative_to(CONTENT).with_suffix('').as_posix())
    save(TEMP/'stems.json',bystem)
    pkgs={};issues=[]; consumers=defaultdict(set);inputs=d['inputs']
    def require(p,id,expect=None):
        if not p.startswith('/Game/'):return
        p=p.split('.')[0]
        if p not in pkgs:pkgs[p]=package(p)
        consumers[p].add(id)
        if 'error'in pkgs[p]or expect and pkgs[p]['sha']!=expect:issues.append([id,p,pkgs[p].get('error','digest mismatch')])
    bodies={};animation={};wear={};dependencies=[]
    for id,m in manifest.items():
        r=m['release'];bodies[id]={};animation[id]={};wear[id]={}
        for k,v in r['rigs'].items():
            p=v['asset'];require(p,id,v['package_sha'])
            if v.get('skeleton'):
                require(v['skeleton'],id)
                bodies[id][p]={key:v[key]for key in ['skeleton','slots','bones']}
        for k,v in r['animations'].items():
            p=v['asset'];require(p,id,v['package_sha'])
            if v['skeleton']:require(v['skeleton'],id)
            body=r['rigs'].get(v['body'])
            if body and (body['skeleton']!=v['skeleton']or v['keys']<2 or v['duration']<=0):issues.append([id,p,'host, keys or duration'])
            animation[id][p]=dict(skeleton=v['skeleton'],host=body['asset']if body else None,duration=v['duration'],keys=v['keys'])
        for sex,table in r['shared'].items():
            for host,info in table.items():
                if host not in bodies[id]:continue
                for p in set(walk(info)):require(p,id+' '+sex)
                wear[id].setdefault(host,{})[sex]=dict(rig=info.get('rig'),base=info.get('base'),gloves=info.get('gloves'))
        for p,v in m['donor_tracks'].items():
            donor=manifest[v['owner']]['release']
            a=next(q for q in donor['animations'].values()if q['asset']==p)
            ok=v['source']==a['file'] and v['sha']==donor['sources'][a['file']] and v['skeleton']==a['skeleton']
            if not ok:issues.append([id,p,'donor link'])
            dependencies.append([id,v['owner'],p,v['source'],v['sha'],ok])
        for p in set(walk(r['bindings'])):require(p,id+' bindings')
    records={}
    catalog={}
    def read_data(stem):
        p=DATA/(stem+'.json')
        inputs[p.as_posix()]=filehash(p)
        return load(p)
    partners={'KUK':'kukri','AXE':'tactical-hatchet','DAG':'crystal-dagger','SHD':'shield','STF':'staff'}
    for host,name in partners.items():
        j=read_data(name+'-gunsmith')
        n='wooden-buckler' if name=='shield'else name
        mods=read_data(n+'-modules')if host!='STF'else None
        for col in j['columns']:
            slot=col['key']
            entries=list(col.get('options',[]))
            if 'options_library'in col:
                lib=read_data(Path(col['options_library']).stem)
                if 'options_column'in col:lib=next(x for x in lib['columns']if x['key']==col['options_column'])
                entries+=lib['options']
            for x in entries:
                k=x['id']
                if k=='false' or k in col.get('excluded_options',[]):continue
                cid=host+'/'+slot+'/'+k
                holder=mods['slots'].get(slot,{}).get(k) if mods else x
                check(holder is not None,cid)
                if host=='SHD':check('ue_wooden_buckler'in x.get('weapons',[]),cid)
                assets=sorted(set(walk(holder)))
                if not assets and not holder.get('hidden'):issues.append([cid,'','no module binding'])
                for p in assets:require(p,cid)
                records[cid]=dict(source=name,option=x,installation=holder,resources=assets,interface=mods['interface']if mods else 'staff')
    for host,m in manifest.items():
        w=indexed[m['records']['gun']]
        for slot in w['allowed']:
            surface=w.get('pistol_grip_surface',{})
            vals=w['options'].get(slot,[])
            if slot=='reargrip'and surface:vals=data['pistol_grip_surface_options']+surface.get('exclusive_options',[])
            for x in vals+data['common_options'].get(slot,[]):
                k=x['id']
                if k=='false':continue
                cid=host+'/'+slot+'/'+k
                info=dict(source=w['id'],option=x,resources=sorted(set(walk(x))),family=ids[host])
                if slot=='reargrip'and surface:
                    binding=surface.get('variants',{}).get(k,{'mesh':surface['mesh'],'material':'/Game/Weapons/PistolGripSurface20260927/Materials/M_'+k})
                    info.update(installation=binding,bone=surface['bone'])
                    info['resources']+=list(walk(binding))
                if slot=='body':
                    tag={'m1911_split_bolt':'SplitBolt','m1911_deadeye_bounty':'DeadeyeBounty','pit_viper_venom_bite':'VB05','pit_viper_vector_calibration':'DEB01','g18_pulse18':'Pulse18','de50_ferro_mkiv':'Ferro','de50_sovereign_pyre':'SovereignPyre'}[k]
                    info['resources']=sorted({p for p in bodies[host]if tag in p.split('/')[-1]}|set(info['resources']))
                for p in info['resources']:require(p,cid)
                catalog[cid]=info
    check(set(records)|set(catalog)=={t[0]for t in d['mods']if not t[0].endswith('/BASE')},'catalog coverage')
    save(TEMP/'index.json',dict(tasks=[t for t in tasks if t[0].startswith('PI-')],pairs=d['pairs'],mods=d['mods'],hosts=d['hosts'],bodies=bodies,animations=animation,wear=wear,donors=dependencies,inputs=inputs,issues=issues,pkgs=pkgs,consumers={k:sorted(v)for k,v in consumers.items()},options={**catalog,**records}))
    print(len(pkgs),len(records),len(catalog),len(dependencies),Counter(x[2]for x in issues),issues[:3])
if __name__=='__main__':survey()
