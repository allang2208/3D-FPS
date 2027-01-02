"""Offline raster and authoring layers for the five woodworking targets."""
from pathlib import Path
import numpy as np
from scipy import ndimage as ndi
import json,hashlib,re,sys
def need(c,n):
    if not c: raise ValueError(n)
def read(f):return json.loads(Path(f).read_bytes())
def pixels(array):return hashlib.sha256(np.ascontiguousarray(array).tobytes()).hexdigest()
def mask(cfg,pat):
    w,h=cfg['maskWidth'],cfg['maskHeight']
    y,x=np.mgrid[:h,:w]
    x=(x+.5)/w;y=(y+.5)/h
    inside=np.zeros((h,w),bool)
    outline=pat['outline']
    for i,(ax,ay)in enumerate(outline):
        bx,by=outline[i-1]
        if ay==by:continue
        inside^=((ay>y)!=(by>y)) & (x<(bx-ax)*(y-ay)/(by-ay)+ax)
    labels,n=ndi.label(inside)
    cells=[(int(py*h),int(px*w))for px,py in pat['connections']]
    need(len({int(labels[key])for key in cells})==1 and all(inside[k]for k in cells),pat['id'])
    boundary=inside & ~ndi.binary_erosion(inside)
    band=(~inside)&ndi.binary_dilation(inside,iterations=cfg['edgeBandPixels'])
    return inside,boundary,band,cells,n
def main(tag):
    w=read('woodworking.json')
    reply={}
    for pat in w['patterns']:
        name=pat['id'];need(re.fullmatch('[a-z0-9_]+',name),name)
        a,b,c,anchors,parts=mask(w['settings'],pat)
        np.savez(name+'.npz',target=a,boundary=b,band=c)
        reply[name]=dict(recipe=pat['craftRecipe'],vertices=len(pat['outline']),anchors=anchors,
            cells=int(a.sum()),perimeterCells=int(b.sum()),band=int(c.sum()),connectedComponents=parts,
            sha256=[pixels(layer)for layer in (a,b,c)])
    if tag=='PATTERN':
        r=read('woodworking-recipes.json')
        books={file:read(file+'.json')for file in ('items','bows','staffs')}
        items=books['items'];cores=read('wood-cores.json')['cores']
        need({v['recipe']for v in reply.values()}=={p['id']for p in r['recipes']}and len(reply)==len(r['recipes'])==5,tag)
        for item,entry in reply.items():
            spec,=[p for p in r['recipes']if p['id']==entry['recipe']]
            plan,=[k for k,v in items.items()if v.get('craft_recipe')==spec['id']]
            output=spec['output']['item']
            book,=[k for k,v in books.items()if output in v]
            need(items[plan]['craft_output']==output and all(v['item']in items for v in spec['inputs']),item)
            entry.update(design=plan,product=output,book=book,components=spec['inputs'],metal=spec.get('metal_count',0),
                         hide=spec.get('leather_count',0),cores=[]if spec.get('metal_count')else [v['item']for v in cores])
        p=reply['wooden_buckler_disc']
        need(p['vertices']==16 and p['metal']==4 and p['hide']==1 and not p['cores'],p)
        need(sum(bool(x['cores'])for x in reply.values())==3 and all(v['item'] in items for v in cores),cores)
    Path('masks.json').write_text(json.dumps(reply,indent=2,ensure_ascii=False),encoding='utf8')
if __name__=='__main__':main(sys.argv[1])
