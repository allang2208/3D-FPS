"""Re-open with a new engine. Capture actual clothing, all LOD data and colour masks."""
from pathlib import Path
exec(compile(Path(__file__).with_name('capture.py').read_text(encoding='utf-8-sig'),__file__,'exec'))
from start27 import stage,temporary
for r in read(stage/ver/'saved.json').values():
    if r['kind']!='Robe':continue
    obj=u.load_asset(r['dest'])
    if u.GuardPoseLibrary.contact_source(obj,str(temporary/ver/(r['id']+'.reload')))!=1:raise RuntimeError(r['id'])
    u.log('CARRY_REOPEN '+r['id'])
