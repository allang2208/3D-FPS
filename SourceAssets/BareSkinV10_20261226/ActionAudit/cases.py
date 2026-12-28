"""Retain the original 23 views. Add the worst native pose on each unrepresented rig."""
from matrix import *
def build():
    base=(D/'cases.txt').read_text().splitlines()
    done={seqs[x.split()[2]]['skeleton']for x in base}
    groups=collections.defaultdict(list)
    for r in map(json.loads,(D/'lod_matrix.jsonl').read_text().splitlines()):
        sk=seqs[r['path']]['skeleton']
        if sk in done or r['mesh']!=r['leader']:continue
        if sk!=settings[r['mesh']]['bones'].split('.')[0]:continue
        groups[sk].append(r)
    assert set(groups)|done==set(rigs)
    for sk,rs in sorted(groups.items()):
        r=max(rs,key=lambda x:(x['max'],x['wr'],x['frames_bad']))
        k=r['mesh'];a=Anim(r['path']);v=linked(k,k,'lod')
        i=r['worst']
        met=v.run(v.inputs(a)[i:i+1])[0][0]
        side=max(layout[k]['sides'],key=lambda s:met[s]+met['w'+s])
        tag=str(len(base))+'_'+sk.split('/')[-1]
        base.append(f"{tag} {mesh_paths[k]} {a.path} {i/a.fps:.8f} {side} 4")
    # A commandlet can evaluate several poses in one engine frame. Avoid reuse of
    # cached render data when the next clip uses the very same component and mesh.
    base[9]=base[9].replace(' l 4',' r 4')
    base[10],base[16]=base[16],base[10]
    assert all(a.split()[1]!=b.split()[1]for a,b in zip(base,base[1:]))
    print(len(base),'views',len(set(rigs)),'skeletons')
    (D/'cases_all.txt').write_text('\n'.join(base)+'\n')
if __name__=='__main__':build()
