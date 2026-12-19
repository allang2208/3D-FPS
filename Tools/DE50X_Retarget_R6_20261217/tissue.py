from relax6 import *
d=np.load(work/'clean.npz');p,m,b=d['p'],d['m'],d['bones']
hit=np.load(work/'clean_pairs.npz')['mask']
f=weight(['index_03_r','index_02_r'])
field=band(((hit[:,right]&2).sum(1)>0).astype('f'),3,.69)
for i in np.where(field>.001)[0]:
    j=index['index_03_r']
    # A tiny invaginated patch at the tip is fitted to the original V9 surface
    # in the corresponding distal bone, retaining its measured motion.
    q=xform(ref,b[i,j]@inv(bind[j]))
    z=p[i].copy()
    x,y,t=xform(z,inv(m[i,0])).T
    w=field[i]*smooth(42.35,43.65,y)*f
    shift=m[i,0,:3,0]*1.22
    p[i]+=(q+shift-z)*w[:,None]
    p[i]+=np.outer(np.clip(f*1.5,0,1)*field[i]*.47,m[i,0,:3,0])
    for _ in range(3):p[i]+=(W@p[i]-p[i])*(w*.32)[:,None]
a=band(((hit&32).sum(1)>0).astype('f'),3,1.)
for i in np.where(a>.001)[0]:
    X,Y,Z=xform(p[i],inv(m[i,3])).T
    fac=np.exp(-((X-1.2)/1.28)**2-((Y-2.58)/.85)**2-((Z-.50)/1.36)**2)
    p[i]+=np.outer(fac*(~right)*a[i],m[i,3,:3,:3]@np.array([.24,.42,.04]))
save('R6',p,m,b)
