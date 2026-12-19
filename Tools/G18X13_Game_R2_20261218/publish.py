"""Install only new, versioned tactical animations. Keep all previous packages."""
from dependencies import *
import os
def publish():
    state=json.loads((job/'ue_import.json').read_text())
    paths=set(state['saved'])
    if not state.get('complete') or not paths or any(not p.startswith('/Game/Weapons/G18/X13_R2_20261218/') for p in paths):raise ValueError('incomplete import')
    files=[]
    for pkg in sorted(paths):
        for ext in ('.uasset','.ubulk','.uexp','.uptnl'):
            rel=Path(pkg[6:]+ext)
            a=stage/rel;b=live/rel
            if ext!='.uasset' and not a.exists():continue
            sha=digest(a)
            if b.exists() and digest(b)!=sha:raise FileExistsError(b)
            files.append(dict(path=rel.as_posix(),bytes=a.stat().st_size,sha256=sha))
    for row in files:
        rel=row['path'];src=stage/rel;dst=live/rel
        if dst.exists():
            if digest(dst)!=row['sha256']:raise FileExistsError(dst)
            continue
        dst.parent.mkdir(parents=True,exist_ok=True)
        tmp=dst.with_name(dst.name+'.tactical-'+str(os.getpid())+'.tmp')
        with src.open('rb') as s,tmp.open('xb') as t:shutil.copyfileobj(s,t,1024*1024)
        tmp.rename(dst)
    (job/'published.json').write_text(json.dumps(dict(source=str(stage),destination=str(live.resolve()),packages=len(paths),files=files),indent=2))
    print('Published',len(paths),'new packages',sum(x['bytes'] for x in files),'bytes')


def outfits():
    state=json.loads((job/'ue_import.json').read_text())
    path=live/'ColdSteelData/modular_outfits.json';raw=path.read_bytes()
    text=raw.decode('utf-8')
    plan=[];bindings=[]
    for side,row in state['profiles'].items():
        new=json.dumps(row['mesh'])
        if new in text:continue
        original=json.dumps(row['source'])
        for m in re.finditer(re.escape(original)+r'\s*:\s*',text):
            entry,end=json.JSONDecoder().raw_decode(text,m.end())
            indent=text[text.rfind('\n',0,m.start())+1:m.start()]
            if indent.strip():raise ValueError('Unexpected profile')
            nl='\r\n' if '\r\n' in text else '\n'
            entry['hide_source_materials']=row['hide']
            entry['native_bare_arms']=True
            fragment=new+': '+json.dumps(entry,ensure_ascii=False,indent=2).replace('\n',nl+indent)+','+nl+indent
            plan.append((m.start(),fragment));bindings.append([side,entry])
    if not plan:return
    for at,fragment in sorted(plan,reverse=True):text=text[:at]+fragment+text[at:]
    json.loads(text.lstrip('\ufeff'))
    sha=hashlib.sha256(raw).hexdigest()
    backup=lab/'Before'/('modular_outfits.'+sha+'.json')
    backup.parent.mkdir(exist_ok=True,parents=True)
    if not backup.exists():backup.write_bytes(raw)
    (job/'outfits.json').write_text(json.dumps(dict(profiles=bindings,before=sha),indent=2))
    tmp=path.with_name(path.name+'.x13-'+str(os.getpid())+'.tmp')
    with tmp.open('xb') as f:f.write(text.encode('utf-8'))
    if digest(path)!=sha:raise RuntimeError('Catalog changed while writing the G18 entry')
    os.replace(tmp,path)
    print('Added',len(bindings),'V9 clothing bindings')
if __name__=='__main__':
    publish()
    outfits()
