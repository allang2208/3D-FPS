import shapely as sh
from nest import *
for path in sorted(W.glob('*_UV.npz')):
 if len(sys.argv)>1 and path.name[0] not in sys.argv[1:]:continue
 key=path.stem[:-3];d=np.load(W/(key+'.npz'));uv=np.load(path)
 a=[];nm=[]
 for i,n in enumerate(d['names']):
  tri=d[str(i)+'tri']
  a.append(uv[str(i)][tri].astype(np.float64));nm.extend([n]*len(tri))
 a=np.concatenate(a)
 polys=sh.polygons(a);q=sh.STRtree(polys)
 pairs=[]
 for i in range(0,len(polys),10000):
  x,y=q.query(polys[i:i+10000]);x+=i
  sel=(x<y)
  x=x[sel];y=y[sel]
  for j in range(6):
   vec=a[x,(j+1)%3]-a[x,j%3]
   s=a[y]-a[x,j%3,None,:]
   keep=(vec[:,0,None]*s[:,:,1]-vec[:,1,None]*s[:,:,0]).max(axis=1)>1.e-16
   x,y=x[keep],y[keep]
   if j==2:x,y=y,x
  pairs.extend(list(zip(y.tolist(),x.tolist())))
 counts={}
 for x,y in pairs:counts[nm[x]]=counts.get(nm[x],0)+1
 from collections import Counter
 print(key,'total',len(a),'overlap',len(pairs),counts,'bounds',a.min(),a.max(),'flipped or degenerate',(area(a)<=0).sum(),flush=True)
 (W/(key+'_ov.json')).write_text(json.dumps(pairs))
