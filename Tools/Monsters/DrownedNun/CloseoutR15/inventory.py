from pathlib import Path
import json,struct,os,hashlib
out=Path(os.environ['DN_LOG'])
project=Path(__file__).resolve().parents[4]
read=json.loads((out/'Read.json').read_text())
b=(Path(os.environ['DN_ART'])/'Water/DNW2.bin').read_bytes()
assert b[:4]==b'DNW2'
counts=struct.unpack_from('<10I',b,4)
cursor=44
water={}
for label,count in zip('Idle Move Hit Stun Push Death Drive Crescent Votive Volley'.split(),counts):
    offs=struct.unpack_from('<%dI'%count,b,cursor)
    cursor+=count*4
    meta=[struct.unpack_from('<II',b,i) for i in offs]
    water[label]=dict(frames=count,peak_vertices=max(m[0] for m in meta),peak_triangles=max(2*m[1] for m in meta),mean_triangles=round(sum(2*m[1] for m in meta)/count),peak_payload=max(8+m[0]*20+m[1]*8 for m in meta))
stats={}
for label in read:
    grp=read[label]
    assert not grp['failed']
    assert all(v['skeleton']=='SK_'+('BriarHood' if label=='BriarHood' else 'DrownedNun')+'_Skeleton' and v['lock'] and not v['root'] for v in grp['anim'].values())
    assert all(v[0]>0 and not v[1] for v in grp['audio'].values())
    maps=grp['textures']
    stats[label]=dict(packages=grp['total'],motions=len(grp['anim']),sounds=len(grp['audio']),textures=len(maps),four_k=sum(1 for v in maps.values() if v[0]==v[1]==4096),non_streaming=sum(int(v[2]) for v in maps.values()),
        total_uasset_bytes=sum(f.stat().st_size for f in (project/'Content/Monsters'/label).rglob('*.uasset')))
print(stats)
print(water['Votive'],water['Crescent'])
(out/'budget.json').write_text(json.dumps(dict(content=stats,flow=water,DNW2_bytes=len(b),GPU_measured=False),indent=2))
