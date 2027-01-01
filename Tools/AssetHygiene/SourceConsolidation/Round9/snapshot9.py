"""Certify the exact Blender readers that produced Furniture evidence, after a concurrent reader update."""
from r9 import *
if __name__=='__main__':
    g='Furniture'
    rec=REC/g
    p=NAS/g
    a=p/'Master.zip';mf=p/'master-manifest.json'
    require(not (rec/'master-verified.json').exists() and not (p/'master-verified.json').exists(),g)
    changed={'cold9.py':'5655f9473c7bdffa6ef127209bee997ba78a39d9119ebf516721d806f287f782',
             'inspect9.py':'33a378a62aea58cae059b5bf89e8b5f8d6cd8ec41f6283276219865732f129bd'}
    rows=load(mf);before=sha(a);expected=sha(mf);snap={}
    with zipfile.ZipFile(a) as data:
        require(len(data.namelist())==len(rows) and set(rows)==set(data.namelist()),g)
        for name,row in rows.items():
            path=Path(row['path'])
            require(not row['stream'] and plain(path) and data.getinfo(name).file_size==row['bytes'],name)
            with data.open(name) as obj:require(hashlib.file_digest(obj,'sha256').hexdigest()==row['sha256'],name)
            if path.parent==HERE and path.name in changed:
                require(name==path.relative_to(ROOT).as_posix() and row['sha256']==changed[path.name],path)
                copy=rec/'ToolsAtRun'/path.name;copy.parent.mkdir(exist_ok=True)
                with copy.open('xb') as f:f.write(data.read(name))
                require(sha(copy)==row['sha256'],copy)
                snap[path.name]=dict(reader=str(copy),atRun=sha(copy),newer=sha(path))
            else:require(sha(path)==row['sha256'] and all(row[k]==v for k,v in ident(path).items()),path)
    require(set(snap)==set(changed) and sha(a)==before and sha(mf)==expected,g)
    cert=dict(batch=BATCH,archive=str(a),verified=now(),manifestSHA256=expected,sha256=before,stored=a.stat().st_size,
              files=len(rows),streams=0,bytes=sum(v['bytes']for v in rows.values()),readers=snap)
    dump(p/'master-verified.json',cert)
    require(load(p/'master-verified.json')==cert,p)
    savecopy(mf,rec/mf.name,expected)
    dump(rec/'master-verified.json',cert)
    print(now(),'Furniture master VERIFIED',cert['files'],cert['bytes'],snap.keys())
