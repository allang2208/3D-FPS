"""Finish the freely draping lower edges with more solver iterations, preserving rest length and pins."""
import os,json,zipfile
from pathlib import Path
root=Path(os.environ['DN_WORK']);p=root/'Pattern'
f=p/'Afternoon.fcraft'
if not (p/'Second.fcraft').exists():f.rename(p/'Second.fcraft')
with zipfile.ZipFile(p/'Second.fcraft') as z:
    board=json.loads(z.read('project.json'));print('Sewn through',json.loads(z.read('cache/state.json'))['time_s'])
(p/'FineOps.json').write_text(json.dumps([dict(tool='simulation_settings',iterations=44,damping=10.,friction=.72),
    dict(tool='simulate',seconds=1.65,until_settled=True),
    dict(tool='save_project',name='Afternoon.fcraft'),dict(tool='export_garment',format='obj',name='Final')]),'utf8')
