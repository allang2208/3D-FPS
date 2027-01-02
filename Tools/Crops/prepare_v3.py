"""Expand the approved local attachments into an empty staging tree. No imports."""
import hashlib,json,zipfile
from pathlib import Path


def unpack(packages, source, approved):
    source=Path(source)
    if source.exists() or source.resolve()!=source.absolute() or len(approved)!=5:
        raise ValueError('Expected five attachments and a new physical staging folder')
    files={}
    for item in approved:
        name=item['filename']
        if Path(name).name!=name:raise ValueError(name)
        path=Path(packages)/name
        if path.stat().st_size!=item['bytes'] or hashlib.sha256(path.read_bytes()).hexdigest()!=item['sha256']:
            raise ValueError('Unapproved crop archive: '+str(path))
        with zipfile.ZipFile(path) as z:
            for e in z.infolist():
                rel=e.filename
                if rel.startswith('/') or '..' in rel.split('/') or ':' in rel or '\\' in rel:raise ValueError(rel)
                if e.is_dir():continue
                data=z.read(e)
                if files.setdefault(rel,data)!=data:raise ValueError('Conflicting source: '+rel)
    expected=json.loads(files['package_verification.json'])['files']
    actual={name:hashlib.sha256(data).hexdigest()for name,data in files.items()}
    if len(expected)!=152 or len(files)!=159 or {n:h for n,h in actual.items() if n.endswith(('.fbx','.png'))}!=expected:
        raise ValueError('Manifest and model or texture payload disagree')
    source.mkdir(parents=True,exist_ok=False)
    for name,data in files.items():
        dest=source/name
        dest.parent.mkdir(parents=True,exist_ok=True)
        with dest.open('xb') as stream:stream.write(data)
    return actual


if __name__=='__main__':
    import argparse
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('new_directory',type=Path,help='New direct child of Work')
    target=cli.parse_args().new_directory.absolute()
    project=Path(__file__).resolve().parents[2]
    if target.parent!=project/'Work':raise ValueError('Use a new child of the project Work directory')
    src=project/'SourceAssets/CropsV3_20261022'
    audit=json.loads((src/'Receipts/package-audit.json').read_bytes())
    print('Approved sources:',len(unpack(src/'Packages',target,audit['packages'])))
