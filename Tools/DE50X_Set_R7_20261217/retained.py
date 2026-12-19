"""Keep R6 reload, with the tightened guide only near the existing two-hand supporting contact."""
from calibrate import *
folder=work/'reload'
folder.mkdir(exist_ok=True)
p=R6['p'];b=R6['bones'];m=R6['m']
relative=inv(m[:,0])@b[:,index['hand_l']]
d=norm(relative[:,:3,3]-relative[0,:3,3])
phi=Rotation.from_matrix(relative[:,:3,:3]@relative[0,:3,:3].T).magnitude()
weight=1.-smooth(.12,5.8,d+4.*phi)
v0=deform(b)
g=np.column_stack((weight,weight*0))
b=contract(b,m,g,ALPHA)
v1=deform(b)
delta=v1-v0
local=xform(p,inv(m[:,0]))
X,Y,Z=local.transpose(2,0,1)
atten=smooth(-7.55,-3.75,X)*smooth(28,32.,Y)*smooth(43.,36.,Y)*smooth(0.,1.,weight[:,None])
p+=delta*(1.-.78*atten[:,:,None])
np.savez(work/'reload.npz',p=p,m=m,bones=b,contact=g)
print('Retained',len(p),'support envelope',np.flatnonzero(weight>.001).tolist())
