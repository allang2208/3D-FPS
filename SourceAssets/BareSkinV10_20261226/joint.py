from meshio10 import *
from sculpt import geom,unit
from hand_basis import HandSource
import hand_correctives as jc

def keys():
    src=HandSource();m=np.load(R/'Master/sculpt.npz')
    p=m['shape'];t=m['tri'];reg=np.zeros(len(p),int)
    for vi in t.T:np.maximum.at(reg,vi,m['region'])
    weights=[None]*len(p)
    for i,wi in enumerate(src.weld):weights[wi]=src.weights[i]
    sgn=np.sign((geom(p,t)*m['normal'].mean(1)).sum())
    rig=jc.Rig(p,t,weights,reg,src.bones,sgn)
    corr,report=rig.joint_keys()
    # Compensate a small fraction of the medial loss under flexion; keep the gripping arc fixed.
    for name,d in corr.items():
        if not name.startswith('JC_Wrist'):continue
        s=name[-1].lower()
        frame=rig.side_frame(s);w=frame['W']
        offset=p-w
        along=offset@frame['fd']
        side=offset-np.outer(along,frame['fd'])
        zone=np.exp(-np.square((along+.64)/1.46))*np.exp(-np.square(np.maximum(np.linalg.norm(offset,axis=1)-3.4,0)/1.22))
        d+=unit(side)*(.032*zone*(rig.side==s)*(~rig.finger))[:,None]
    np.savez_compressed(R/'Master/joints.npz',**corr)
    save(R/'Master/joints.json',report)
if __name__=='__main__':keys()
