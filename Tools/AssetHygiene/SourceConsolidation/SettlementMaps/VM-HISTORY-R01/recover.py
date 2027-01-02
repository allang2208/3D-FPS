"""Verify archived, source-pinned scene snapshots and optionally extract to a new work folder.
No package import or execution. Original paths label historical files only."""
from pathlib import Path,PurePosixPath
import argparse,zipfile,json,hashlib,contextlib
def checksum(raw):return hashlib.sha256(raw).hexdigest()
def load(p):return json.loads(p.read_bytes())
def remap(index):
    rows={}
    for entry in index['records']:
        old=entry['source']
        key=entry['relative']
        if old.startswith('D:/FPS3D/FPSGAME/SourceAssets/'):part='D_SourceAssets/'+old.split('SourceAssets/',1)[1]
        elif old.startswith('F:/FPSGAMEData/ArtProduction/'):part='F_ArtProduction/'+old.split('ArtProduction/',1)[1]
        else:raise ValueError(old)
        if ':' in key or '\\' in key or any(x in ('','.','..')or x.endswith((' ','.'))for x in key.split('/')):raise ValueError(key)
        prefix,relative=key.split('/',1)
        if prefix not in ('FPSGAME_AssetClean_20261226','FPSGAME_AssetClean_20261227') or relative!=part:
            raise ValueError('Check the journal against '+key)
        if key.lower() in rows:raise ValueError('Duplicate recovery key')
        rows[key.lower()]=entry
    if len(rows)!=index['count'] or len({v['sha256'] for v in rows.values()})!=index['unique']:raise ValueError('Incomplete list')
    return [rows[key]for key in sorted(rows)]
def recover(index,archive=None,bundle=None,previous=None,category=None,output=None):
    data=load(Path(index))
    rows=remap(data)
    if bool(bundle)==bool(archive):raise ValueError('Choose the NAS or the independent F archive')
    if category and category not in data['categories']:raise ValueError(category)
    if output:
        dest=Path(output).absolute()
        if dest.parent!=Path(__file__).resolve().parents[5]/'Work' or not dest.name.startswith('SceneRestore-')or dest.resolve()!=dest:
            raise ValueError('Use a new project Work/SceneRestore-* directory')
        dest.mkdir(exist_ok=False)
    done={};h=hashlib.sha256()
    with contextlib.ExitStack()as stack:
        packs={}
        if bundle:
            for name,value in [('current',bundle),('previous',previous or data['previousVolume'])]:
                if not any(r['volume']==name and (not category or r['category']==category) for r in rows):continue
                with Path(value).open('rb')as src:
                    if hashlib.file_digest(src,'sha256').hexdigest()!=data['volumes'][name]:raise ValueError(name)
                packs[name]=stack.enter_context(zipfile.ZipFile(value))
        for r in rows:
            if category and r['category']!=category:continue
            if bundle:
                raw=packs[r['volume']].read('objects/'+r['sha256'])
            else:
                path=Path(archive)/r['relative']
                if path.resolve()!=Path(archive).resolve()/r['relative']:raise ValueError(path)
                raw=path.read_bytes()
            if len(raw)!=r['bytes'] or checksum(raw)!=r['sha256']:raise ValueError(r['source'])
            done[r['category']]=done.get(r['category'],0)+1
            h.update(r['relative'].encode()+b'\0'+r['sha256'].encode())
            if output:
                p=dest/r['relative']
                if p.suffix.lower() in ('.bat','.ps1','.py','.cmd','.exe','.dll','.vbs','.js'):p=p.with_name(p.name+'.txt')
                if p.resolve()!=p:raise ValueError(p)
                p.parent.mkdir(exist_ok=True,parents=True)
                with p.open('xb') as f:f.write(raw)
                if checksum(p.read_bytes())!=r['sha256']:raise IOError(p)
    return dict(count=sum(done.values()),groups=done,digest=h.hexdigest())
if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('index',type=Path)
    for arg in ['archive','bundle','previous','output']:parser.add_argument('--'+arg,type=Path)
    parser.add_argument('--category')
    print(json.dumps(recover(**vars(parser.parse_args()))))
