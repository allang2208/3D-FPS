"""Fit the fixed lower straps to the actual cuirass rather than changing cargo or WPO weights."""
from contact27 import *
from surface import *
from fit_scan import *
from trace import refs
from scipy.ndimage import gaussian_filter1d
from scipy.spatial import cKDTree
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from binding import aliases
cs=contact_map('After')
phase=['rest','Rifle.Idle','Crouch.Idle']
def headroom(field,p,sex):
    rr=np.linalg.norm(p[:,:2],axis=1)
    radial=sample(field['radial'],p)
    return np.where(radial>2.,rr-radial,np.nan)
def bone(v,sex,bone,pose,frame='spine'):
    if pose=='rest':return v
    d,waist,sp=poses(sex,pose)
    return transform(v,np.linalg.inv(sp if frame=='spine'else waist)@d[bone])
def lower(v,m,sex):
    # Keep fixed waist and belt buckle on one frame. Taper only at side attachments.
    return smooth((v[:,2]-90.)/5.)*smooth((116.-v[:,2])/6.)*smooth((v[:,1]+9.)/9.)*(1.-smooth(m/.72))
def assess(sex,g,item):
    ref=cs[sex,item,g['pieces'][1]]['harness']
    p,a,b=dressed(ref,sex,'rest','spine');m=red(ref)
    lower_part=lower(p,m,sex)
    fixed=(m<.08)&(lower_part>.05)
    v,a,_=dressed(ref,sex,'Crouch.Idle','spine')
    e=fields('Before',sex,g,'Crouch.Idle')
    for joint in ['spine_02','spine_03','spine_04']:
        delta=bone(p,sex,joint,phase[-1])-v
        lo=[]
        for t in (0.,.35,.55,.75,1.):
            gap=headroom(e,v+delta*t*lower_part[:,None],sex)[fixed]
            lo.append([int((gap<-.2).sum()),round(float(np.nanpercentile(gap,5)),2),round(float(np.nanmedian(gap)),2),round(float(np.nanpercentile(gap,95)),2)])
        print(sex[0],g['id'],joint,lo)
if __name__=='__main__':
    for sex in rigs:
        for i in [1,5,3,6]:assess(sex,sets[i],bags[4])
