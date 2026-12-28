"""Continue FashionCraft from its saved velocity cache. Keep the source and second solve separate."""
import os,json,zipfile
from pathlib import Path
p=Path(os.environ['DN_WORK'])/'Pattern'
f=p/'Afternoon.fcraft'
if not (p/'First.fcraft').exists():f.rename(p/'First.fcraft')
with zipfile.ZipFile(p/'First.fcraft') as z: print('Initial',json.loads(z.read('cache/state.json'))['time_s'])
(p/'Continue.json').write_text(json.dumps([dict(tool='simulate',seconds=3.6,until_settled=True),
    dict(tool='save_project',name='Afternoon.fcraft'),dict(tool='export_garment',format='obj',name='Fitted')]),'utf8')
