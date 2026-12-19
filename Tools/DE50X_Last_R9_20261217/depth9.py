from transfer import *
from depth import depth,crosscheck,triR,idsL
r={}
for key in ('last','empty','inspect','reload','fire','equip'):
    p=np.load(work/key/'evaluated.npy','r')
    flags=np.load(work/key/'geometry.npz')['hits']
    frames=np.flatnonzero(flags[:,0])
    mask=crosscheck(p[frames],triR,idsL)
    peak=depth(p,triR,idsL,frames,mask)[:,0]*10
    r[key]={'max_sample_mm':float(peak.max()),'sample':int(frames[peak.argmax()]),'p95_mm':float(np.percentile(peak,95))}
    print(key,r[key],flush=True)
(work/'Project'/'Overlap.json').write_text(json.dumps(r,indent=2))
