"""V9. Smooth the cut-off band in the forearm and thumb weights. Positions, faces, UVs unchanged."""
from data import *
import scipy.sparse as sp
geo=dict(np.load(job/'geometry.npz'))
v=geo['G18_V9_co'];w=geo['G18_V9_wt'].astype(float)
f=geo['G18_V9_vi'][geo['G18_V9_tri']]
e=np.vstack([f[:,[0,1]],f[:,[1,2]],f[:,[2,0]]])
e=np.unique(np.vstack([e,e[:,::-1]]),axis=0)
dist=norm(v[e[:,0]]-v[e[:,1]])
adj=sp.csr_matrix((1/np.maximum(.035,dist),e.T),shape=(len(v),len(v)))
adj=sp.diags(1./np.maximum(.0001,adj.sum(1).A1))@adj
for s in 'rl':
    h=I('hand_'+s);thumb=I('thumb_01_'+s)
    C0=xform(v,inv(rest[h]));long=C0[:,0]*(1 if s=='l' else -1)
    d=norm(C0)
    blend=(1-smooth(4.8,8.,d))*(1-smooth(3.8,6.4,long))
    q=w.copy()
    for i in range(10):q+=.63*(adj@q-q)*blend[:,None]
    # At the carpal seam use a continuous falloff rather than hard 5% cuts.
    for j in [I('lowerarm_twist_'+k+'_'+s)for k in ['01','02']]:
        change=q[:,j]*smooth(-1.8,3.4,long)*.63*blend
        q[:,j]-=change;q[:,h]+=change
    for j in [thumb]:
        change=q[:,j]*(1-smooth(-1.3,2.,long))*.9*blend
        q[:,j]-=change;q[:,h]+=change
    w=q
idx=np.argpartition(-w,8,axis=1)[:,8:];np.put_along_axis(w,idx,0,axis=1)
w[w<.00025]=0;w/=w.sum(1)[:,None]
# Remove a raised ring in the original V9 bind mesh. Preserve UV seams, nails and topology.
fade=np.zeros(len(v))
for s in 'lr':
    C0=xform(v,inv(rest[I('hand_'+s)]))
    long=C0[:,0]*(1 if s=='l' else -1)
    fade+=smooth(-3.1,-1.4,long)*(1-smooth(3.45,5.3,long))*(1-smooth(5.25,7.2,norm(C0)))
clean=v.copy()
for i in range(24):
    clean+=.57*(adj@clean-clean)*fade[:,None]
    if i%2==1:clean-=.36*(adj@clean-clean)*fade[:,None]
offset=clean-v
v2=v+unit(offset)*np.minimum(norm(offset),.29)[:,None]
normals=np.zeros_like(v)
tr=np.cross(v2[f[:,1]]-v2[f[:,0]],v2[f[:,2]]-v2[f[:,0]])
for i in range(3):np.add.at(normals,f[:,i],tr)
vi=geo['G18_V9_vi']
geo['G18_V9_no']=unit(geo['G18_V9_no']*(1-fade[vi,None])+unit(normals)[vi]*fade[vi,None])
geo['G18_V9_co']=v2
geo['G18_V9_wt']=w.astype('f')
np.savez(job/'geometry2.npz',**geo)
