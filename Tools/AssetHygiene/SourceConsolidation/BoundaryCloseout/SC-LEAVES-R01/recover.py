"""Extract a verified one-off recovery set into a new local workspace."""
from pathlib import Path
import argparse, hashlib, json, zipfile
def sha(b):return hashlib.sha256(b).hexdigest()
def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive",type=Path)
    parser.add_argument("workspace",type=Path)
    args=parser.parse_args()
    out=args.workspace.absolute()
    if out.resolve()!=out or not out.is_relative_to(Path.cwd()/'Work') or out.exists():
        raise ValueError('Expected unused workspace under Work, from project root')
    mf=args.archive.with_name('members.json')
    files=json.loads(mf.read_bytes())
    if sha(args.archive.read_bytes())!=files['sha256']:raise ValueError('archive changed')
    with zipfile.ZipFile(args.archive)as z:
        if sorted(z.namelist())!=sorted(files['members']):raise ValueError('member set')
        out.mkdir(parents=True)
        for key,item in files['members'].items():
            dest=out/key
            if not dest.resolve().is_relative_to(out)or ':'in key:raise ValueError(key)
            raw=z.read(key)
            if sha(raw)!=item['sha256']or len(raw)!=item['bytes']:raise ValueError(key)
            dest.parent.mkdir(parents=True,exist_ok=True)
            with dest.open('xb')as f:f.write(raw)
            if sha(dest.read_bytes())!=item['sha256']:raise ValueError(key)
    print('recovered',len(files['members']),'files to',out)
if __name__=='__main__':main()
