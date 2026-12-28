import numpy as np
def correct(hand,role,bone,tr,frame):
    if not role.startswith('reload'):return tr
    p=np.array([0.,-45.25,-104.2]);delta=tr[:3,:3]@p+tr[:3,3]-p
    at=-delta[2]
    if np.linalg.norm(tr[:3,0])<.5 or at>205:return tr
    def s(q):
        v=np.clip(q,0,1)
        return v*v*(3.-2.*v)
    full=1.
    if hand=='solo':
        # Keep the off-axis magazine carried by the support hand on its source track.
        if bone=='DE_MagazineB':
            if role=='reload_empty':return tr
            full=s((frame-50)/9)
        elif role=='reload':
            full=1-s((frame-44)/5)
        else:
            full=1-s((frame-16)/4)+s((frame-48)/7)
    if full<=0:return tr
    distance=max(0,at)
    if hand!='solo':
        distance=np.linalg.norm(delta)
    blend=full*(1.-s((distance-138.)/32.))
    if blend<=0:return tr
    guide=np.eye(4);guide[:3,3]=[0.,-distance*.22,-distance]
    result=tr*(1-blend)+guide*blend
    if blend<1:
        u,_,vt=np.linalg.svd(result[:3,:3]);result[:3,:3]=u@vt
        result[:3,3]=(delta*(1.-blend)+guide[:3,3]*blend)+p-result[:3,:3]@p
    return result
