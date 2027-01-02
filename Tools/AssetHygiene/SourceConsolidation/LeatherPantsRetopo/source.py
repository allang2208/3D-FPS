"""Freeze the live, UV/skin-complete high surface as a native authoring input."""
from prepare import *
from pathlib import Path

def clone_sources():
    source=load(PROOF/'Selection.json')['active']
    if list(source)!=list(inventory()):raise ValueError('Variants changed')
    MOTHER.mkdir(parents=True, exist_ok=False)
    master=MOTHER/'NativeHighSurface.zip'
    members=[]
    with zipfile.ZipFile(master,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=1,allowZip64=True) as z:
        for key,row in source.items():
            p=physical(key)
            if sha(p)!=row['old']:raise ValueError('Source changed: '+key)
            member='Content/'+p.relative_to(DATA).as_posix()
            z.write(p,member)
            members.append(dict(package=key,member=member,sha256=row['old'],bytes=p.stat().st_size))
    with zipfile.ZipFile(master)as z:
        if set(z.namelist())!={v['member']for v in members}:raise ValueError('Native high surfaces incomplete')
        for rec in members:
            with z.open(rec['member'])as f:
                if hashlib.file_digest(f,'sha256').hexdigest()!=rec['sha256']:raise ValueError(rec)
    save(MOTHER/'HighSurface.json',dict(members=members,sha256=sha(master),purpose='Native high topology, UV, tangent frames, paint, skin influences, original sections. Authoring only, never mount in game.'))
    print(len(members),master,master.stat().st_size)

if __name__=='__main__':clone_sources()
