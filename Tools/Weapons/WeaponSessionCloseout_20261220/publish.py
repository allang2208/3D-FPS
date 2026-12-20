"""Install only cold-read assets that retain the original geometry and materials."""
from seed import *
import uuid,sys,datetime
live=P/'Content'
if live.resolve()!=Path('F:/FPSGAMEData/Content'):raise RuntimeError('Changed game root')
def when():return datetime.datetime.now().astimezone().isoformat()
def write(p,r):
    tmp=p.with_suffix('.'+uuid.uuid4().hex+'.tmp')
    tmp.write_text(json.dumps(r,indent=1,ensure_ascii=False),'utf8')
    os.replace(tmp,p)
def valid(test,key):
    if not test:raise RuntimeError(str(key))
def path(key):
    valid(key.startswith('/Game/Weapons/') and '..' not in key,key)
    return Path(key[6:]+'.uasset')
def detail(key,row,host,tris,screens):
    rel=path(key)
    valid(len(tris)==len(screens) and len(tris)>=3 and all(a>b>0 for a,b in zip(screens,screens[1:])) and all(a>b>0 for a,b in zip(tris,tris[1:])),key)
    valid(row['before']==digest(Z/'Before/Content'/rel),key)
    return dict(before=row['before'],after=digest(Z/host/'Content'/rel),host=host,tris=tris,screens=screens)
def collect():
    cfg='/Game/Weapons/RSH12/Native71520261003/DA_RSH12_WeaponLOD3'
    bank={cfg:dict(before=None,after=digest(Z/'RigStage/Content'/path(cfg)),host='RigStage')}
    initial=read(Y/'initial.json')['meshes']
    pre=read(Y/'lod_build.json');post=read(Y/'lod_cold.json')
    jobs=read(Y/'lod_jobs.json')
    valid(len(jobs)==33 and set(jobs)==set(post)==set(pre),'static input scope')
    for k,r in jobs.items():
        x,y=pre[k],post[k]
        valid(all(y[f]==x[f] for f in ('exit','slots','collision','nanite')) and not y['nanite'] and y['tris'][0]==x['tris'][0]==initial[k]['tri'][0],k)
        bank[k]=detail(k,r,'Stage',y['tris'],y['screen'])
    before=read(Y/'rig_build.json')['results']
    after=read(Y/'rig_cold.json')['results']
    after.update(read(Y/'three_cold.json')['results'])
    jobs=read(Y/'rig_jobs.json')
    valid(len(jobs)==7 and set(jobs)==set(after)==set(before),'skeletal scope')
    for k,r in jobs.items():
        a=before[k]['before'];b=after[k]
        valid(a['meta']==b['meta'] and not b['meta']['nanite'] and b['levels'][0]==a['levels'][0] and all(q['slots']==a['levels'][0]['slots'] for q in b['levels']),k)
        valid(b['levels'][0]['tri']==initial[k]['tri'][0],k)
        bank[k]=detail(k,r,'RigStage',[q['tri'] for q in b['levels']],b['screen'])
    return bank
def transfer(restore):
    files=read(Z/'published.json')['packages'] if restore else collect()
    todo=[];held=[]
    for key,x in files.items():
        rel=path(key);dst=live/rel
        if restore and not x['before']:continue
        raw=Z/('Before' if restore else x['host'])/'Content'/rel
        start,end=(x['after'],x['before']) if restore else (x['before'],x['after'])
        valid(raw.resolve().is_relative_to(Z.resolve()) and dst.resolve().is_relative_to(live.resolve()) and digest(raw)==end,key)
        active=digest(dst)if dst.is_file()else None
        if active==end:continue
        if active!=start:held.append(key);continue
        todo.append((key,dst,raw,start,end))
    if held:raise RuntimeError('Concurrent changes: '+str(held))
    plan=dict(project=str(P),ready=when(),packages=files,restore=restore)
    write(Z/'transfer-plan.json',plan)
    seq=[];done=[]
    try:
        for key,dst,raw,start,end in todo:
            tmp=dst.with_suffix('.'+uuid.uuid4().hex+'.staging')
            shutil.copy2(raw,tmp);valid(digest(tmp)==end,key)
            seq.append((key,dst,tmp,start,end))
        for key,dst,tmp,start,end in seq:
            valid((digest(dst)if dst.is_file()else None)==start,key)
            if start is None:tmp.rename(dst)
            else:os.replace(tmp,dst)
            done.append((key,dst,start,end))
            valid(digest(dst)==end,key)
    except Exception:
        for key,dst,start,end in reversed(done):
            if start is None or digest(dst)!=end:continue
            src=Z/(files[key]['host'] if restore else 'Before')/'Content'/path(key)
            tmp=dst.with_suffix('.rollback-'+uuid.uuid4().hex+'.tmp')
            shutil.copy2(src,tmp)
            if digest(tmp)==start and digest(dst)==end:os.replace(tmp,dst)
        raise
    plan['done']=when();plan['changed']=len(done)
    write(Z/('restored.json'if restore else'published.json'),plan)
    print('Weapon LOD assets',len(files),'transferred',len(done))
if __name__=='__main__':transfer('--restore' in sys.argv)
