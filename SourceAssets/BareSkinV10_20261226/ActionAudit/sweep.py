"""Do not start a carrier until all of its baseline routes and layers are complete."""
from mask import *
import grip_layers as gl,guarded,legacy
import shutil
def finished(k,log):
    text=(D/(log+'.log')).read_text()
    if 'Traceback' in text:raise RuntimeError(text[-500:])
    return 'DONE' in text or (text and text.splitlines()[-1][:12]>k)
def post():
    routes=load(D/'routes.json')
    layers=gl.pairs()
    old=legacy.paths()
    out=D/'post'
    out.mkdir(exist_ok=True)
    start=time.time()
    with ThreadPoolExecutor(10) as pool:
        gl.pool=guarded.pool=pool
        for k in sorted(mesh_paths):
            if (out/(k+'.json')).exists():continue
            while not (finished(k,'lod-run')and finished(k,'grip-run')):time.sleep(4)
            mask(k)
            result={};counts=[]
            for source,mapping in [('base',routes),('grip',layers),('old',old)]:
                rows=[]
                directory=D/('post_'+source+'_counts');directory.mkdir(exist_ok=True)
                counts.append('post_'+source)
                for pair,tracks in mapping.items():
                    if pair[:12]!=k:continue
                    rows.extend(gl.run(pair,tracks,'lod',True,directory) if source=='grip' else guarded.job(pair,tracks,'lod',directory,96))
                result[source]=rows
            hits=sum(r['total']for rs in result.values()for r in rs)
            save(out/(k+'.json'),result)
            print(k,len(result['base']),len(result['grip']),hits,round(time.time()-start,1),flush=True)
    print('DONE',len(mesh_paths))
if __name__=='__main__':post()
