"""Publish just the pre-existing single-hand assets listed by the import and icon stage."""
from dependencies import *
import os
before=lab/'Before/Content'
art_src=Path('F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons')/tool.name
def atomic(src,dst,expected=None):
    dst.parent.mkdir(exist_ok=True,parents=True)
    tmp=dst.with_name(dst.name+'.pv2-'+str(os.getpid())+'.tmp')
    with src.open('rb') as inp,tmp.open('xb') as out:
        shutil.copyfileobj(inp,out,1024*1024)
    if expected is None:
        tmp.rename(dst)
    else:
        if digest(dst)!=expected:raise FileExistsError(dst)
        os.replace(tmp,dst)
def publish():
    state=json.loads((job/'ue_import.json').read_text())
    prior=json.loads((job/'inputs.json').read_text())
    if not state.get('complete') or set(state['saved'])!={'/Game/Weapons/PitViper2011/Mixed20261218/SK_Dual_PitViper2011_l','/Game/ColdSteelData/Icons/ue_desert_eagle'}:raise ValueError('Incomplete single pistol revision')
    files=[]
    for pkg in state['saved']:
        if not pkg.startswith('/Game/'):raise ValueError(pkg)
        for ext in (['.uasset','.png'] if '/ColdSteelData/Icons/' in pkg else ['.uasset']):
            rel=pkg.removeprefix('/Game/')+ext
            src=stage/rel
            if ext=='.png':mirror(job/'Export'/src.name,src)
            dst=live/rel
            sha=digest(src);old=prior.get(rel)
            if old and digest(before/rel)!=old:raise ValueError('Missing original '+rel)
            if (digest(dst) if dst.exists() else None) not in (sha,old):raise FileExistsError(dst)
            if old!=sha:files.append(dict(path=rel,sha256=sha,before=old,bytes=src.stat().st_size))
    files.sort(key=lambda f:(f['before'] is not None,'Textures/' not in f['path'],'/MI_' in f['path']))
    applied=[]
    try:
        for row in files:
            rel=row['path'];dst=live/rel
            if dst.exists() and digest(dst)==row['sha256']:continue
            atomic(stage/rel,dst,row['before'])
            if row['before']:applied.append(row)
    except Exception:
        for item in reversed(applied):
            p=item['path'];atomic(before/p,live/p,item['sha256'])
        raise
    doc=dict(version='Pistol field 20261218',source=str(stage),content=str(live.resolve()),originals=str(before),packages=len(state['saved']),files=files)
    (job/'published.json').write_text(json.dumps(doc,indent=2))
    print('Pistol field',doc['packages'],'packages,',len(applied),'files replaced,',sum(x['bytes'] for x in files),'bytes')
def clothing():
    path=live/'ColdSteelData/modular_outfits.json';original=path.read_bytes()
    s=original.decode('utf-8');needle='"/Game/Weapons/PitViper2011/Integrated20261002/Dual/l/SK_Dual_PitViper2011_l.SK_Dual_PitViper2011_l"'
    new='"/Game/Weapons/PitViper2011/Mixed20261218/SK_Dual_PitViper2011_l.SK_Dual_PitViper2011_l"'
    if new in s:return
    decoder=json.JSONDecoder();positions=[];entries=[]
    for m in re.finditer(re.escape(needle)+r'\s*:\s*',s):
        row,end=decoder.raw_decode(s,m.end());indent=s[s.rfind('\n',0,m.start())+1:m.start()]
        if indent.strip():raise ValueError('Expected independent key')
        positions.append((m.start(),new+s[m.start()+len(needle):end]+',\n'+indent))
        entries.append(row)
    if not positions:raise ValueError('Missing left outfit profile')
    for start,extra in reversed(positions):s=s[:start]+extra+s[start:]
    json.loads(s.lstrip('\ufeff'))
    candidate=job/'outfit-field.tmp';candidate.write_bytes(s.encode('utf-8'))
    (job/'outfit-change.json').write_text(json.dumps(dict(key=new,source=needle,profiles=entries),indent=2))
    import hashlib
    sha=hashlib.sha256(original).hexdigest()
    (lab/'Before').mkdir(exist_ok=True);(lab/'Before'/('modular_outfits.'+sha+'.json')).write_bytes(original)
    atomic(candidate,path,sha)
    print('Added dedicated Viper offhand profiles',len(entries))
if __name__=='__main__':
    publish();clothing()
