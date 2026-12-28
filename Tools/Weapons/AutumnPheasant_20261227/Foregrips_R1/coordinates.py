"""Rest and motion transform helpers in the existing UE component frame."""
from apg import *
import numpy as np
from scipy.spatial.transform import Rotation
doc=read(AP/'Game_R1/Source/skeleton.json')
names=doc['all_bones'];ref=doc['bones']
P=[names.index(ref[k]['parent']) if ref[k]['parent'] in names else -1 for k in names]
def mat(t):
    p,q,s=t
    m=np.eye(4);m[:3,3]=p;m[:3,:3]=Rotation.from_quat(q).as_matrix()*np.array(s);return m
def bind(b):return mat([b['g_pos'],b['g_rot'],b['g_scl']])
def scale_free(m):
    a=m.copy()
    a[:3,:3]/=np.linalg.norm(a[:3,:3],axis=0)
    return a
def frame(key):
    pack=np.load(WORK.parent/'Game_R1'/'Tracks'/(key+'.npz'))
    p=pack['pos'];q=pack['rot'];s=pack['scl']
    l=np.zeros(p.shape[:-1]+(4,4))
    l[:,:,:3,:3]=Rotation.from_quat(q.reshape(-1,4)).as_matrix().reshape(l.shape[:2]+(3,3))*s[:,:,None,:]
    l[:,:,:3,3]=p;l[:,:,3,3]=1
    for i,k in enumerate(P):
        if k>=0:l[:,i]=l[:,k]@l[:,i]
    return l
if __name__=='__main__':
    j=names.index('tag_guard_attach')
    for key in ['idle','aim_idle','fire','double','reload','reload_empty','reload_fast','reload_empty_fast','inspect','super_sprint_loop','super_sprint_in','super_sprint_out','melee_hit_01']:
        pose=frame(key)
        def rel(which):return (bind(ref['tag_guard_attach'])@np.linalg.inv(pose[:,j])@pose[:,names.index(which)])[:,:3,3]
        palm=rel('hand_l')
        if key=='idle':
            start=palm[0]
            for bone in ('hand_l','middle_01_l','index_01_l','pinky_01_l','thumb_02_l','lowerarm_l','upperarm_l'):
                print(bone,rel(bone)[0].round(2))
        dist=np.linalg.norm(palm-start,axis=1)
        print(key,len(pose),dist[::max(1,len(dist)//12)].round(1).tolist(),round(dist[-1],1))
