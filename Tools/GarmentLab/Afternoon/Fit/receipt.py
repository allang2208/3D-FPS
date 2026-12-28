"""Record measured differences, full pair list and limits of the scoped offline review."""
import os,json,numpy as np,shutil
from pathlib import Path
from zipfile import ZipFile
from hashlib import sha256
root=Path(os.environ['DN_WORK']);review=Path(os.environ['AF_REVIEW'])
def read(path):return json.loads(path.read_bytes())
def write(path,d):path.write_text(json.dumps(d,indent=2,ensure_ascii=False)+'\n','utf8')
def digest(path):
    with path.open('rb') as f:
        h=sha256()
        for b in iter(lambda:f.read(1048576),b''):h.update(b)
    return h.hexdigest()
def sizes(f):
    d=np.load(f/'Author/tailored.npz')
    def span(k,z=None):
        p=d[k].reshape(-1,3)
        if z is not None:p=p[abs(p[:,2]-z)<1.1]
        return np.ptp(p,axis=0).round(2).tolist()
    return dict(mantle_max_cm=span('Mantle')[0],waist_at_z106_cm=span('Coat',106)[:2],
                high_hip_at_z77_cm=span('Coat',77)[:2],coat_max_width_cm=span('Coat')[0],
                lowest_hem_cm=round(float(d['Coat'][:,:,2].min()),2))
def audit(tag):
    results={}
    for mode,poses in read(review/tag/'hits.json').items():
        coverage=read(review/tag/(mode+'_coverage.json'))
        counts={key:sum(int(p.get(key,[0])[0]) for p in poses.values()) for key in sorted({k for p in poses.values() for k in p})}
        results[mode]=dict(poses=list(poses),skin_exposed={p:q['count']for p,q in coverage.items()},sum_of_triangle_pairs=counts)
    return results
s=read(root/'Author/weight_transfer.json')
records=[json.loads(line)for line in (root/'Logs/Settle.jsonl').read_text('utf8').splitlines()]
solved=json.loads(records[-3]['result']['content'][0]['text'])['check']
with ZipFile(root/'Pattern/Afternoon.fcraft')as z:
    pat=json.loads(z.read('project.json'))['template'];clock=json.loads(z.read('cache/state.json'))['time_s']
report=dict(garment='Afternoon R4',dimensions_cm=dict(R3=sizes(root.parent/'R3'),R4=sizes(root)),
    process=dict(panels=len(pat['panels']),seams=len(pat['seams']),fashioncraft=solved,sewn_seconds=clock,
                 newton=read(root/'Author/simulation.json'),weights={key:sum(x[key] for x in s.values()) for key in ['surface','inpaint']},
                 fabric=read(root/'Maps/fabric.json')),
    samples=dict(body_vertices_per_pose=23561,horizontal_directions=8,inputs=['KukriDualIdleThirdPerson20261027','PlayerJump3P20261209'],
                 note='Visible skin = a sampled body vertex with a clear ray through both outfit and native skin. Finger geometry is separate. Nonzero pair counts include structural overlaps, never a claim of zero mesh contact. Offline LOD0 only.'),
    comparisons=dict(R3=audit('Before'),R4=audit('Finish')),
    sources={p.relative_to(root).as_posix():digest(p) for p in [root/'Author/Afternoon_BothForms.blend',root/'Pattern/Afternoon.fcraft',*sorted((root/'Game').glob('*.glb')),*sorted((root/'Game').glob('*.json'))]},
    runtime_tested=False)
write(root/'fit.json',report);write(review/'summary.json',report)
shutil.copyfile(Path(__file__).with_name('review.html'),review/'index.html')
print(report['dimensions_cm'],report['process']['weights'],report['process']['fashioncraft'])
for k,d in report['comparisons'].items():
    print(k,[(m,list(q['skin_exposed'].values())) for m,q in d.items()])
