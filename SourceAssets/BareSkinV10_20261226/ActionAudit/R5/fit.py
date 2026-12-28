"""Across multiple live recordings, grow the movable patch just far enough to resolve fixed boundary contacts."""
from expand import *
import replay,shutil,subprocess
from delta_scan import patch
def apply(tag,solver,new,first,sessions):
    if tag!='original':shutil.copy2(V/(solver+'.h'),V/(tag+'.h'))
    compiled=replay.build(tag)
    for name in ([new]if first else sessions):replay.replay(tag,name,compiled)
    rows=[r for n in sessions for r in load(compiled/(n+'.json'))]
    print('SUMMARY',tag,len(rows),[sum(x[k]for x in rows)for k in ['poses','before','after','wrist','immobile','regressions']],max(x['worst']for x in rows),flush=True)
    return sum(x['after']for x in rows)
def fit(start,prefix,sessions):
    solver='r11'
    apply('original',solver,sessions[-1],True,sessions)
    last=start
    for i in range(7):
        n=apply(last,solver,sessions[-1],i==0,sessions)
        if n==0:break
        tag=prefix+'_'+str(i)
        gather(tag,[last,'runtime_'+last])
        if load(V/tag/'added.json')==load(V/last/'added.json'):raise ValueError(('no new anchors',last))
        last=tag
    assert n==0
    print('RESOLVED',last,flush=True)
    patch(last,solver,5)
    print('FINISHED',last,flush=True)
if __name__=='__main__':fit(sys.argv[1],sys.argv[2],sys.argv[3:])
