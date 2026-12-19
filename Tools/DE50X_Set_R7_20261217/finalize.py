from refine import *
def finish(key):
    label=key+'3'
    d=np.load(work/(label+'.npz'));p,m,b,g=d['p'],d['m'],d['bones'],d['contact']
    t=np.load(work/(label+'_pairs.npz'));flags=t['mask']
    fg=((flags&2)>0)
    # Relax local creases. Retain the soft overlap between the two supporting hands.
    area=band(spread_mask(fg,17,11.),3,1.2)
    for j in np.where(area.max(1)>.0001)[0]:
        u=area[j,:,None]
        for _ in range(22):
            p[j]+=.61*u*(W@p[j]-p[j])
    hit=band(((flags&32).max(1)>0).astype('f'),4,1.2)
    for j in np.flatnonzero(hit>.001):
        x,y,z=xform(p[j],inv(m[j,3])).T
        r=np.exp(-((x+1.08)/1.66)**2-((y+2.37)/1.25)**2-((z+.74)/1.13)**2)*(~right)
        p[j]+=np.outer(r*hit[j],m[j,3,:3,:3]@np.array([-.51,-.42,-.49]))
    # Smooth local surface transitions only at the few flagged motion samples.
    ids=np.where((fg.any(1))|(hit>.001))[0]
    pts=p[ids]
    project(pts,m[ids],.046,(0,1,3),5)
    envelope(pts,m[ids],(0,1,3),.071)
    p[ids]=pts
    np.savez(work/(key+'.npz'),p=p,m=m,bones=b,contact=g)
if __name__=='__main__':
    for key in ('equip','inspect'):finish(key)
