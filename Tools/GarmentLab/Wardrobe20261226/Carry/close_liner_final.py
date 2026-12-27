"""Refresh two supplemental charcoal wear rows from live UE data."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from close_lining import selection,root as receipts
begin=Path(__file__).with_name('close_read.py').read_text(encoding='utf-8-sig').split('def run():')[0]
exec(compile(begin,__file__,'exec'))
out=root/'final.json'
cache=read(out)
M=cache['meshes'];A=cache['materials'];T=cache['textures']
edits=read(receipts/'applied.json')
for k,r in selection.items():
    ref=r['ref']
    live=sha(disk(ref))
    assert live==edits[k]['final']
    v=load(k,dict(r,sha256=live))
    assert v['slots']==M[k]['slots'] and v['skeleton']==M[k]['skeleton']
    assert sha(W/'readback.bin')==sha(receipts/'LiningNew'/(k+'.bin'))
    M[k]=v
    u.log('CARRY_FINAL_LINING '+k+' '+str([x['tris']for x in v['lods']]))
cache['accepted']=len(edits)
save(out,cache)
