"""Create a new, non-publishing Work project from the registered dependency set."""
from pathlib import Path
from hashlib import sha256
import json, os, argparse

HERE=Path(__file__).resolve().parent
PROJECT=HERE.parents[3]

def prepare(project, dest, branch, inputs):
    if branch not in ('potion','lamp','tailoring'):
        raise ValueError(branch)
    work=dest.resolve()
    if work!=dest.absolute() or os.path.lexists(work) or not work.is_relative_to(project/'Work'):
        raise ValueError('Choose a new physical directory in project Work')
    work.mkdir(parents=True,exist_ok=False)
    content=work/'Content'
    root=(project/'Content').resolve()
    names=set()
    for rec in inputs:
        name=Path(rec['package'])
        if name.is_absolute() or '..' in name.parts or name.suffix!='.uasset' or name in names:
            raise ValueError(name)
        names.add(name)
        p=root/name
        if p.resolve()!=p:
            raise ValueError(p)
        data=p.read_bytes()
        if sha256(data).hexdigest()!=rec['sha256']:
            raise ValueError('Changed dependency '+str(p))
        q=content/name
        q.parent.mkdir(parents=True,exist_ok=True)
        with q.open('xb') as f:
            f.write(data)
        if sha256(q.read_bytes()).hexdigest()!=rec['sha256']:
            raise ValueError(q)
    desc=dict(FileVersion=3,EngineAssociation='5.8',Plugins=[
        dict(Name=n,Enabled=True) for n in ('PythonScriptPlugin','EditorScriptingUtilities','GeometryScripting')])
    with (work/'LodCandidate.uproject').open('x',encoding='utf8') as f:
        json.dump(desc,f,indent=2)
    with (work/'LodRestore.json').open('x',encoding='utf8') as f:
        json.dump(dict(branch=branch,project=str(project)),f)
    return len(names)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('branch',choices=['potion','lamp','tailoring'])
    p.add_argument('target',type=Path)
    args=p.parse_args()
    inputs=json.loads((HERE/'profiles.json').read_bytes())['host'][args.branch]
    print('Prepared',prepare(PROJECT,args.target,args.branch,inputs),'isolated package copies')
