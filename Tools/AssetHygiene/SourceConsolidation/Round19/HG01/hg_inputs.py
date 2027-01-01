import sys, runpy, json, hashlib
from pathlib import Path
import bpy
ROOT, OUT, BRANCH = sys.argv[sys.argv.index('--')+1:]
ROOT = Path(ROOT).resolve(strict=True)
OUT = Path(OUT).resolve()
def workspace(name):
    assert name == BRANCH
    OUT.mkdir(parents=True,exist_ok=False)
    inputs = json.loads((ROOT/'inputs.json').read_text('utf8'))[name]
    for file, digest in inputs.items():
        path = ROOT/file
        if path.resolve()!=path or not path.is_relative_to(ROOT) or hashlib.sha256(path.read_bytes()).hexdigest()!=digest:
            raise ValueError(file)
    (OUT/'opened.json').write_text(json.dumps(inputs,indent=2),encoding='utf8')
    return ROOT,OUT,*(ROOT/k for k in inputs if k.endswith('.blend'))
if __name__=='__main__':
    sys.path.insert(0,str(Path(__file__).parent))
    if BRANCH not in ('split','deadeye','magazines'):raise ValueError(BRANCH)
    runpy.run_path(str(Path(__file__).with_name(BRANCH+'.py')),run_name='__main__')
