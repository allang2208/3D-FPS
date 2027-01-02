"""Restore a copy from a verified volume into Work only; never publish a recovered old version."""
from prepare import *
import argparse
def restore(tag,target):
    check(tag in ('Baseline','Inputs','Prepared','PreparedNative','Approved'),'Explicit volume required')
    v=NAS/tag
    manifest=v/'manifest.json'
    receipt=load(v/'verified.json')
    source=v/'source.zip'
    check(load(OUT/(tag+'.json'))==receipt,'Proof changed')
    check(sha(manifest)==receipt['manifestSHA'] and sha(source)==receipt['zipSHA'],'Volume mismatch')
    dest=target.absolute()
    check(dest.is_relative_to(ROOT/'Work') and '..'not in dest.parts and dest.resolve()==dest and not dest.exists(),'Use a fresh Work subfolder')
    rows=load(manifest);dest.mkdir(parents=True,exist_ok=False)
    with zipfile.ZipFile(source) as z:
        check(sorted(z.namelist())==sorted(r['member']for r in rows),'Member mismatch')
        for r in rows:
            p=dest/r['member']
            check(p.resolve()==p and p.is_relative_to(dest) and ':'not in r['member'] and '..'not in p.parts,'Unexpected path')
            p.parent.mkdir(parents=True,exist_ok=True)
            with z.open(r['member'])as a,p.open('xb')as b:shutil.copyfileobj(a,b,1024*1024)
            check(p.stat().st_size==r['bytes'] and sha(p)==r['sha256'],p)
    print('Recovered',len(rows),'files under',dest,flush=True)
if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('tag');ap.add_argument('target',type=P)
    args=ap.parse_args();restore(args.tag,args.target)
