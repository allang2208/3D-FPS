"""Reconstruct the stock face, edge and cut-surface data plus both procedural shaders."""
from pathlib import Path
import numpy as np
from scipy import ndimage as ndi
import ast,re,hashlib,json
def need(v,why):
    if not v:raise ValueError(why)
def runs(row):
    a=np.flatnonzero(np.diff(np.r_[0,row,0]))
    return list(zip(a[::2],a[1::2]))
def plan(surface):
    quads=[]
    prior={}
    for y,line in enumerate(surface):
        current={}
        for x,x1 in runs(line):
            if (x,x1)in prior:
                i=prior[x,x1];quads[i][3]=y+1
            else:
                i=len(quads);quads.append([x,y,x1,y+1])
            current[x,x1]=i
        prior=current
    edges=[]
    for flip,cells in enumerate([surface,surface.T]):
        borders=-np.diff(np.pad(cells.astype('i1'),((1,1),(0,0))),axis=0)
        for y,r in enumerate(borders):
            for s in (-1,1):
                for x,end in runs(r==s):
                    edges.append([y,x,y,end,s,0]if flip else[x,y,end,y,0,s])
    return np.array(quads,dtype='i4'),np.array(edges,dtype='i4')
def build(mask,u,thick,budget):
    faces,edges=plan(mask)
    inner=ndi.binary_erosion(mask,structure=np.ones((3,3),bool))
    core,_=plan(inner)
    y,x=np.where(mask & ~inner)
    h,w=mask.shape
    basic=len(faces)*2+len(edges)
    detailed=len(x)*9+max(basic,len(faces)+len(core)+len(edges))<=budget
    need(basic<=budget,'base budget')
    bevel=min(.045,u*.22,thick*.1) if detailed else 0.
    # The three spans on each boundary axis are the two bevels and flat center.
    z=np.empty((0,4,4))
    if detailed:
        r=bevel/u
        v,t=np.meshgrid([0.,r,1.-r,1.],[0.,r,1.-r,1.],indexing='ij')
        pad=np.pad(mask,1)
        dist=np.full((len(x),4,4),r)
        for dy in (-1,0,1):
            for dx in (-1,0,1):
                if not dx and not dy:continue
                gap=~pad[y+dy+1,x+dx+1]
                dx0=t if dx<0 else 1-t if dx>0 else 0
                dy0=v if dy<0 else 1-v if dy>0 else 0
                dist[gap]=np.minimum(dist[gap],np.hypot(dx0,dy0))
        z=thick-bevel+dist*u
    a,b,c,d,nx,ny=edges.T
    stock_edge=((a==0)&(c==0))|((a==w)&(c==w))|((b==0)&(d==0))|((b==h)&(d==h))
    color=np.stack([nx!=0,np.where(stock_edge,.18,1.),np.zeros(len(a)),np.ones(len(a))],axis=1).astype('f4')
    # UV is YZ on end grain and XZ along the side of the board.
    x1=np.where(nx!=0,-(b-h*.5)*u,(a-w*.5)*u)
    x2=np.where(nx!=0,-(d-h*.5)*u,(c-w*.5)*u)
    edge_uv=np.c_[x1,np.zeros(len(a)),x2,np.full(len(a),thick-bevel)]/40
    need(np.all(edge_uv[:,0]!=edge_uv[:,2]) and np.all(edge_uv[:,3]>0),'UV')
    need(sum((f[2]-f[0])*(f[3]-f[1])for f in faces)==mask.sum(),'covered area')
    layers=dict(bottom=faces,top=core if detailed else faces,edges=edges,
                bevelCells=np.stack([x,y],axis=1)if detailed else np.empty((0,2)),heights=z,edgeData=color,edgeUV=edge_uv)
    return layers,dict(faces=int(len(faces)),sides=len(edges),endGrain=int(np.count_nonzero(nx)),cutEdges=int((~stock_edge).sum()),
                       area=int(mask.sum()),bevelCm=bevel,quadCount=len(faces)+len(edges)+len(layers['top'])+9*len(z),
                       sha256={k:hashlib.sha256(v.tobytes()).hexdigest()for k,v in layers.items()})
def main():
    text=Path('author_materials.py').read_text(encoding='utf-8-sig')
    marks,=[q.value for q in ast.walk(ast.parse(text))if isinstance(q,ast.Constant)and isinstance(q.value,str)and 'Only waste' in q.value]
    shader=Path('stock_surface.hlsl').read_text(encoding='utf-8-sig')
    code=Path('WoodworkingStockSurface.cpp').read_text(encoding='utf-8-sig')
    need(all(token in code for token in ('Min3(.045,Units*.22,Thickness*.1)','FVector2d(P.Y,P.Z)','FVector2d(P.X,P.Z)','OriginalEdge?.18f:1.f','Boundary.Num()*9','UV/UVScale')), 'check surface recipe')
    attr=lambda filename,key:float(re.search(key+r'=([.0-9]+)',Path(filename).read_text(encoding='utf-8-sig'))[1])
    t=attr('WoodworkingSaw.h','StockThickness')
    budget=int(attr('WoodworkingStockGeometry.h','MaximumQuads'))
    spec=json.loads(Path('woodworking.json').read_bytes())
    u=spec['saw']['centimetersPerPixel']
    out=dict(centimetersPerPixel=u,thickness=t,budget=budget,shaders={},surfaces={})
    for n,s in [('M_WoodworkingStockV2',shader),('M_WoodworkingMarksV2',marks)]:
        Path(n+'.hlsl').write_bytes(s.encode('utf8'))
        out['shaders'][n]=hashlib.sha256(s.encode('utf8')).hexdigest()
    for item in spec['patterns']:
        name=item['id']
        with np.load(name+'.npz',allow_pickle=False)as d:a=d['target']
        if 'uncut' not in out['surfaces']:
            layers,num=build(np.ones_like(a),u,t,budget)
            np.savez('uncut.stock.npz',**layers)
            out['surfaces']['uncut']=num
        layers,num=build(a,u,t,budget-2*len(plan(a)[1]))
        np.savez(name+'.stock.npz',**layers)
        out['surfaces'][name]=num
    Path('surface.json').write_text(json.dumps(out,indent=2),encoding='utf8')
if __name__=='__main__':main()
