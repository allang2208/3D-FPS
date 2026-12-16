"""Derive chalk geometry from an icon's unmodified alpha. No image files are edited.
Usage: armor_patterns.py <art batch> [output ...] [--write] [--st6-identity]
Only published outfit pieces can be changed. Do not regenerate the legacy wardrobe table.
"""
from pathlib import Path
import argparse, datetime, hashlib, json, os, sys
import numpy as np
from PIL import Image
from scipy import ndimage as nd
from scipy.spatial import cKDTree

root=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(root/'Tools/TailoringWorkbench'))
import generate_tailoring_data as chalk
data=root/'Content/ColdSteelData'
def read(k):return json.loads((data/(k+'.json')).read_bytes())

def trace(icon):
    # Screen-space chart of the entire image. Never use the alpha crop as UV placement.
    with Image.open(icon) as image:
        w,h=image.size
        alpha=np.asarray(image.getchannel('A'),dtype=np.float32)/255.
    field=np.pad(alpha,12)
    scale=256./max(w,h)
    field=nd.gaussian_filter(field,1.35/scale)
    labels,n=nd.label(field>.28)
    sizes=np.bincount(labels.ravel())[1:]
    if not n:raise ValueError(str(icon))
    ids=[int(a)+1 for a in np.argsort(-sizes) if sizes[a]>=sizes.max()*.024]
    # The tracing game consumes one closed path. Join significant islands along their
    # nearest points, preserving both boots/gloves and keeping the connecting span small.
    if len(ids)>1:
        region=labels==ids[0]
        for idx in ids[1:]:
            a=np.argwhere(region); b=np.argwhere(labels==idx)
            distance,nearest=cKDTree(a).query(b)
            best=distance.argmin()
            segment=np.linspace(a[nearest[best]],b[best],1+int(np.ceil(2*distance[best]))).round().astype(int)
            line=np.zeros_like(region);line[tuple(segment.T)]=True
            bridge=nd.distance_transform_edt(~line)<max(1.5,3.2/scale)
            field[bridge]=1
            region |= (labels==idx)|bridge
    points=chalk._marching_squares_longest_loop(field,.28)
    xy=np.asarray(chalk._taubin_smooth_closed(points,iters=4))-12
    lo,hi=xy.min(0),xy.max(0)
    mult=.8/max(hi-lo)
    origin=.5-(hi+lo)*.5*mult
    pts=chalk._simplify_closed([tuple(x) for x in xy*mult+origin],target_min=36,target_max=60)
    p=np.asarray(pts)
    if np.sum(p[:,0]*np.roll(p[:,1],-1)-p[:,1]*np.roll(p[:,0],-1))<0:p=p[::-1]
    start=np.argmin(2.2*p[:,1]+np.abs(p[:,0]-.5))
    p=np.roll(p,-int(start),axis=0)
    if len(p)<10 or p.min()<.04 or p.max()>.96:raise ValueError(str(icon))
    return p.round(4).tolist(),np.r_[origin,[w*mult,h*mult]].round(4).tolist(),len(ids)

def sample(poly):
    p=np.array(poly)
    return np.vstack([np.linspace(a,b,max(1,int(np.ceil(np.linalg.norm(b-a)/.003))),endpoint=False)
                      for a,b in zip(p,np.roll(p,-1,axis=0))])

def delta(a,b):
    return max(float(np.quantile(cKDTree(u).query(v)[0],.95)) for u,v in ((a,b),(b,a)))

def main():
    args=argparse.ArgumentParser()
    args.add_argument('batch',type=Path)
    args.add_argument('outputs',nargs='*')
    args.add_argument('--write',action='store_true')
    args.add_argument('--st6-identity',action='store_true')
    opt=args.parse_args()
    allowed=set();st6=set()
    for family in ('tactical','magic','heavy','marksman','work'):
        spec=read(family+'-designs')
        for group in spec['sets']:
            allowed.update(group['pieces'])
            if group['id']=='st6_tactical':st6.update(group['pieces'])
        if spec.get('belt'):allowed.add(spec['belt'])
    targets=set(opt.outputs) if opt.outputs else allowed
    if targets-allowed:raise ValueError('Unregistered item')
    paths=[data/'tailoring-recipes.json',data/'items.json']
    original=[p.read_bytes() for p in paths]
    table,items=[json.loads(b) for b in original]
    report={}
    for row in table['recipes']:
        key=row['output']
        if key not in targets:continue
        if opt.st6_identity and key in st6:
            row['armorSet']=items[key]['armorSet']='st6_tactical'
        icon=data/items[key]['ue_icon']
        new,box,islands=trace(icon)
        old=row['iconBox']
        offset=max(abs(a-b) for a,b in zip(old,box))
        difference=delta(sample(row['outline']),sample(new))
        redo=offset>.016 or difference>row['tolerance']
        if redo:row.update(outline=new,iconBox=box,patternType='silhouette_'+key)
        report[key]=dict(changed=redo,box_delta=round(offset,5),outline_p95=round(difference,5),
                         islands=islands,points=len(row['outline']),source=items[key]['ue_icon'],
                         sha=hashlib.sha256(icon.read_bytes()).hexdigest())
    if targets-set(report):raise ValueError('Missing recipes '+str(targets-set(report)))
    stamp=datetime.datetime.now().strftime('%Y%m%d-%H%M%S-%f')
    out=opt.batch/('Patterns-'+stamp)
    out.mkdir(parents=True)
    (out/'metrics.json').write_text(json.dumps(report,indent=2),encoding='utf8')
    if opt.write:
        for p,raw in zip(paths,original):
            if p.read_bytes()!=raw:raise RuntimeError('Concurrent edit '+str(p))
            (out/p.name).write_bytes(raw)
        for p,raw,obj in zip(paths,original,[table,items]):
            if obj==json.loads(raw):continue
            text=json.dumps(obj,ensure_ascii=False,indent=2)+'\n'
            if b'\r\n' in raw:text=text.replace('\n','\r\n')
            tmp=p.with_suffix('.'+stamp+'.tmp')
            tmp.write_bytes(text.encode('utf-8-sig' if raw.startswith(b'\xef\xbb\xbf') else 'utf-8'))
            if p.read_bytes()!=raw:raise RuntimeError('Concurrent edit '+str(p))
            os.replace(tmp,p)
    print(out,'patterns',len(report),'corrected' if opt.write else 'pending',sum(int(v['changed']) for v in report.values()))

if __name__=='__main__':main()
