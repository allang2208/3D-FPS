"""R3. Recut the pair of game-model ornaments. Work in illustration coordinates.
Use R2 chart layouts unchanged so the other materials and assemblies remain stable."""
from pathlib import Path
import numpy as np, pickle
tool=Path(__file__).resolve().parent
wk=tool.parents[1]/'Work'/tool.name
source=Path('F:/FPSGAMEData/ArtProduction/QBZ191ArgentRound_20261217/Inputs')
pk,ch,lab,pa,groups=pickle.load((source/'uv.pkl').open('rb'))
def blade(ob):
    key=ob['label'][:4]
    base=np.load(wk/(key+'.npy')).astype(float)
    sign=-1 if key=='13.1' else 1
    # Keep the shoulder and the mating edges of the shroud. Make the
    # free end taper in both views. The profile remains mirrored.
    end=base.copy()
    curve=np.array([[176.8,21.52,10.23],[207.62,2.75,24.84],[209.1,25.73,15.00],
                    [263.19,10.78,28.66],[236.72,29.03,20.87],[296.14,27.31,29.45],
                    [296.7,36.10,14.72],[317.34,35.89,12.68],
                    [324.15,27.04,26.30],[330.15,32.40,20.27]])
    curve[:,1]=306.22+curve[:,1]*sign
    end[:10]=curve;end[10:]=curve*[1,1,-1]
    p=ob['p']
    n=640
    ids=np.linalg.norm(p[:n,None,:]-base[None,:,:],axis=2).argmin(axis=1)
    # Draw the edge lands in without erasing the narrow light-catcher.
    r=np.tile([.59,.67,.75,.76,.78,.81,.83,.85,.82,.79],2)[ids,None]
    p[:n]=end[ids]+(p[:n]-base[ids])*r
    # The two fine diagonal inlays follow the new face ridge.
    for side,off in [(1,0),(-1,10)]:
        ii=np.flatnonzero((np.arange(len(p))>=n)&(side*p[:,2]>0))
        a,b=base[off+3],base[off+4]
        v=b-a
        t=np.clip((p[ii]-a)@v/(v@v),0,1)[:,None]
        p[ii]=end[off+3]*(1-t)+end[off+4]*t+(p[ii]-a-t*v)*.84
    # Avoid isolated flashes at the triangulation on the upper plane.
    if sign<0:
        faces=ob['f'];idx=faces.max(1)<n
        tri=np.sort(ids[faces[idx]]%10,axis=1)
        mark=np.flatnonzero(idx)[(tri==[2,3,4]).all(1)]
        ob['mat'][mark]=list(pa).index('silver')
for o in pk:
    tag=o['label'].split()[0];p=o['p']
    if tag in ('13.1','13.2'):
        blade(o)
    if tag=='13.0':
        x=p[:,0].copy()
        p[:,0]+=np.clip((242-x)/39.,0.,1.)*3.0
        p[:,1]=306.22+(p[:,1]-306.22)*np.interp(x,[190,235,268,296],[.89,.9,.93,1.])
        p[:,2]*=np.interp(x,[190,216,258],[.941,.966,1.])
    if tag=='11.1':
        # Pull just the front of the first elbow to a crisper V. Keep the
        # rear boundary, amber channel and all following segments as in R2.
        y=np.abs(p[:,1]-305.95)
        lead=np.interp(y,[0,4.5,8.7,15,25,32],[275.,276.45,280.,286.7,298.65,308.4])
        a=np.clip((p[:,0]-lead)/24.2,0.,1.)
        wt=(1.-a*a*(3.-2.*a))*np.clip(1.-y/20.,0.,1.)**2
        p[:,0]-=4.35*wt
        p[:,2]*=1.-.031*wt
    if tag in ('13.0','13.1','13.2','11.1'): print(o['label'],p.shape)
with open(wk/'uv.pkl','wb') as f:pickle.dump((pk,ch,lab,pa,groups),f,protocol=4)
with open(wk/'model.pkl','wb') as f:pickle.dump(([{k:v for k,v in ob.items() if k!='packed'} for ob in pk],ch,lab,pa,groups),f,protocol=4)
