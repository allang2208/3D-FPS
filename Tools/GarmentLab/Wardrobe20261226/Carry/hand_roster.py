"""Reconcile every current belt/harness selection with the signed Close27 export and Hand27 replacement set."""
from hand_base import *
import csv
def run():
    released=read(root/'published.json')
    updated={r['installed']:k for k,r in released.items()if r['kind']=='web'}
    old=read(art/'Close27/final.json')['meshes']
    levels=read(pictures/'verified.json')
    actual=read(pictures/'cold.json')
    active=table('player_body')
    source=contact_map('Hand27After')
    rows=[]
    for (rig,item,shirt),entry in sorted(source.items()):
        mesh,cargo=packref(active,rig,item,shirt)
        assert mesh==entry['harness']and (cargo or '')==entry['rigid_mesh']
        ref=mesh.split('.')[0];f=disk(ref)
        if ref in updated:
            k=updated[ref]
            record=levels[k]['levels'];digest=released[k]['final']
            assert actual[k]['path']==mesh and actual[k]['sha256']==digest
            group='Hand27'
        else:
            base=old[key(mesh)]
            record=base['lods'];digest=base['sha256']
            assert base['ref']==ref
            group='Close27'
        assert sha(f)==digest and len(record)==3,ref
        tri=[a['tris']for a in record]
        assert tri[0]>tri[1]>tri[2]>0,(mesh,tri)
        rows.append([rig,item,shirt or 'bare',group,*tri,ref,digest])
    assert len(rows)==len({r[-2]for r in rows})==210 and sum(r[3]=='Hand27'for r in rows)==14
    with (pictures/'harnesses.csv').open('w',encoding='utf-8-sig',newline='')as f:
        w=csv.writer(f);w.writerow(['体型','背包','上衣','UE 分级回读批次','LOD0','LOD1','LOD2','当前背带','当前 SHA256']);w.writerows(rows)
    print('HAND27_ROSTER',len(rows),[sum(r[j]for r in rows)for j in (4,5,6)])
if __name__=='__main__':run()
