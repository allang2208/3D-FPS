"""Build welded, surface-smoothed R6 weight fields; original sources are read only."""
import numpy as np
from pathlib import Path
from scipy.sparse import coo_matrix,diags
from scipy.sparse.csgraph import dijkstra
r=Path("F:/FPSGAMEData/ArtReviews/MountainObservatory/ResearchR6_20261219")
out=Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/MountainObservatory/Motion/R6")
def smooth(a,b,x):
    q=np.clip((x-a)/(b-a),0,1)
    return q*q*(3-2*q)
def build(name,file):
    d=np.load(file)
    v=d['vs'];t=d['tri'];names=d['gr'].tolist();W=d['weights'].astype(float)
    u,first,back=np.unique(v.round(3),axis=0,return_index=True,return_inverse=True)
    back=back.ravel()
    w=W[first].copy()
    x,y,z=u.T
    ax=np.abs(x)
    e=back[t[:,[0,1,2,1,2,0]].reshape(-1,2)]
    a,b=np.unique(np.sort(e,axis=1),axis=0).T
    dist=np.maximum(.05,np.linalg.norm(u[a]-u[b],axis=1))
    graph=coo_matrix((dist,(a,b)),shape=(len(u),len(u))).tocsr()
    graph=graph+graph.T
    lap=graph.copy()
    lap.data=1/np.maximum(lap.data,.25)
    lap=diags(1/np.maximum(.00001,lap.sum(axis=1).A1))@lap
    def idx(k):return names.index(k)
    def region(mask):return dijkstra(graph,indices=np.where(mask)[0],min_only=True,directed=False)
    if name=='Doctor':
        # Retain boots as a unit. The old transition assigned the back half of
        # each boot shaft to the thigh immediately above the ankle.
        limit=(z<85)&(w[:,[idx("hand_l"),idx("hand_r"),idx("lowerarm_l"),idx("lowerarm_r")]].sum(axis=1)<.12)
        belt=smooth(65,85,z)
        backpanel=smooth(3,12,y)*smooth(19,32,z)
        belt=np.maximum(belt,.21*backpanel*(1-smooth(0,18,ax)))
        belt=np.maximum(belt,w[:,idx("pelvis")]*smooth(68,81,z))
        half=5+13*backpanel
        side=smooth(-half,half,x)
        shoe=1-smooth(9.5,19.5,z)
        shin=1-smooth(36.,59.,z)
        nw=np.zeros_like(w);nw[:,idx("pelvis")]=belt
        for k,ratio in [('l',side),('r',1-side)]:
            wside=ratio*(1-belt)
            nw[:,idx("thigh_"+k)]=wside*(1-shin)
            nw[:,idx("calf_"+k)]=wside*shin*(1-shoe)
            toe=smooth(2,8,-y)*(1-smooth(1.,4.5,z))
            nw[:,idx("foot_"+k)]=wside*shoe*(1-toe)
            nw[:,idx("ball_"+k)]=wside*shoe*toe
        blend=smooth(84,73,z)*limit
        w+=blend[:,None]*(nw-w)
        diffus=smooth(9.8,16,z)*smooth(84,76,z)*limit
        passes=40
    else:
        male=name=='Male'
        # Grow the arm down the *surface* to avoid including the attached
        # wallet, belt and outer breast panels in the nearest-bone region.
        chest=region((ax<10)|((z<99)&(ax<29.5))|(z<68))
        tip=region(((ax>34)&(z>75))|((ax>22)&(z>116)&(z<134)))
        assert np.all(np.isfinite(chest+tip))
        near=(chest-tip+6.)/12
        arm=smooth(-.35,1.35,near)
        arm=np.maximum(arm,smooth(14,25,ax)*smooth(102,122,z)*smooth(150,138,z))
        arm=np.maximum(arm,smooth(14,22,ax)*smooth(104,110,z)*smooth(122,114,z)*smooth(0,6,chest-tip+4))
        arm*=smooth(146 if male else 141,136 if male else 130,z)
        alt=np.zeros_like(w)
        # Continuous shirt support instead of a hard spine/arm partition.
        knots=[(88,'pelvis'),(96,'spine_01'),(105,'spine_02'),(115,'spine_03'),(124,'spine_04'),(135,'spine_05')]
        for i,(h,key) in enumerate(knots):
            alt[:,idx(key)]=(smooth(knots[i-1][0],h,z) if i else 1)*(1 if i==len(knots)-1 else 1-smooth(h,knots[i+1][0],z))*(1-arm)
        for k,sg in [('l',1),('r',-1)]:
            ratio=arm*(sg*x>0)
            # Arc length along sleeve, with a broad elbow fan.
            s=(ax-14)*.67+((138 if male else 133)-z)*.74-.16*y
            cap=1-smooth(0,14,s)
            fore=smooth(17,35,s)
            hand=smooth(42 if male else 39,50 if male else 48,s)
            alt[:,idx("clavicle_"+k)]=ratio*cap
            alt[:,idx("upperarm_"+k)]=ratio*(1-cap)*(1-fore)
            alt[:,idx("lowerarm_"+k)]=ratio*fore*(1-hand)
            alt[:,idx("hand_"+k)]=ratio*hand
        area=smooth(6,12,ax)*smooth(152 if male else 141,142 if male else 135,z)*np.maximum(smooth(88,102,z),smooth(25,32,ax)*smooth(70,76,z))
        w+=area[:,None]*(alt-w)
        diffus=smooth(6,12,ax)*smooth(148 if male else 141,138 if male else 132,z)*np.maximum(smooth(92,108,z),smooth(25,31,ax)*smooth(78,91,z))
        passes=62
    compact=w.max(0)>1e-6
    S=w[:,compact]
    for _ in range(passes):S+=.65*diffus[:,None]*(lap@S-S)
    w[:,compact]=S
    w[w<1e-5]=0
    np.put_along_axis(w,np.argsort(w,axis=1)[:,:-6],0,axis=1)
    w/=w.sum(axis=1,keepdims=True)
    wt=w[back]
    changed=np.where(np.max(np.abs(wt-W),axis=1)>1e-5)[0]
    print(name,len(changed),len(wt))
    np.savez_compressed(out/(name+"_weights.npz"),indices=changed,w=wt[changed],names=names,original=v)
for name,prefix in [('Doctor','Rise'),('Male','A_Obs_AsstMale_R3_SurveyNotes'),('Female','A_Obs_AsstFemale_R3_ReadLedger')]:
    build(name,r/(prefix+'_rest.npz'))
