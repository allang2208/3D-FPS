from solve import *
from samplemesh import mesh
import numpy as np
params=[({},{}),({'dy':.19,'dz':.77,'curl':.29,'tip':.17,'drop':.146},{'pad':.35,'stem':.12,'ratio':1.,'rootmix':.05}),({'dy':.242,'dz':.71,'curl':.26,'tip':.184,'drop':.164},{'pad':.15,'rootmix':.13,'bias':(.14,.05,-.07),'ratio':1.}),({'dy':.23,'dz':.83,'curl':.19,'tip':.17,'drop':.209},{'pad':.66,'roll':12.,'rootmix':.34,'bias':(.05,0,.04)})]

for num,(tr,th) in enumerate(params):
 k='inspect'
 b=corrected(k,tr,th)
 d=np.arange(86,199,5)
 sample=deform(inv(b['actors'][d,0].astype('d'))[:,None]@b['bones'][d].astype('d'))
 np.savez(work/f'x{num}.npz',p=sample)
