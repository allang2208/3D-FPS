"""Regenerate a portable historical directory, with optional offline extraction only.
The archive's legacy scripts are inert evidence, never executable recovery commands.
"""
import argparse,json,hashlib,zipfile
from pathlib import Path
def sha(stream):return hashlib.file_digest(stream,'sha256').hexdigest()
def rebuild(index):
    data=json.loads(Path(index).read_text(encoding='utf-8-sig'))
    records={}
    for entry in data['journal']:
        path=Path(entry['path'])
        key=path.relative_to(data['from']).as_posix()
        if '..' in key.split('/') or key in records or ':' in key:raise ValueError(key)
        recovered=Path(data['to'])/key
        if recovered!=Path(entry['nas_backup']):raise ValueError('Original receipt disagrees')
        records[key]=dict(bytes=entry['bytes'],sha256=entry['sha256'].lower(),archive=recovered.as_posix(),
                          original=path.as_posix(),offline=key+('.txt' if path.suffix.lower()=='.ps1' else ''))
    if len(records)!=data['count']:raise ValueError('Incomplete archive')
    return dict(sorted(records.items()))
def recover(index,zipname=None,new_folder=None):
    entries=rebuild(index)
    if new_folder:
        new_folder=Path(new_folder).absolute()
        work=Path(__file__).resolve().parents[5]/'Work'
        if new_folder.parent!=work or not new_folder.name.startswith('HistoricalRecovery-') or work.resolve()!=work:
            raise ValueError('Only a new Project/Work/HistoricalRecovery-* directory is supported')
        new_folder.mkdir(exist_ok=False)
    bundle=zipfile.ZipFile(zipname) if zipname else None
    try:
        if bundle and sorted(bundle.namelist())!=list(entries):raise ValueError('Different archive inventory')
        for name,v in entries.items():
            with (bundle.open(name) if bundle else Path(v['archive']).open('rb')) as f:
                data=f.read()
            if len(data)!=v['bytes'] or hashlib.sha256(data).hexdigest()!=v['sha256']:raise ValueError(name)
            if new_folder:
                out=new_folder/v['offline']
                out.parent.mkdir(parents=True,exist_ok=True)
                if out.resolve()!=out:raise ValueError(out)
                with out.open('xb') as s:s.write(data)
                with out.open('rb') as s:
                    if sha(s)!=v['sha256']:raise IOError(out)
    finally:
        if bundle:bundle.close()
    return entries
if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('index',type=Path)
    parser.add_argument('--bundle',type=Path)
    parser.add_argument('--new-folder',type=Path)
    opts=parser.parse_args()
    print(json.dumps(recover(opts.index,opts.bundle,opts.new_folder),ensure_ascii=False,indent=2))
