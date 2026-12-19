from transfer import *
from contacts6 import prep,filter_surface,weight
from collision import solve
from scipy.ndimage import gaussian_filter1d
R6=np.load(work.parent/prev.name/'R6.npz')
anchor=R6['p'][0]
actor=R6['m'][0,0]
refLocal=xform(anchor,inv(actor))
ALPHA=.80
def contract(b,m,g,alpha):
    # One static, target-specific adjustment in the object's coordinate frame.
    # Move the elbow, twists and wrist inward as a chain. Keep the contact pads planted.
    weights={'clavicle_l':.05,'upperarm_l':.14,'upperarm_twist_01_l':.26,'upperarm_twist_02_l':.48,'lowerarm_l':.84,'lowerarm_twist_02_l':.98,'lowerarm_twist_01_l':1.,'hand_l':.83,
             'index_metacarpal_l':.37,'middle_metacarpal_l':.33,'ring_metacarpal_l':.32,'pinky_metacarpal_l':.23,'thumb_01_l':.155,'thumb_02_l':.055}
    amt=g[:,0]*alpha
    shift=mv(m[:,0,:3,:3],np.array([2.65,-.82,-.35]))*amt[:,None]
    for n,k in weights.items():b[:,index[n],:3,3]+=shift*k
    return b
def matrices(clip,times,alpha):
    b,m,desc,grip=get_clip(clip,times)
    return contract(b,m,grip,alpha),m,desc,grip
def candidates():
    c=Clip('idle')
    opts=[0,.62,.8,1.,1.18,1.32]
    b,m,desc,grip=get_clip(c,np.zeros(len(opts)))
    raw=deform(b)
    b=contract(b,m,grip,np.array(opts))
    posed=deform(b)
    d=posed-raw
    shapes=xform(refLocal,m[:,0])+d
    np.savez(work/'candidates.npz',p=shapes.astype('f'),m=m,bones=b,amounts=opts)
    print('candidates',opts)
if __name__=='__main__':candidates()
