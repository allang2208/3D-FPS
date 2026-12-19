from pads9 import *
for n in sys.argv[1:]:
 a=np.load(work/(n+'.npz'));p=a['p'];m=a['m']
 r=np.load(work/(n+'_pairs.npz'));masks=r['mask'];h=r['hits'];print(n, 'AB', np.flatnonzero(r['paircounts']).tolist()[:35],flush=True)
 for k in range(13):
  ids=np.where(h[:,k])[0]
  if k==0:ids=ids[h[ids,k]>165]
  if not len(ids):continue
  print(k,'max',h[ids,k].max())
  for section in np.split(ids,np.where(np.diff(ids)>2)[0]+1)[:10]:
   i=section[h[section,k].argmax()];j=(k-3)//2 if k>2 else 0
   t=(masks[i]&(1 if k==0 else 2 if k<3 else 4<<j))>0
   y=xform(p[i,t],inv(m[i,j]))
   print(int(section[0]),int(section[-1]),i,[bones[x] for x in np.where(wts[t].sum(0)>.75)[0]][:8],y.mean(0).round(2))
