"""Use previously verified pairs only for identical packet bytes with exactly the same solver."""
from trial import *
from concurrent.futures import ThreadPoolExecutor
from collections import Counter
import coverage
def patch(tag,solver,workers,different=None):
    activate(solver)
    target=V/('results_'+tag);target.mkdir(exist_ok=True)
    prev={r['key']:r for r in load(D/'packets.json')}
    cfg={r['key']:r for r in load(V/tag/'packets.json')}
    mask=V/tag/'mask'
    overall=Counter()
    start=time.time();before=coverage.compact
    coverage.compact=lambda k,l,phase:before(k,l,phase,mask)
    with ThreadPoolExecutor(workers)as pool:
        for label,rows in sorted(grouped().items()):
            k=label[:12]
            if prev[k]==cfg[k] or (different is not None and k not in different):continue
            assert sha(V/tag/'packets'/cfg[k]['file'])==cfg[k]['sha256']
            key=cfg[k]['sha256']+'_'+sha(V/(solver+'.dll'))
            cache=V/'rescans'/key;cache.mkdir(exist_ok=True,parents=True)
            dest=cache/(label+'.json')
            if not dest.is_file():
                rs=coverage.run(label,rows,solver,96,pool)
                save(dest,rs)
            else:rs=load(dest)
            assert len(rs)==len(rows)
            save(target/dest.name,rs)
            overall.update({'pairs':len(rs),'frames':sum(r['keys']for r in rs),'folds':sum(r['total']for r in rs)})
            print(label,*overall.values(),round(time.time()-start,1),flush=True)
    print('DONE',overall)
if __name__=='__main__':patch(sys.argv[1],sys.argv[2],int(sys.argv[3]))
