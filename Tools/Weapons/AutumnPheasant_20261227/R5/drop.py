"""Local art-space teardrop: one continuous crown and a flush gold strand. No change to joint poses."""
from paths import *
import numpy as np
import pickle
from scipy.interpolate import CubicSpline

# Squared radii have finite first derivatives at a true round pole.
samples=np.array([
    [627.54, 0., 79.08, 0.],
    [628.68,2.61,78.88,1.89],
    [630.68,3.66,78.63,2.58],
    [633.40,3.86,78.40,2.88],
    [638.40,3.66,78.08,2.68],
    [644.00,3.55,77.47,2.25],
    [650.50,3.98,76.57,1.96],
    [656.30,4.94,75.86,1.95],
    [662.05,6.14,75.65,2.31],
    [667.50,7.08,75.94,2.90],
    [670.85,7.38,76.56,3.22],
    [673.50,7.02,77.15,3.26],
    [676.00,5.69,77.64,2.82],
    [677.60,3.79,77.93,1.90],
    [678.55,0.,78.09,0.]])
curve=CubicSpline(samples[:,0],np.stack([samples[:,1]**2,samples[:,2],samples[:,3]**2],1),
        bc_type=((1,[7.1,-.19,4.5]),(1,[-15.8,.15,-4.6])))
def shell(x):
    a,z,b=curve(x).T
    return np.sqrt(np.maximum(0.,a)),z,np.sqrt(np.maximum(0.,b))

def shape(level,trim,base):
    # End-clustered stations make both noses tangential without a cut-off cap.
    steps,n=([(46,12),(28,8),(18,6)] if trim else [(62,28),(38,16),(24,12)])[level]
    u=(1-np.cos(np.linspace(0,np.pi,steps+1)))*.5
    limits=(630.34,675.48) if trim else (samples[0,0],samples[-1,0])
    x=limits[0]+(limits[1]-limits[0])*u
    w,z,h=shell(x)
    if trim:
        # A fine inlaid line following the *actual* crown, rounded and tapered at each end.
        crown=z+h
        w=(.485+.16*u+.21*np.exp(-((u-.87)/.17)**2))*np.sqrt(np.clip(1-(2*u-1)**12,0.,1.))
        h=.20*np.sqrt(np.clip(1-(2*u-1)**12,0.,1.))
        z=crown-.060
    angle=np.arange(n)*np.pi*2/n
    yy=w[:,None]*np.sin(angle)
    zz=z[:,None]+h[:,None]*np.cos(angle)*(1.+(.0 if trim else .16)*np.sin(angle)**2)
    grid=np.stack([np.broadcast_to(x[:,None],yy.shape),yy,zz],2)
    v=np.vstack([grid[0,0],grid[1:-1].reshape(-1,3),grid[-1,0]])
    # Reuse the two long UV0 rectangles from the R4 material. The only seam is underneath.
    island=base['uv'][base['chart']==0].reshape(-1,2)
    lo,hi=island.min(0),island.max(0)
    strip=np.r_[0,np.cumsum(np.linalg.norm(np.diff(grid,axis=0),axis=-1).mean(1))]
    strip/=strip[-1]
    def index(i,j):
        if i==0:return 0
        if i==steps:return len(v)-1
        return 1+(i-1)*n+(j+n//2)%n
    def uv(i,j):
        t=strip[i];q=j/n
        q=.5+(q-.5)*(.36+.64*min(1.,np.sqrt(w[i]/(.54 if trim else 4.7))))
        return lo+(hi-lo)*np.array([q,1-t] if trim else [t,q])
    faces=[];mapping=[]
    def polygon(*ab):
        faces.append([index(i,int(j)) for i,j in ab]);mapping.append([uv(i,j) for i,j in ab])
    for i in range(steps):
        for j in range(n):
            if i==0:polygon((0,j+.5),(1,j),(1,j+1))
            elif i==steps-1:polygon((i,j),(steps,j+.5),(i,j+1))
            else:
                polygon((i,j),(i+1,j),(i+1,j+1))
                polygon((i,j),(i+1,j+1),(i,j+1))
    return dict(v=v,f=np.array(faces,dtype=np.int32),uv=np.asarray(mapping),mat=base['mat'],
                sheet=1,name=base['name'],bone=base['bone'])
def build():
    with (BASE/'R4/seated.pkl').open('rb') as stream:source=pickle.load(stream)
    donor=[p for p in source if p['name'].startswith('17 ')]
    models=[[shape(lod,i==1,p) for i,p in enumerate(donor)] for lod in (0,1,2)]
    with (WORK/'drop.pkl').open('wb') as f:pickle.dump(models,f,protocol=4)
    current=[p for p in source if not p['name'].startswith('17 ')]+models[0]
    with (WORK/'seated.pkl').open('wb') as f:pickle.dump(current,f,protocol=4)
    spec=dict(base='AutumnPheasant R4',animation='Motion_R2',joint='j_breakaction',
              unchanged='j_safety',shape='smooth narrow head, expanding round tail, tapered gold crest',
              parts=[p['name'] for p in donor],triangles_by_level=[sum(len(p['f']) for p in lod) for lod in models])
    (MASTER/'Drop.json').write_text(json.dumps(spec,ensure_ascii=False,indent=2),encoding='utf8')
    print(spec)
if __name__=='__main__':build()
