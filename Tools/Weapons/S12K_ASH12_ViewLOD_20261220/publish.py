"""Publish only EOTH and the two independent ASH-12 R3 mesh / policy pairs."""
from source import *
import sys,uuid
content=P/'Content'
if content.resolve()!=Path('F:/FPSGAMEData/Content'):raise ValueError('Unexpected target mount')
if sys.argv[1:] not in ([],['--restore']):raise ValueError('Unsupported mode')
restore=bool(sys.argv[1:])
def approved():
    seed=read(B/'seed.json')
    if paths!=seed['jobs']:raise ValueError('Batch scope changed')
    levels={}; hosts={}
    # The first batch can have completed EX before declining a later revision of RL.
    # Only pair a receipt with the specific stage that saved that mesh.
    for name in ('rigs','optic','rose'):
        log=W/(name+'.log')
        if log.exists():shutil.copy2(log,B/'Release'/log.name)
    for k in ('EOTH','EX','RL'):
        saved=read(B/'Release'/(k+'.json'))
        task=saved.get('task','optic' if k=='EOTH' else 'rigs')
        host=saved.get('stage','OpticStage' if k=='EOTH' else 'Stage')
        if host not in ['Stage','OpticStage','RoseStage'] or task not in ['optic','rigs','rose']:raise ValueError('Unexpected authoring host')
        log=(W/(task+'.log')).read_text('utf8',errors='replace')
        marker="('SAVED', '"+k+"'," if k!='EOTH' else "('SAVED EOTH',"
        if 'VIEW_LOD '+marker not in log:raise RuntimeError('No save receipt '+k)
        if k!='EX' and 'LogInit: Display: Success - 0 error(s)' not in log:raise RuntimeError('Incomplete authoring '+k)
        hosts[k]=host
        prev=saved['before'];cur=saved['after']
        if saved['mesh']!=paths[k] or prev['meta']!=cur['meta'] or prev['levels'][0]!=cur['levels'][0]:raise ValueError('Near view '+k)
        sizes=cur['screens']
        counts=[q['tris'] for q in cur['levels']]
        if len(counts)!=4 or len(sizes)!=4 or not all(x>y>0 and a>b>0 for x,y,a,b in zip(counts,counts[1:],sizes,sizes[1:])):raise ValueError('LOD settings '+k)
        if k!='EOTH' and (sizes!=prev['screens'] or cur['policy'].split('.')[0]!=paths[k+'_LOD']):raise RuntimeError('Boundaries '+k)
        levels[k]=dict(original=[q['tris'] for q in prev['levels']],now=counts,screen=sizes)
    files={}
    for k,pkg in paths.items():
        host=hosts[k.split('_')[0]]
        asset=B/host/'Content'/rel(pkg)
        old=seed['source'][pkg]
        if not asset.is_file() or asset.resolve()!=asset:raise RuntimeError('Staged mesh missing '+k)
        h=digest(asset)
        if old['before']==h:raise RuntimeError('Unmodified build '+k)
        files[pkg]=dict(key=k,before=old['before'],bytes_before=old['bytes'],after=h,bytes=asset.stat().st_size,host=host)
    return dict(version=T.name,packages=files,levels=levels,close_range_unchanged=True,gameplay_tested=False,source=str(B),project=str(P))
receipt=B/'published.json'
meta=read(receipt) if receipt.exists() else approved()
if set(meta['packages'])!=set(paths.values()):raise RuntimeError('Expected exact five-package manifest')
pending=[];done=[]
for pkg,row in meta['packages'].items():
    dst=content/rel(pkg)
    a=B/'Before/Content'/rel(pkg)
    b=B/row['host']/'Content'/rel(pkg)
    if not dst.resolve().is_relative_to(content.resolve()) or a.resolve()!=a or b.resolve()!=b:raise ValueError('Not a regular package '+pkg)
    if digest(a)!=row['before'] or digest(b)!=row['after']:raise RuntimeError('Unexpected original or new revision '+pkg)
    old,new,src,fallback=(row['after'],row['before'],a,b) if restore else (row['before'],row['after'],b,a)
    current=digest(dst)
    if current==new:continue
    if current!=old:raise RuntimeError('Preserving concurrent change '+pkg)
    pending.append((dst,old,new,src,fallback))
meta['transferred']=len(pending)
tmp_files=[]
try:
    for dst,old,new,src,fallback in pending:
        tmp=dst.with_suffix('.viewlod-'+uuid.uuid4().hex+'.tmp')
        shutil.copy2(src,tmp)
        if digest(tmp)!=new:raise RuntimeError('Transfer failed '+dst.name)
        tmp_files.append((tmp,dst,old,new,fallback))
    write(B/'Release'/'transaction.json',dict(time=when(),restore=restore,assets=meta['packages']))
    for tmp,dst,old,new,fallback in tmp_files:
        if digest(dst)!=old:raise RuntimeError('Active version changed '+dst.name)
        os.replace(tmp,dst);done.append((dst,old,new,fallback))
        if digest(dst)!=new:raise RuntimeError('Incomplete transfer '+dst.name)
except Exception:
    for dst,old,new,fallback in reversed(done):
        if digest(dst)!=new:continue
        recovery=dst.with_suffix('.undo-'+uuid.uuid4().hex+'.tmp')
        shutil.copy2(fallback,recovery)
        if digest(recovery)==old and digest(dst)==new:os.replace(recovery,dst)
    raise
meta['updated']=when()
write(B/('restored.json' if restore else 'published.json'),meta)
print('VIEW_LOD', 'RESTORED' if restore else 'PUBLISHED',len(pending),meta['updated'])
