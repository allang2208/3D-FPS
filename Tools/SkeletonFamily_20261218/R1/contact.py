from fitdata import *
import numba
@numba.njit(cache=True)
def depth(v,f,n,scale,mode):
 d=np.full((n,n),-1e5)
 for tri in f:
  a,b,c=v[tri[0]],v[tri[1]],v[tri[2]]
  x0=max(0,int(np.ceil(min(a[1],b[1],c[1])*scale+n//2)));x1=min(n-1,int((max(a[1],b[1],c[1])*scale+n//2)))
  y0=max(0,int(np.ceil(min(a[2],b[2],c[2])*scale+n//2)));y1=min(n-1,int((max(a[2],b[2],c[2])*scale+n//2)))
  D=(b[1]-a[1])*(c[2]-a[2])-(b[2]-a[2])*(c[1]-a[1])
  if abs(D)<1.e-12:continue
  for y in range(y0,y1+1):
   for x in range(x0,x1+1):
    dx=(x-n//2)/scale-a[1];dy=(y-n//2)/scale-a[2]
    u=(dx*(c[2]-a[2])-dy*(c[1]-a[1]))/D
    t=(dy*(b[1]-a[1])-dx*(b[2]-a[2]))/D
    if u>=-1.e-6 and t>=-1.e-6 and u+t<=1.000001:
     d[y,x]=max(d[y,x],mode*(a[0]+u*(b[0]-a[0])+t*(c[0]-a[0])))
 return d*mode
if __name__=='__main__':
 for k,(b,s,m,r) in cells(sys.argv[1] if len(sys.argv)>1 else 'Baseline'):
  h=depth(*b,281,40.,1)
  a=depth(*s,281,40.,-1)
  # Intersection of the projected footprints of the two visual components.
  z,x=np.mgrid[-140:141,-140:141]*.025
  inside=(abs(x)<1.9)&(abs(z)<1.95)&(h>-30)&(a<16)
  print(k.replace('ue_','').replace('__factory','')[:21].ljust(22),
   ' '.join('%5.2f'%min(7,max(-12,h[y,140])) for y in (200,180,165,140,115,100,80)), ' lead',round(a[140,140],2),
   'deep',round(np.max((h-a)[inside]),2),'cover',round(np.mean(h[inside]>=a[inside]),2),flush=True)
