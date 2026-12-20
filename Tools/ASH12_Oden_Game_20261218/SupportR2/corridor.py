"""Check that the uncurled hand can pass the attachment sideways."""
from peel import *
def readpeel(v,grip):
    tag=v+'_'+grip
    p=W/('open_'+tag+'.json')
    if not p.exists():p=W/('peel_'+tag+'.json')
    return np.array(json.loads(p.read_text())['x'])
def opened(base,x):
    z=x.copy(); r=R.from_rotvec(np.radians(z[3:6])).as_matrix()
    o=base[H,:3,3]*.48+base[m.bidx['middle_01_l'],:3,3]*.52
    z[:3]+=(r-np.eye(3))@(o-base[H,:3,3])
    return change(base,z)
def solve(tag):
    v,grip=tag.split('_',1)
    base=change(refpose(v,grip),np.array(json.loads((W/'fits.json').read_text())[tag]['x']))
    hand=opened(base,readpeel(v,grip))
    p=np.vstack([skin_data(k)[2](hand) for k in ['skin','gloves']])
    p=p[np.unique(np.round(p/.18),axis=0,return_index=True)[1]]
    t=triangles(v,grip)
    low=np.array([-10.,16.,-29.]);step=.13
    occ=np.zeros((132,215,210),bool)
    raster(np.ascontiguousarray((t-low)/step),occ)
    occ=np.maximum.accumulate(occ,axis=0)&np.maximum.accumulate(occ[::-1],axis=0)[::-1]
    field=distance_transform_edt(~occ)-distance_transform_edt(occ)
    def score(q):
        y,z=q
        pp=p[:,None,:]+np.arange(.15,9.,.25)[None,:,None]*np.array([-1.,y,z])
        c=map_coordinates(field,((pp.reshape(-1,3)-low)/step).T,order=1,mode='nearest')
        return float((c.min()-.5)*step)
    prefs=[(0.,-.15),(0.,0.),(0.,-.4),(0.,.12),(.16,-.15),(-.16,-.15),(.3,-.25),(-.3,-.25),(0.,-.7),(-.6,0.),(.6,0.)]
    scores=[score(x) for x in prefs]
    print(tag,hand[H,:3,3].round(1),np.round(scores,2),flush=True)
if __name__=='__main__':
    with concurrent.futures.ProcessPoolExecutor(max_workers=3) as pool:
        for future in [pool.submit(solve,k) for k in (sys.argv[1:] or [v+'_'+f for v in variants for f in families])]:future.result()
