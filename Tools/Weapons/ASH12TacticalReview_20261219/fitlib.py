from common import *
from mathutils.bvhtree import BVHTree
def tree(p,t):return BVHTree.FromPolygons(p.tolist(),t.tolist(),all_triangles=True)
def near(T,p):
    return min(T.find_nearest(q)[3] for q in p.tolist())
def clearance(A,p,B,q):
    n=len(A.overlap(B))
    return [n,0. if n else round(min(near(A,q),near(B,p)),4)]
def gripkey(n):
    return 'vertical' if 'vertical' in n else n.split('_')[0]
def host(i,kind='red',grip=None):
    if i==0:return crop(*geo(0),[-95,-155,-120],[99,216,122])
    if grip:return fetch(f'{i}_grip_'+gripkey(grip))
    return fetch(f'{i}_'+('flashlight' if kind=='light' else 'laser'))
def pack(p,f):
    k,ix=np.unique(f.ravel(),return_inverse=True)
    return p[k],ix.reshape(-1,3)
def solve(p,t,v,f,D,step=.3):
    # Signed movement along the chosen support normal. Positive means displace away from body.
    p,t=pack(p,t)
    low,high=p.min(0),p.max(0);pad=np.abs(D)*18.+.8
    V,T=crop(v,f,low-pad,high+pad)
    if not len(T):return None
    Q,F=crop(p,t,V.min(0)-pad,V.max(0)+pad)
    A=tree(V,T)
    def hits(u):return bool(A.overlap(tree(Q+D*u,F)))
    a=b=0.
    if hits(0.):
        while b<17. and hits(b):a=b;b+=step
    else:
        while a>-17. and not hits(a):b=a;a-=step
    if b>=17. or a<=-17.:return None
    for _ in range(15):
        m=(a+b)*.5
        if hits(m):a=m
        else:b=m
    return round(b,6)
def span(p,t,v,f,hit):
    if not hit:return []
    a,b=zip(*hit);s=p[t[list(a)]];h=v[f[list(b)]]
    return [np.maximum(s.min(1),h.min(1)).min(0).round(3).tolist(),np.minimum(s.max(1),h.max(1)).max(0).round(3).tolist()]
