"""One normalized cosmetic mesh for both magazine bones. UV and finish remain attached to the new profile."""
from transfer import *
from contacts6 import grids
from scipy.ndimage import distance_transform_edt,gaussian_filter
from field import volume
def update():
    mesh=np.load(old/'Shell.npz')
    v=mesh['co'].astype(float)
    x,y,z=v.T
    body=z>.37
    rise=np.clip((z-.37)/8.48,0.,1.)
    z2=z+2.71*rise
    # Preserve the slanted floorplate, extend the straight walls and recalibrate the top taper.
    x2=x*np.where(body,.968,1.023)
    y2=y*np.where(body,1.065,1.017)-.74-.027*np.maximum(0.,z2)
    pts=np.stack([x2,y2,z2],axis=1)
    f=mesh['indices']
    tri=pts[f]
    face=unit(np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0]))
    links=[[] for _ in pts]
    for j,row in enumerate(f):
        for i in row:links[i].append(j)
    normals=[]
    for j,row in enumerate(f):
        for i in row:
            nearby=face[links[i]]
            normals.append(unit(nearby[nearby@face[j]>.83].sum(0)))
    data=dict(mesh);data.update(co=pts.astype('f'),norm=np.array(normals,'f'))
    np.savez(work/'Shell.npz',**data)
    o=pts.min(0)-.52;step=.036
    cells=np.zeros(np.ceil((pts.max(0)+.54-o)/step).astype(int),np.int16)
    volume((pts-o)/step,f,cells)
    mask=cells.cumsum(axis=0,dtype=np.int16)>0
    sdf=distance_transform_edt(~mask).astype('f')-distance_transform_edt(mask).astype('f')
    np.savez(work/'Shell_grid.npz',sdf=gaussian_filter((sdf-.5*np.sign(sdf))*step,.75),origin=o,step=step)
    report=dict(original=np.ptp(v,axis=0).tolist(),revised=np.ptp(pts,axis=0).tolist(),minimum=pts.min(0).tolist(),maximum=pts.max(0).tolist(),triangles=len(f))
    print(report)
    (work/'Project'/'Prop.json').write_text(json.dumps(report,indent=2))
def register():
    z=np.load(work/'Shell_grid.npz')
    grids[3]=grids[4]=(z['sdf'],z['origin'],float(z['step']))
if __name__=='__main__':update()
