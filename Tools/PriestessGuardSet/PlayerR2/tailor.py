"""R2 garment sources in native rest coordinates. Only the underlayer is tucked at the knees."""
from routes import *
import numpy as np,gzip
from scipy.ndimage import gaussian_filter1d

def smooth(x):
    f=np.clip(x,0.,1.)
    return f*f*(3.-2.*f)
def unit(q):return q/np.maximum(np.linalg.norm(q,axis=-1,keepdims=True),1.e-10)
def storemesh(path,d):
    path.parent.mkdir(exist_ok=True,parents=True)
    path.write_bytes(gzip.compress(json.dumps(d,separators=(',',':')).encode(),compresslevel=5,mtime=0))
def legs():
    for part in ('Legs','LegsStandard'):
        for lod in ('','_LOD1','_LOD2'):
            name=part+lod+'.json.gz'
            d=json.loads(gzip.decompress((OUT/'Kaitlin'/name).read_bytes()))
            b={bone['name']:bone for bone in d['bones']}
            old=np.array(d['positions'])
            p=old.copy()
            start,count=next((i,n)for k,i,n in d['regions'] if k=='Legs_ArmingTrousers')
            for suffix,sign in [('l',1.),('r',-1.)]:
                knee=np.array(b['calf_'+suffix]['position'])
                hip=np.array(b['thigh_'+suffix]['position'])
                ankle=np.array(b['foot_'+suffix]['position'])
                ids=np.arange(start,start+count)
                ids=ids[(old[ids,0]*sign>0)&(old[ids,2]>31)&(old[ids,2]<76)]
                v=old[ids];z=v[:,2]
                z0=knee[2]
                c=knee+np.maximum((z-z0)/(hip[2]-z0),0)[:,None]*(hip-knee)+np.maximum((z-z0)/(ankle[2]-z0),0)[:,None]*(ankle-knee)
                radius=v[:,:2]-c[:,:2]
                front=smooth((radius[:,1]+3.5)/5.)
                # Contain the inner layer under the poleyn, the top lame and the lower end of the cuisse.
                f=smooth((z-z0+14)/11)*(1.-smooth((z-z0-14)/13))
                f*=.55+.45*front
                p[ids,:2]-=radius*(f[:,None]*[.255,.28])
                # Match the upper lame's thigh/calf couple through the overlap. Retain knee-back articulation.
                for ix,strength,height in zip(ids,f*front,z):
                    if strength<=0:continue
                    w=smooth((height-z0+5)/14)
                    same={int(j):amt*(1.-strength*.84) for j,amt in d['weights'][ix]}
                    for k,q in [('thigh_',w),('calf_',1.-w)]:
                        joint=b[k+suffix]['index']
                        same[joint]=same.get(joint,0)+float(strength*.84*q)
                    keep=sorted(((k,v) for k,v in same.items() if v>1e-5),key=lambda q:-q[1])[:8]
                    total=sum(v for k,v in keep)
                    d['weights'][ix]=[[k,float(v/total)] for k,v in keep]
            def basis(points):
                a,b,c=points[np.asarray(d['triangles'])].transpose(1,0,2)
                u=unit(b-a);n=unit(np.cross(u,c-a))
                return np.stack([u,np.cross(n,u),n],axis=1)
            motion=basis(old).transpose(0,2,1)@basis(p)
            normals=np.asarray(d['normals'])
            n=normals@motion
            valid=np.linalg.norm(n,axis=2)>.5
            normals[valid]=unit(n[valid])
            d.update(positions=p.round(6).tolist(),normals=normals.round(7).tolist(),source='Kaitlin_PlayerR2_'+name)
            storemesh(src2/'Kaitlin'/name,d)
