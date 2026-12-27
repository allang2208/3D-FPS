"""Use completed R4 captures only when their input mesh bindings and package digests are identical.
Rephotograph changed worn armour. Archive the correspondence for the viewer."""
from inventory import *
from fittings import bundle
from junctions import selected
import shutil
def main():
    prev,new=('ReviewR5','Release') if 'final' in sys.argv else ('ReviewR4','ReviewR5')
    x,y=[read(batch/v/'inventory.json')for v in (prev,new)]
    docs=[(read(batch/v/'modular_outfits.json'),read(batch/v/'player_body.json'))for v in (prev,new)]
    a,b=[review/v/'Studio' for v in (prev,new)]
    b.mkdir(exist_ok=True,parents=True)
    src=read(a/'cameras.json')
    output=read(b/'cameras.json')if (b/'cameras.json').is_file()else {}
    used={};redo=[]
    def match(x,y,r):
        return x['assets'][key(r)]['sha256']==y['assets'][key(r)]['sha256']
    for g in y['sets']:
        gid=g['id']
        for sex in ['Jason','Kaitlin','FP']:
            prefix=gid+'_'+sex+'_'
            if sex=='FP':
                pairs=[{q+rig:d['items'][q]['rig_meshes'][rig]for q in [g['pieces'][1],g['pieces'][3]]for rig in (['M4','ASH12','RuneSword'] if new=='Release' else y['rigs'])} for d,p in docs]
            else:pairs=[selected(d,p,g,sex)[0] for d,p in docs]
            if pairs[0]!=pairs[1]or any(not match(x,y,r)for r in pairs[0].values()if r):
                redo.append(prefix)
                continue
            for view,d in src.items():
                if view.startswith(prefix) and view not in output:
                    shutil.copy2(a/(view+'.png'),b/(view+'.png'))
                    output[view]=d
                    used[view]=sha(b/(view+'.png'))
            parts=a/(prefix+'parts.json')
            if parts.exists():shutil.copy2(parts,b/parts.name)
    if all(match(x,y,r['ref']) for r in x['assets'].values() if r['routes'][0].startswith('horse/')):
        for view,d in src.items():
            if view.startswith('Horse_')and view not in output:
                shutil.copy2(a/(view+'.png'),b/(view+'.png'))
                output[view]=d
                used[view]=sha(b/(view+'.png'))
    if new=='Release':
        assert not redo and len(src)==len(output)==441 and not read(a/'issues.json'),(redo,len(src),len(output))
        save(b/'issues.json',{})
    save(b/'cameras.json',output)
    save(b/'matched_inputs.json',dict(same=used,changed=redo))
    print(len(used),'identical inputs / fresh',redo)
if __name__=='__main__':main()
