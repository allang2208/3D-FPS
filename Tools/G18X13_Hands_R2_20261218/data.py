from pathlib import Path
import os,sys
tool=Path(__file__).resolve().parent;root=tool.parents[1]
job=root/'Work'/tool.name
sys.path[:0]=[str(tool.parent/'G18X13_20261218'),str(tool.parent/'DE50XCompare_R52_20261217'),str(job.parent/'DE50XReview_R51_20261217'/'py')]
from solve import *
from scipy.spatial.transform import Rotation as R
from scipy.ndimage import gaussian_filter1d as blur
from scipy.spatial import cKDTree
def load_pose(fn):
    with np.load(fn) as d:ch=d['channels'].astype('d');sc=d['scales'].astype('d')
    y=bind@mat(mats(ch[:,:,[4,5,6,3]]),ch[:,:,:3]*100)
    for j,k in enumerate(J):
        if k>=0:y[:,j]=y[:,k]@y[:,j]
    return y,sc
def native_track(key,n):
    row=json.loads((work/'timing.json').read_text())[key]
    c=clip(row['key'],row['slot']==1 and not row['key'].endswith('_loop'),110 in row['overlays'] and row['key']!='fire_last' and not row['key'].startswith('inspect_empty'))
    return c.sample(np.linspace(0,c.duration,n))
def joint_stats(p):
    loc=rel(p);result={}
    for s in 'lr':
        for finger in digits:
            for f in [1,2,3]:
                n=finger+'_0'+str(f)+'_'+s;j=I(n)
                dr=R.from_matrix(rot(loc[:,j])@rot(bind[j]).T)
                rv=dr.as_rotvec(degrees=True)
                step=R.from_matrix(rot(loc[1:,j])@rot(loc[:-1,j]).swapaxes(1,2)).magnitude()*180/np.pi
                result[n]=(rv,step)
    return result
if __name__=='__main__':
    import reader,hashlib
    md=reader.get(sdata['source'])
    if hashlib.sha256(md).hexdigest()!=sdata['sha256']:raise ValueError('changed source mdl')
    print(sdata['source'],sdata['sha256'])
    for key in ['reload','reload_empty','reload_xmaglrg','reload_empty_drum','inspect','equip_charge']:
        p,_=load_pose(work/'Single'/(key+'.npz'))
        stats=joint_stats(p)
        print(key,[(n,int(a.max()),int(np.argmax(a)))for n,a in sorted([(n,v[1])for n,v in stats.items()],key=lambda x:-x[1].max())[:5]])
        if key=='reload':
            for n,(rv,step) in stats.items():
                if n.endswith('l'):print(n,rv.min(0).round().astype(int),rv.max(0).round().astype(int))
