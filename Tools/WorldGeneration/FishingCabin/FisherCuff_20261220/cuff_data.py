from measure_pattern import *
ix=np.load(w/'islands.npy')
def shaft(s='r'):
 h=q.rest[q.idx['upperarm_'+s],:3,3];o=q.rest[q.idx['lowerarm_'+s],:3,3];f=q.rest[q.idx['hand_'+s],:3,3]
 z=unit(f-o);x=unit(np.cross([0,0,1],z)); y=np.cross(z,x)
 return o,np.array([x,y,z]).T
o,axes=shaft()
def ringpos(points):
 p=(points-o)@axes
 return np.c_[p,np.linalg.norm(p[:,:2],axis=1)]
if __name__=='__main__':
 print('bones',len(q.names),len(b.names),q.names==b.names)
 print('origin',o,axes)
 for i in np.unique(ix[q.verts([0])]):
    ids=np.where(ix==i)[0];P=q.v[ids]
    if P[:,0].min()>-21:continue
    a=ringpos(P);print(i,len(ids),np.round(np.r_[P.min(0),P.max(0),a[:,2].min(),a[:,2].max()],2))
 for name,m,slots in [('shirt',q,[0]),('forearm',b,[1,2])]:
    ids=m.verts(slots);ps=ringpos(m.v[ids])
    for z in range(-5,18,2):
        pick=(np.abs(ps[:,2]-z)<1)&(ps[:,3]<14)
        if pick.any():
            a=ps[pick];print(name,z,len(a),np.round(np.r_[np.percentile(a[:,3],[2,50,98]),a[:,:2].mean(0)],2),np.unique(ix[ids[pick]]) if name=='shirt' else '')
