"""Restore a block-shared ZIP into a new offline folder. Only standard Python is required.
Usage: python recovery.py Originals.zip NEW_FOLDER
Each stream is recomposed in order and independently checked. Never overwrites a production source."""
import sys,os,json,hashlib,zipfile
from pathlib import Path
def need(v,s):
    if not v:raise ValueError(s)
def recover(z,folder=None):
    meta=json.loads(z.read('files.json'))
    refs={h for v in meta.values()for h in v['parts']}
    need(len(z.infolist())==len(refs)+1 and set(z.namelist())=={'files.json'}|{'Blocks/'+h for h in refs},'archive members')
    if folder is not None:
        need(not folder.exists() and folder==folder.resolve(),folder)
        folder.mkdir(parents=True)
    for key,v in sorted(meta.items(),key=lambda r:bool(r[1]['stream'])):
        h=hashlib.sha256();total=0;f=None
        if folder is not None:
            rel=v['restore'];q=folder/rel
            need(not Path(rel).drive and '..'not in Path(rel).parts and q.resolve()==q and q.is_relative_to(folder),rel)
            q.parent.mkdir(exist_ok=True,parents=True)
            tag=v['stream']
            need(not tag or (os.name=='nt' and tag.startswith(':')and not any(a in tag for a in ('/','\\','..'))),tag)
            f=Path(str(q)+tag).open('xb')
        try:
            for ref in v['parts']:
                data=z.read('Blocks/'+ref)
                need(hashlib.sha256(data).hexdigest()==ref,ref)
                h.update(data);total+=len(data)
                if f is not None:f.write(data)
        finally:
            if f is not None:f.close()
        need(total==v['bytes']and h.hexdigest()==v['sha256'],key)
    return meta
if __name__=='__main__':
    src=Path(sys.argv[1]).resolve(strict=True)
    with zipfile.ZipFile(src)as z:
        print(len(recover(z,Path(sys.argv[2]).absolute())))
