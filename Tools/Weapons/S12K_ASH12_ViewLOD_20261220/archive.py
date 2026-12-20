"""Keep source recipes and the small review records outside the production mount."""
from source import *
out=B/'Release'
for item in [*T.glob('*.py'),*T.glob('*.ps1'),T/'README.md']:
    p=out/'Tools'/item.name
    p.parent.mkdir(exist_ok=True,parents=True)
    shutil.copy2(item,p)
shutil.copy2(T/'README.md',B/'README.md')
shutil.copytree(W/'Recipes',out/'Recipes',dirs_exist_ok=True)
for name in ['rose_RL_input.json','RL_generated.json','EX_generated.json','rose_RL_generated.json','optic_input.json','optic_generated.json']:
    if (W/name).is_file():shutil.copy2(W/name,out/name)
d=read(B/'published.json')
print('Package delta',sum(p['bytes']-p['bytes_before']for p in d['packages'].values()),'bytes')
