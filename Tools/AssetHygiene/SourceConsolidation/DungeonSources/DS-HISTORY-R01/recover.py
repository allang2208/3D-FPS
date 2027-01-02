"""Build a historical path map from independent receipts and materialize offline copies.
The old D/F destinations are labels only. Never import into Content or run archive code.
"""
import argparse,hashlib,json,zipfile
from pathlib import Path,PurePosixPath
def encode(v):
    return json.dumps(v,ensure_ascii=False,indent=2,sort_keys=True).encode('utf-8')
def digest(raw):return hashlib.sha256(raw).hexdigest()
def path_parts(raw):
    if not raw or raw.startswith('/') or '\\' in raw or ':' in raw or any(x in ('','.','..') or x.endswith(('.',' ')) for x in raw.split('/')):
        raise ValueError('Unsafe historical member')
    return PurePosixPath(raw).parts
def compile_map(source):
    file=Path(source)
    obj=json.loads(file.read_bytes());entries={};aliases=set()
    for group in obj['groups']:
        code=group['code']
        if len(path_parts(code))!=1:raise ValueError(code)
        folder=group['original']
        if not folder.startswith(('D:/FPS3D/FPSGAME/SourceAssets/','F:/FPSGAMEData/ArtProduction/')):raise ValueError(folder)
        for row in group['rows']:
            tail=PurePosixPath(row['old']).relative_to(folder).as_posix()
            path_parts(tail);path_parts(row['nas'])
            key=code+'/'+tail
            stem,tag=('D:/FPS3D/FPSGAME/','D_') if row['old'].startswith('D:/') else ('F:/FPSGAMEData/','F_')
            if not row['old'].startswith(stem) or tag+row['old'][len(stem):]!=row['nas']:raise ValueError('Disagreement with archive tree')
            sha=row['sha256']
            if len(sha)!=64 or not all(c in 'abcdef0123456789' for c in sha):raise ValueError(sha)
            if key.lower() in aliases:raise ValueError(key)
            aliases.add(key.lower())
            entries[key]=dict(old=row['old'],sha256=sha,size=row['size'],y=row['nas'],f='objects/'+sha,receipt=group['receipt'])
    if len(entries)!=581 or len({v['sha256']for v in entries.values()})!=235 or len(obj['groups'])!=10:raise ValueError('Incomplete history')
    return dict(sorted(entries.items()))
def retrieve(index,*,bundle=None,archive=None,output=None,group=None):
    if bool(bundle)==bool(archive):raise ValueError('Choose exactly one storage location')
    rows=compile_map(index)
    if group and group not in {key.split('/')[0] for key in rows}:raise ValueError('Unknown group')
    if output:
        out=Path(output).absolute()
        parent=Path(__file__).resolve().parents[5]/'Work'
        if out.parent!=parent or out.resolve()!=out or not out.name.startswith('History581-'):
            raise ValueError('Use a new project Work/History581-* child directory')
        out.mkdir(exist_ok=False)
    z=zipfile.ZipFile(bundle,'r') if bundle else None
    count=0
    try:
        if z and (len(z.namelist())!=235 or set(z.namelist())!={r['f']for r in rows.values()}):raise ValueError('Unexpected volume')
        for key,r in rows.items():
            if group and key.split('/')[0]!=group:continue
            if z:
                data=z.read(r['f'])
            else:
                root=Path(archive)
                file=root/r['y']
                if file.resolve()!=root.resolve()/r['y']:raise ValueError('Reparse point in archive tree')
                data=file.read_bytes()
            if len(data)!=r['size'] or digest(data)!=r['sha256']:raise IOError(key)
            if output:
                dest=out.joinpath(*path_parts(key))
                if dest.resolve()!=dest:raise ValueError(dest)
                dest.parent.mkdir(parents=True,exist_ok=True)
                with dest.open('xb')as stream:stream.write(data)
                if digest(dest.read_bytes())!=r['sha256']:raise IOError(dest)
            count+=1
    finally:
        if z:z.close()
    return dict(files=count,index=digest(encode(rows)),group=group)
if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('index',type=Path)
    loc=cli.add_mutually_exclusive_group(required=True)
    loc.add_argument('--bundle',type=Path)
    loc.add_argument('--archive',type=Path)
    cli.add_argument('--output',type=Path)
    cli.add_argument('--group')
    print(retrieve(**vars(cli.parse_args())))
