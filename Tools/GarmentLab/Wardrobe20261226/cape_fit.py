"""A local collar correction, measured against the *installed* heads. Coordinates in cm.
Store per-position offsets in bind space, keeping shoulder, cloth sections and seam weights together.
"""
from arms import *
from scipy.ndimage import gaussian_filter
from scipy.interpolate import RegularGridInterpolator
def curve(x):
    x=np.clip(x,0.,1.)
    return x*x*(3.-2.*x)
def build(sex,head):
    b,a=unpack(key(head),True)
    centre=np.array(next(q['tf'][:3]for q in b if q['name']=='neck_01'))
    levels=np.linspace(-6.,4.,121)
    xy=cover(a['v']-centre,a['t'],levels,rays)
    # Tilted coordinates along the neck-to-shoulder slope avoid the singularity at a standing collar.
    domain=np.linspace(-2.,23.,126)
    rows=[]
    for radius in xy.T:
        take=(radius>1.5)&(radius<16.8)
        span=radius[take]-levels[take]
        depth=radius[take]+levels[take]
        order=span.argsort()
        rows.append(np.interp(domain,span[order],depth[order]))
    field=gaussian_filter(np.array(rows),[1.2,2.15],mode=['wrap','nearest'])
    lut=RegularGridInterpolator((np.arange(len(rows)+1),domain),np.vstack((field,field[:1])),bounds_error=False,fill_value=None)
    return centre,lut,field
def offset(x,c,lut,sex,style):
    d=x-c
    u,v,h=d.T
    r=np.hypot(u,v)
    theta=np.mod(np.arctan2(v,u)*36/np.pi,72.)
    # Keep the front opening, central zipper, and the very back at the backpack contact fixed.
    side=curve((np.abs(u)-1.4)/4.25)
    reach=curve((16.3-r)/4.5)*curve((r-2)/2.4)
    ramp=curve((h+6.2)/4.75)*curve((4.7-h)/2.8)
    if style=='crew':
        reach*=curve((r-4.6)/2.8)
        ramp*=curve((3.-h)/1.9)
    clearance=1.96 if sex=='Jason' else 1.55
    if style=='crew':clearance*=.78
    skin=lut(np.column_stack((theta,r-h)))
    distance=(r+h-skin)*.70710678
    pitch=side*reach*ramp
    push=(.18+.78*curve((clearance+.72-distance)/2.65))*pitch
    radial=push*.51
    up=push*.93
    if style=='cape':
        # Maintain height above the separate face mesh during neck tilt. Taper to zero before the arm seam.
        push=.97*curve((h+7.)/5.)*curve((4.8-h)/3.3)*curve((np.abs(u)-3.)/3.)*curve((18.-r)/4.7)
        up=1.43*push+.22*up
        radial=.17*push+.18*radial
    return np.column_stack((u*radial/np.maximum(.01,r),v*radial/np.maximum(.01,r),up))
def main():
    orig=read(batch/'Before/inventory.json')
    pb=read(batch/'Before/player_body.json')
    mo=read(batch/'Before/modular_outfits.json')
    results={}
    folder=source/'WorldR1/Collars';folder.mkdir(exist_ok=True,parents=True)
    for sex in ('Kaitlin',):
        face=rigged(pb,sex)
        head=face['heads'][face['default_head']]['mesh']
        c,lut,field=build(sex,head)

        for item,style in [('ue_field_sweater','cape'),('ue_work_jacket','cape')]:
            refs=sorted(set(x for path,x in expand(rigged(mo,sex)['items'][item])if path.endswith('/'+sex)))
            for ref in refs:
                k=key(ref)
                b,a=unpack(k,True)
                p=a['v'].astype(float)
                candidate=(np.abs(p[:,0])<19.)&(np.abs(p[:,1]-c[1])<19.)&(p[:,2]>c[2]-7.25)
                x=np.unique(p[candidate],axis=0)
                d=offset(x,c,lut,sex,style)
                magnitude=np.linalg.norm(d,axis=1)
                keep=magnitude>.0001
                if keep.sum()<90:raise ValueError((ref,keep.sum()))
                delta=np.column_stack([x[keep],d[keep]]).astype('<f4')
                f=folder/(k+'.fit')
                delta.tofile(f)
                # Check orientation of affected triangles before editing the original topology.
                p2=p.copy();p2[candidate]+=offset(p[candidate],c,lut,sex,style)
                t=a['t'][candidate[a['t']].any(1)]
                def normals(v):
                    z=v[t];return np.cross(z[:,1]-z[:,0],z[:,2]-z[:,0])
                ba=normals(p);aa=normals(p2)
                flipped=int((((ba*aa).sum(1)<0)&(np.linalg.norm(ba,axis=1)>.0001)).sum())
                if flipped:
                    # Thin original edge fans need a shared translation instead of a bend.
                    # Lock coincident UV corners and merge adjacent affected fans until they are all oriented.
                    uniq,remap=np.unique(p,axis=0,return_inverse=True)
                    remap=remap.ravel();ut=remap[t]
                    shift=offset(uniq,c,lut,sex,style)
                    affected=set()
                    for _ in range(80):
                        bad=((ba*aa).sum(1)<0)&(np.linalg.norm(ba,axis=1)>.0001)
                        if not bad.any():break
                        affected.update(np.where(bad)[0].tolist())
                        from scipy.sparse import coo_matrix
                        from scipy.sparse.csgraph import connected_components
                        edges=ut[sorted(affected)]
                        graph=coo_matrix((np.ones(2*len(edges)),(edges[:,0].repeat(2),edges[:,1:].ravel())),shape=(len(uniq),len(uniq)))
                        count,group=connected_components(graph,directed=False)
                        w=np.bincount(group)
                        disp=np.stack([np.bincount(group,weights=q)/w for q in shift.T],axis=1)[group]
                        aa=normals(p+disp[remap])
                    flipped=int((((ba*aa).sum(1)<0)&(np.linalg.norm(ba,axis=1)>.0001)).sum())
                    if flipped:raise ValueError(('inverted',ref,flipped))
                    x=uniq;d=disp;magnitude=np.linalg.norm(d,axis=1);keep=magnitude>.0001
                    np.column_stack([x[keep],d[keep]]).astype('<f4').tofile(f)
                results[k]=dict(head=head,shirt=ref,sex=sex,style=style,points=int(keep.sum()),max_mm=round(float(magnitude.max())*10,2),
                  donor=orig['assets'][k]['sha256'],patch=sha(f),flipped=flipped)
            print(item,sex,len(refs),results[k]['points'],results[k]['max_mm'])
    save(folder/'secondary.json',results)
if __name__=='__main__':main()
