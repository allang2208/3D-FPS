"""Keep both button rows and the recessed drive profiles across distance changes.
Reuse the baked charts at selected profile stations, without new material slots.
"""
import numpy as np

def unit(x):return x/np.maximum(1e-12,np.linalg.norm(x,axis=-1,keepdims=True))

def reduce_detail(data,profile,level):
    # Vertex indices follow the profile stations authored in detail_r3.solid().
    method,n,*_=profile
    n=int(n)
    fastener=method==-1
    if fastener:
        stations=[0,2,3,4,6,7,8,10,11] if level==1 else [0,2,4,7,8,11]
        cols=np.arange(12)*(n//12)
    else:
        stations=[0,1,3,4] if level==1 else [0,2,4]
        cols=[0,1,3,4,5,6,8,9] if level==1 else [0,2,4,5,7,9]
    keys=(np.array(stations)[:,None]*n+np.asarray(cols)[None,:]).flatten()
    k=len(cols);rows=len(stations)
    uv=np.zeros((len(data['p']),2));underside=np.zeros_like(uv)
    back=(data['f']<n).all(axis=1)
    uv[data['f'][~back]]=data['uv'][~back]
    underside[data['f'][back]]=data['uv'][back]
    pts=data['p'][keys].astype('d')
    if fastener:
        # The reduced twelve-sided rim must still cover the outer edge of the bore.
        for band in (0,1):
            a=pts[band*k:(band+1)*k]
            a[:]=a.mean(0)+(a-a.mean(0))*1.054
    cap0=pts[:k].mean(0);cap1=pts[-k:].mean(0)
    pts=np.vstack((pts,cap0,cap1))
    axis=unit(cap1-cap0)
    faces=[];tex=[];corners=[]
    for a in range(rows-1):
        for i in range(k):
            j=(i+1)%k
            quad=np.array([a*k+i,a*k+j,(a+1)*k+j,(a+1)*k+i])
            for tri in (quad[[0,1,2]],quad[[2,3,0]]):
                faces.append(tri);tex.append(uv[keys[tri]])
    for end,source,target in ((0,underside,-axis),(1,uv,axis)):
        edges=np.arange(k)+end*(rows-1)*k
        ct=source[keys[edges]].mean(0)
        for i in range(k):
            a,b=edges[i],edges[(i+1)%k]
            if end==0:a,b=b,a
            faces.append([a,b,rows*k+end]);tex.append([source[keys[a]],source[keys[b]],ct])
    f=np.asarray(faces);q=np.asarray(tex)
    v=pts[f];fn=unit(np.cross(v[:,1]-v[:,0],v[:,2]-v[:,0]))
    if fn[-1]@axis<0:
        f=f[:,::-1];q=q[:,::-1];fn=-fn
    no=np.repeat(fn[:,None],3,axis=1)
    # Keep the shoulder breaks of the screw flat. Rubber shoulders use smooth radial normals.
    if not fastener:
        accum=np.zeros_like(pts)
        np.add.at(accum,f[:-2*k].reshape(-1),no[:-2*k].reshape(-1,3))
        no[:-2*k]=unit(accum)[f[:-2*k]]
    return dict(p=pts,f=f,n=no,uv=q)

def profiles(low,tags,fragment,combine,decimate):
    body_ids=[i for i,t in enumerate(tags) if not t[3] or t[3][0]>=0]
    stock=fragment(low,np.isin(low['i'],body_ids))
    levels=[low]
    for l,ratio in ((1,.46),(2,.18)):
        x=decimate(stock,ratio)
        for i,t in enumerate(tags):
            if i in body_ids:continue
            x=combine(x,reduce_detail(fragment(low,low['i']==i),t[3],l))
        levels.append(x)
    return levels
