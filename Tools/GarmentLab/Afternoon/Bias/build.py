"""Use the R10 trim and surface pipeline on the new cut. Never write into the prior edition."""
from pathlib import Path
import sys,runpy,os,json
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here))
import fit
if fit.a.parent.resolve()==fit.old.parent.resolve():raise RuntimeError('Choose a new edition')
fit.write(json.loads((here/(sys.argv[1] if len(sys.argv)>1 else 'release.json')).read_bytes()))
p=here.parent/'Stride'
sys.path.insert(0,str(p))
sys.argv=[str(p/'build.py'),str(p/'release.json')]
runpy.run_path(sys.argv[0],init_globals=dict(prepared_cut=True))
