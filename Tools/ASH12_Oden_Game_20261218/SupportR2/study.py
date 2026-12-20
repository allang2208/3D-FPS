"""Read matching UE key samples and project V9 rest data into camera/rail space."""
import sys,os,json
from pathlib import Path
os.environ['OPENBLAS_NUM_THREADS']='1'
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from common import *
W=OUT/'SupportR2'
variants=['OT','EX','RL']
families=['base','angled','vertical','tactical_vertical','canted','prism']
def rig(v,k):
    names,ix,par,L,G,_=load_skel_ref(v)
    z=np.load(OUT/'Tracks'/v/(k+'.npz'))
    a=m.mat(m.mats(z['rot']),z['pos'])
    a[:,:,:3,:3]*=z['scl'][:,:,None,:]
    for i,p in enumerate(par):
        if p>=0:a[:,i]=a[:,p]@a[:,i]
    a[:,:,:3,:3]/=100.
    return a,ix
def rail(g,idx):
    rear=g[:,idx['WPN_RearSight']]
    fwd=m.unit(g[:,idx['WPN_FrontSight'],:3,3]-rear[:,:3,3])
    right=m.unit(np.cross(rear[:,:3,2],fwd))
    up=m.unit(np.cross(fwd,right))
    return m.mat(np.stack([right,fwd,up],axis=2),rear[:,:3,3])
def in_rail(g,ix):
    pose=np.linalg.inv(rail(g,ix))[:,None]@g[:,[ix[n] for n in m.bones]]@F_FLIP
    pose[:,:,:3,:3]=pose[:,:,:3,:3]@R_CONV
    return pose
def refpose(v,key):
    pose,ix=rig(v,'idle' if key=='base' else 'ref_'+key.replace('tactical_',''))
    return in_rail(pose[:1],ix)[0]
def triangles(v,key):
    if v=='OT':
        desc=json.loads((m.WORK/'mesh.json').read_text('utf8'))
        a=np.load(m.WORK/'body.npz')
        t=np.vstack([a[str(i)][:,:3] for i,(v2,n,b,ma,cap) in enumerate(desc) if v2==v and b=='WPN_root']).reshape(-1,3,3)
        t=t[(t[:,:,1].max(1)>15)&(t[:,:,1].min(1)<47)&(t[:,:,2].min(1)<-4.)]
    else:t=np.load(W/(v+'_'+key.replace('tactical_','')+'.npy'))
    return np.vstack([t,np.load(W/(key+'.npy'))]) if key!='base' else t
def boundaries():
    edges=np.sort(np.vstack([m.faces[:,(0,1)],m.faces[:,(1,2)],m.faces[:,(0,2)]]),axis=1)
    e,c=np.unique(edges,axis=0,return_counts=True)
    ids=np.unique(e[c==1])
    return ids[m.wts[ids,m.bidx['clavicle_l']]>.001]
if __name__=='__main__':
    for fam in families:
        pose=refpose('OT',fam)
        print(fam,'wrist',pose[H,:3,3].round(2),'pads',[(k,pose[m.bidx[k+'_03_l'],:3,3].round(1).tolist())for k in FINGERS])
