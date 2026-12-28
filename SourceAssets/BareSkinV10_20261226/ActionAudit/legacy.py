"""Supplemental named-track transfer of retained old M4 clips. Not selected in MW19."""
from matrix import *
import matrix,guarded
from routes import alias
def paths():
    records=load(D/'grips_unmatched.json')
    tracks=sorted(set(v for r in records for v in [r['base'],r['playback']]))
    assert len(tracks)==8 and all(set(Anim(p).track)<=set(rig('56a5bcfd1c23').names)for p in tracks)
    m='56a5bcfd1c23'
    return {g:tracks for g in load(D/'routes.json')if g.endswith(m) or g in [j+'_'+j for j in alias[m]]}
if __name__=='__main__':
    name='legacy_'+sys.argv[1];folder=D/(name+'_counts');folder.mkdir(exist_ok=True)
    assert not list(folder.glob('*.npy'))
    with ThreadPoolExecutor(4)as pool,(D/(name+'.jsonl')).open('w')as f:
        matrix.pool=guarded.pool=pool
        for pair,clips in paths().items():
            ans=matrix.run_pair(pair,clips,'lod',folder)if sys.argv[1]=='before'else guarded.job(pair,clips,'lod',folder,96)
            print(pair,sum(r['total']for r in ans))
            for r in ans:f.write(json.dumps(r)+'\n')
