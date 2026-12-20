"""Fit a single OT bare-hand Oden contact to the factory fore-end and to the union of six R3 hulls."""
import os,sys,json
from pathlib import Path
out,work,batch=map(Path,sys.argv[1:4])
root=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(root/'Tools/ASH12_Oden_Game_20261218/SupportR2'))
sys.dont_write_bytecode=True
from skin import *
from corridor import opened,readpeel
from support_fit import raster
from scipy.ndimage import gaussian_filter,distance_transform_edt,binary_closing,map_coordinates
from scipy.optimize import least_squares

ot=refpose('OT','base')
x0=np.array(json.loads((W/'live_OT_base.json').read_text())['x'])
held0=change(ot,x0)
def world_space(p):return p*[-10.,10.,10.]+[0,-295,82.5]
def shell_rail(p):return (p-[0.,-295.,82.5])*[-.1,.1,.1]
lower=np.array([-8.7,9.5,-21.75]);step=.075
def field():
    cache=work/'clearance.npz'
    if not cache.is_file():
        T=triangles('OT','base')
        dim=(233,421,231)
        occ=np.zeros(dim,bool)
        for part in ['guard','devices']:
            if part=='devices':
                occ[:]=False
                allfaces=[]
                for s in ['main','other']:
                    for k in ['RL','BL','FL']:
                        a=np.load(root/f'Work/ASH12TacticalReview_20261219/factory_{s}_{k}.npz')
                        allfaces.append(shell_rail(a['p'])[a['f']])
                T=np.vstack(allfaces)
            keep=np.all((T.max(1)>lower)&(T.min(1)<lower+np.array(dim)*step),axis=1)
            raster(np.ascontiguousarray((T[keep]-lower)/step),occ)
            solid=np.maximum.accumulate(occ,axis=0)&np.maximum.accumulate(occ[::-1],axis=0)[::-1]
            solid=binary_closing(solid,iterations=2)
            val=distance_transform_edt(~solid)-distance_transform_edt(solid)
            dst=gaussian_filter(((val-.5*np.sign(val))*step).astype('f'),.61)
            if part=='guard':host=dst
            else:both=dst
            print(part,len(T),flush=True)
        np.savez(cache,host=host,all=both)
    A=np.load(cache)
    return A['host'],A['all']
def sample(a,p):
    return map_coordinates(a,((p-lower)/step).T,order=1,mode='nearest',output=np.float64)
def terms(kind):
    p,wt,b,faces,_=meshdata(kind);L=m.mat(R_CONV_T)@F_FLIP@m.inv(b)
    ids=np.flatnonzero(wt[:,[H]+F].sum(1)>.45)
    q=wt[ids,:27];q=q/q.sum(1,keepdims=True).clip(min=1.e-8)
    A=(q[:,:,None]*np.column_stack((p[ids],np.ones(len(ids))))[:,None,:]).reshape(len(q),-1)
    f=np.full(len(p),-1);f[ids]=np.arange(len(ids));t=f[faces];t=t[(t>=0).all(1)]
    return A,L[:27],t,q.argmax(1)
def skinv(M,L,pose):return M@((pose[:27]@L)[:,:3].transpose(0,2,1).reshape(-1,3))
def generate(x,label):
    pose=change(ot,x)
    np.savez(work/(label+'_pose.npz'),p=pose)
    for k in ['skin','gloves']:
        a,l,f,g=terms(k);p=skinv(a,l,pose)
        np.savez(work/(label+'_'+k+'.npz'),p=world_space(p),f=f)
    (work/(label+'.json')).write_text(json.dumps(dict(x=x.tolist()),indent=2))
def fit():
    host,allmesh=field();blocks=[]
    for k in ('skin','gloves'):
        a,l,t,g=terms(k)
        points=skinv(a,l,held0);vid=np.unique(np.round(points/.206),axis=0,return_index=True)[1]
        blocks.append((a[vid],l,g[vid]))
    regions=[]
    g=blocks[0][-1]
    for finger in FINGERS:
        for j in ('02','03'):
            regions.append(np.where(g==m.bidx[finger+'_'+j+'_l'])[0])
    regions.append(np.where(np.isin(g,[H]+[m.bidx[d+'_metacarpal_l'] for d in FINGERS[1:]]))[0])
    denom=np.r_[[1.45,3.,1.6,14.,10.,15.],[24.,20.,18.,15.],[23.,23.,20.,12.]*4]
    def cost(x):
        pose=change(ot,x)
        pp=[skinv(a,l,pose) for a,l,g in blocks]
        pt=np.vstack(pp)
        d=sample(allmesh,pt)
        g=sample(host,pt)
        surf=g[:len(pp[0])]
        scores=np.array([np.sort(surf[ids])[:5].mean() for ids in regions])
        return np.r_[np.minimum(d-.245,0.),np.minimum(g-.074,0.)*1.5,
            np.maximum(scores-.081,0.)*[1.,1.4,.6,1.1,1.,1.2,1.,1.2,.9,1.,1.8],
            (x-x0)/denom*.117]
    generate(x0,'old')
    for j,(dy,dz) in enumerate([(-4.9,-.43),(-3.3,-1.17),(-6.1,-.2)]):
        seed=work/('held'+str(j)+'.json')
        if seed.exists():shift=np.array(json.loads(seed.read_text())['x'])
        else:shift=x0.copy();shift[1]+=dy;shift[2]+=dz
        lim=denom*1.02;lim[1]=7.15
        res=least_squares(cost,shift,diff_step=.00025,ftol=.00012,xtol=.0001,max_nfev=70,bounds=(x0-lim,x0+lim))
        print('solution',j,res.cost,res.x.round(3),flush=True)
        generate(res.x,'tight'+str(j))
if __name__=='__main__':fit()