def sleeve(rig):
    data=read(work2/'Before'/(rig+'_cuirass.json'))
    bones={b['name']:np.asarray(b['tf'][:3]) for b in data['bones']}
    source=PROJECT/'SourceAssets/ArcaneTemplarSet20261202/Cuirass/Sleeves/Authored'/(rig+'.json.gz')
    author=json.loads(gzip.decompress(source.read_bytes()))
    xyz=np.asarray(author['positions']);index=np.array(author['triangles'])
    cloth=np.unique(index[np.asarray(author['triangle_materials'])==author['material_slots'].index('AT_QuiltedSleeve')])
    pts=[];ns=[];uv=[];tri=[];weights=[];slots=[];params={}
    # Closed padded textile with split UV seam and shared tangent directions across the seam.
    def shell(name,origin,direction,grid,weight,material,n=40):
        z=unit(direction)
        x=unit(np.cross(z,np.eye(3)[np.argmin(abs(z))]))
        y=np.cross(z,x)
        theta=np.arange(n)*2.*np.pi/n
        radial=np.outer(np.cos(theta),x)+np.outer(np.sin(theta),y)
        rings=[]
        for i,(height,r) in enumerate(grid):
            radius=r*(1.+.020*np.cos(10*theta+.7*height)+.009*np.cos(19*theta-.17*height))
            rings.append(origin+height*z+radial*radius[:,None])
        rings=np.array(rings)
        tangent=np.roll(rings,-1,1)-np.roll(rings,1,1)
        normals=unit(np.cross(tangent,np.gradient(rings,axis=0)))
        offset=len(pts)
        s=np.r_[0,np.linalg.norm(np.diff(rings,axis=0),axis=2).mean(1).cumsum()]
        for i,row in enumerate(rings):
            for j in range(n+1):
                pts.append(row[j%n].tolist())
                ns.append(normals[i,j%n].tolist())
                uv.append([j/n*2.0,float(s[i]/17.)])
                weights.append(weight)
                if i>0 and j>0:
                    h=offset+i*(n+1)+j
                    tri.extend([[h-n-2,h,h-n-1],[h-n-2,h-1,h]])
                    slots.extend([material,material])
        for i,sign in [(0,-1),(len(grid)-1,1)]:
            point=len(pts)
            pts.append((origin+grid[i][0]*z).tolist());ns.append((z*sign).tolist())
            uv.append([1.,float(s[i]/17.)]);weights.append(weight)
            for j in range(n):
                k=offset+i*(n+1)+j
                tri.append([point,k,k+1] if sign<0 else [point,k+1,k])
                slots.append(material)
    for side in sides(rig):
        a,e,w=[bones[k+'_'+side] for k in ('upperarm','lowerarm','hand')]
        upper=unit(e-a)
        lower=unit(w-e)
        length=np.linalg.norm(e-a); fore=np.linalg.norm(w-e)
        sc=np.clip(length/27.8,.8,1.12)
        mask=np.array([author['bones'][max(author['weights'][int(i)],key=lambda q:q[1])[0]]['name'].endswith('_'+side) for i in cloth])
        q=xyz[cloth[mask]]-a
        station=q@upper;dist=np.linalg.norm(q-np.outer(station,upper),axis=1)
        pick=dist[(station>2*sc)&(station<7*sc)]
        radius=np.clip(np.quantile(pick,.82)*.93,6.0*sc,7.95*sc)
        # Continue under the cuff toward the deltoid and turn the lining back under itself.
        profile=[(-5.9,.065),(-5.8,.24),(-5.2,.48),(-4.0,.72),(-2.45,.86),(-.7,.96),(.8,1.0),
                 (1.45,1.005),(1.8,.982),(2.1,.99),(3.3,.97),(5,.875),(7.3,.75),(10,.58),
                 (14,.46),(18,.395),(21,.367),(24,.35),(26,.32),(27.6,.26),(29,.13),(29.5,.035)]
        shell('upper',a,upper,[(h*sc,r*radius) for h,r in profile],'upperarm_'+side,3)
        # A separate, overlapping rounded mail insert follows the elbow hinge itself.
        # It sits inside the visible upper and lower lames. No hard plate or finger weights are changed.
        elbow=[(-.122,.02),(-.11,.063),(-.087,.092),(-.06,.112),(-.017,.125),(.015,.126),(.05,.126),
               (.095,.128),(.145,.133),(.20,.131),(.255,.129),(.30,.122),(.38,.115),(.48,.105),(.56,.08),(.6,.035)]
        shell('lower',e,lower,[(h*fore,r*fore) for h,r in elbow],'lowerarm_'+side,5)
        params[side]=dict(upper=length,forearm=fore,shoulder_radius=radius)
    storemesh(src2/'Lining'/(rig+'.json.gz'),dict(positions=pts,normals=ns,uv=uv,triangles=tri,binding=weights,slots=slots,params=params,source=digest(source)))
    print(rig,len(tri),'triangles',flush=True)
if __name__=='__main__':
    legs()
    for k in paths:sleeve(k)
