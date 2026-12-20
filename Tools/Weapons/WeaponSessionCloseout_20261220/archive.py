"""Archive only scoped receipts. Do not copy network sandbox junctions or full user profiles."""
from pathlib import Path
import shutil,json,hashlib
t=Path(__file__).resolve().parent
p=t.parents[2];w=p/'Work'/t.name
z=Path('F:/FPSGAMEData/ArtProduction')/t.name
out=z/'Results'
out.mkdir(parents=True,exist_ok=True)
def copy(src,dst):
    dst.parent.mkdir(parents=True,exist_ok=True)
    if dst.is_file() and src.read_bytes()==dst.read_bytes():return
    shutil.copy2(src,dst)
for d in [t,w/'Before',w/'After']:
    target=z/('Recipe' if d==t else d.name)
    for f in d.rglob('*'):
        if f.is_file() and not f.is_symlink() and f.suffix in {'.cpp','.h','.md','.py','.ps1'}:
            copy(f,target/f.relative_to(d))
for f in w.iterdir():
    if f.is_file() and f.suffix in ('.json','.patch','.csv','.sha') and f.name!='reading.json':copy(f,out/f.name)
for kind in ('Net_*','Additional_*'):
    for d in w.glob(kind):
        if not d.is_dir():continue
        for f in d.glob('*.json'):copy(f,out/d.name/f.name)
        for f in d.glob('*.log'):
            q=[s for s in f.read_text('utf8',errors='replace').splitlines() if any(k in s for k in ('M870_PRESENTATION_NET','SHOTGUN_WIRE_HOST_READY','M870_PRESENTATION_REJOIN_READY','SAIGA_NETWORK PASS','SAIGA_NETWORK FAIL','PISTOL_AMMO_RESULT','RELOAD3P [','LogNet: Join succeeded','LogNet: Browse: 127.0.0.1:'))]
            (out/d.name).mkdir(exist_ok=True)
            (out/d.name/(f.stem+'_events.txt')).write_text('\n'.join(q),'utf8')
for f in ['private_link.log','audit_compile.log','private_link.rsp','audit_compile.rsp']:
    if (w/f).exists():copy(w/f,out/f)
copy(Path((w/'lastbuild.txt').read_text('utf-8-sig').strip()),out/'editor-build.log')
if (t/'README.md').exists():copy(t/'README.md',z/'README.md')
print('Receipts:',out)
