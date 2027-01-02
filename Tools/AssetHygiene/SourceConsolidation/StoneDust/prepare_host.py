"""Create an unused commandlet host, never a copy of the production project."""
from pathlib import Path
from hashlib import sha256
import json, os, sys

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3]


def prepare(target):
    out=target.absolute()
    if (os.path.lexists(out) or out.resolve()!=out or not out.is_relative_to(ROOT/'Work')):
        raise ValueError('Choose a new standalone directory below Work')
    manifest=HERE/'edition.json'
    info=json.loads(manifest.read_bytes())
    for rel,digest in info['files'].items():
        p=ROOT/'SourceAssets/EnhancementMaterials5080_20260911/UE'/rel
        if p.resolve()!=p or sha256(p.read_bytes()).hexdigest()!=digest:
            raise ValueError(p)
    out.mkdir(parents=True,exist_ok=False)
    (out/'Content').mkdir()
    with (out/'StoneDust.json').open('x',encoding='utf8') as f:
        json.dump(dict(project=str(ROOT),digest=sha256(manifest.read_bytes()).hexdigest()),f)
    with (out/'StoneDust.uproject').open('x',encoding='utf8') as f:
        json.dump(dict(FileVersion=3,EngineAssociation='5.8',Plugins=[
            dict(Name=k,Enabled=True) for k in ['PythonScriptPlugin','EditorScriptingUtilities']]),f,indent=2)


if __name__=='__main__':
    prepare(Path(sys.argv[1]))
