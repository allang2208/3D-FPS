"""S12K art-only R3. Keep UVs and the original grips' finger contact areas."""
from core import *
def split(key):
    p,t,m=data(key)
    parts=island(p,t)
    low=np.full((parts.max()+1,3),np.inf)
    high=-low
    np.minimum.at(low,parts,p[t].min(1)); np.maximum.at(high,parts,p[t].max(1))
    if key in tags:
        fam=key[:2];side=1 if key[-1]=='1' else -1
        # Identify by the installed islands rather than splitting triangles at the clamp edge.
        inner=(low[:,0]-.8) if side==1 else (.8-high[:,0])
        outer=(high[:,0]-.8) if side==1 else (.8-low[:,0])
        sel=(low[:,1]>319)&(high[:,1]<378)&(outer<{'RL':24.05,'BL':22.10,'FL':24.95}[fam])
        drop=sel[parts]
        # Shift each instrument case and both optical sockets as a rigid group.
        # Place the new foot towards the rear of the case, retaining the old optical axis.
        shift=np.array([side*{'RL':3.20,'BL':5.06,'FL':3.00}[fam],{'RL':54.,'BL':53.,'FL':74.}[fam],0.])
        (shift*.1).astype('<f4').tofile(src/(key+'.shift'))
        p+=shift
    else:
        # Remove original flat adapter, not the boot or the finger grips.
        if key=='angled':sel=(low[:,2]>6.8)&(m[np.unique(parts,return_index=True)[1]]==1)
        elif key=='prism':sel=low[:,2]>6.8
        elif key=='tactical_vertical':sel=(low[:,2]>12.5)|(low[:,2]>6.8)&(high[:,1]-low[:,1]>63)
        else:sel=(low[:,2]>5.6)
        drop=sel[parts]
        shift=np.zeros(3)
        # Only the top casting needs reshaping. All lower vertices, the grip's
        # mount and the animated left-hand transform stay in source space.
        ids=np.unique(t[~drop])
        upper={'angled':7.51,'vertical':8.07,'canted':8.07,'prism':8.31,'tactical_vertical':8.51}[key]
        height=p[ids,2].max()
        if height>upper:
            start={'vertical':4.75,'canted':3.5,'prism':1.15,'tactical_vertical':2.0}[key]
            p[ids,2]-=(height-upper)*np.clip((p[ids,2]-start)/(height-start),0,1)
        (p*.1).astype('<f4').tofile(src/(key+'.xyz'))
    if not drop.any() or not (~drop).any():raise RuntimeError('Incompatible donor '+key)
    np.flatnonzero(drop).astype('<i4').tofile(src/(key+'.drop'))
    np.savez_compressed(tmp/(key+'_shell.npz'),v=p,f=t[~drop])
    out=dict(total=len(t),removed=int(drop.sum()),shift=shift.tolist(),removed_islands=int(sel.sum()))
    print(key,out)
    return out
if __name__=='__main__':
    src.mkdir(parents=True,exist_ok=True)
    save(src/'parts.json',{k:split(k)for k in tags+grips})
