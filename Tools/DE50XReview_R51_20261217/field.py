from core import *
@njit(cache=True)
def volume(points,faces,grid):
    nx,ny,nz=grid.shape
    for t in faces:
        ax,ay,az=points[t[0]]
        bx,by,bz=points[t[1]]
        cx,cy,cz=points[t[2]]
        det=(by-ay)*(cz-az)-(bz-az)*(cy-ay)
        if abs(det)<1.e-10:continue
        for j in range(max(0,int(np.ceil(min(ay,by,cy)))),min(ny,int(max(ay,by,cy))+1)):
            for k in range(max(0,int(np.ceil(min(az,bz,cz)))),min(nz,int(max(az,bz,cz))+1)):
                a=((j-ay)*(cz-az)-(k-az)*(cy-ay))/det
                b=((by-ay)*(k-az)-(bz-az)*(j-ay))/det
                if min(a,b)>=0 and a+b<=1:
                    i=int(np.ceil(ax+(bx-ax)*a+(cx-ax)*b))
                    if i<nx:grid[max(i,0),j,k]+=1 if det<0 else -1
def build(key):
    m=np.load(w/(key+'.npz'))
    points=m['co'].astype('d')
    tris=m['vi'][m['tri']]
    scale=.051 if key=='Display' else .043
    o=points.min(0)-.62;size=np.ceil((points.max(0)-o+.62)/scale).astype('i')
    cells=np.zeros(tuple(size),np.int16)
    volume((points-o)/scale,tris,cells)
    mask=cells.cumsum(axis=0,dtype=np.int16)>0
    print(key,size,mask.sum(),mask[-1].sum(),flush=True)
    d=edt(~mask).astype('f')-edt(mask).astype('f')
    d=(d-.5*np.sign(d))*scale
    np.savez(w/(key+'_grid.npz'),sdf=gaussian_filter(d,.82),origin=o,step=scale)
if __name__=='__main__':
    for key in ['Old','Accent','Crown','Display']:build(key)
