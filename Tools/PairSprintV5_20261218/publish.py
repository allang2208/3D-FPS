"""Install only new, versioned tactical animations. Keep all previous packages."""
from dependencies import *
import os
def publish():
    state=json.loads((job/'ue_import.json').read_text())
    paths={'/Game/Weapons/PairSprintV5_20261218/'+tag+'/'+side+'/A_Dual_'+stem+'_'+side+'_sprint'+suffix
        for tag,stem in [('M1911','N9'),('PitViper2011','PitViper2011'),('DesertEagle','DE50')]
        for side in ['r','l'] for suffix in ['', '_empty']}
    paths.add('/Game/Weapons/PitViper2011/PairSprintV5_20261218/SK_Dual_PitViper2011_r')
    if not state.get('complete') or set(state['saved'])!=paths:raise ValueError('Incomplete tactical take')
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
    # Insert one key into each body variant that already supports the right
    # Viper rig. Preserve all other bytes, including parallel clothing changes.
    path=live/'ColdSteelData/modular_outfits.json';raw=path.read_bytes()
    text=raw.decode('utf-8')
    original='"/Game/Weapons/PitViper2011/Integrated20261002/Dual/r/SK_Dual_PitViper2011_r.SK_Dual_PitViper2011_r"'
    new='"/Game/Weapons/PitViper2011/PairSprintV5_20261218/SK_Dual_PitViper2011_r.SK_Dual_PitViper2011_r"'
    if new in text:return
    plan=[];bindings=[]
    for m in re.finditer(re.escape(original)+r'\s*:\s*',text):
        entry,end=json.JSONDecoder().raw_decode(text,m.end())
        indent=text[text.rfind('\n',0,m.start())+1:m.start()]
        if indent.strip():raise ValueError('Expected a separate profile key')
        newline='\r\n' if '\r\n' in text else '\n'
        plan.append((m.start(),new+text[m.start()+len(original):end]+','+newline+indent))
        bindings.append(entry)
    if not plan:raise ValueError('Existing Viper bindings unavailable')
    for at,fragment in reversed(plan):text=text[:at]+fragment+text[at:]
    json.loads(text.lstrip('\ufeff'))
    sha=hashlib.sha256(raw).hexdigest()
    backup=lab/'Before'/('modular_outfits.'+sha+'.json')
    backup.parent.mkdir(exist_ok=True,parents=True)
    if not backup.exists():backup.write_bytes(raw)
    (job/'outfits.json').write_text(json.dumps(dict(key=json.loads(new),source=json.loads(original),profiles=bindings,before=sha),indent=2))
    tmp=path.with_name(path.name+'.v5-'+str(os.getpid())+'.tmp')
    with tmp.open('xb') as f:f.write(text.encode('utf-8'))
    if digest(path)!=sha:raise RuntimeError('Catalog changed while writing the Viper entry')
    os.replace(tmp,path)
    print('Added',len(bindings),'right arm clothing bindings')
if __name__=='__main__':
    publish()
    outfits()
