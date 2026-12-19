from core import *
def fields(mx=mats):
    for i,key in enumerate(names[:5]):
        field=np.load(w/(('Old' if i==4 else key)+'_grid.npz'))
        trans=invert(mx[:,i])
        if i==4:trans[:,0,3]+=9
        yield (trans,field['sdf'],field['origin'],float(field['step']))
@njit(inline='always',cache=True)
def get(g,x,y,z):
    a,b,c=int(x),int(y),int(z)
    u=x-a;v=y-b;w=z-c
    return ((g[a,b,c]*(1-u)+g[a+1,b,c]*u)*(1-v)+(g[a,b+1,c]*(1-u)+g[a+1,b+1,c]*u)*v)*(1-w)+((g[a,b,c+1]*(1-u)+g[a+1,b,c+1]*u)*(1-v)+(g[a,b+1,c+1]*(1-u)+g[a+1,b+1,c+1]*u)*v)*w
@njit(inline='always',cache=True)
def locate(x,y,z,m,o,step):
    return ((m[0,0]*x+m[0,1]*y+m[0,2]*z+m[0,3]-o[0])/step,
            (m[1,0]*x+m[1,1]*y+m[1,2]*z+m[1,3]-o[1])/step,
            (m[2,0]*x+m[2,1]*y+m[2,2]*z+m[2,3]-o[2])/step)
@njit(parallel=True,cache=True)
def report(p,sd,tr,g,o,h):
    res=np.zeros((len(p),2,4),'f')
    for f in prange(len(p)):
        res[f,:,0]=10
        m=tr[f]
        if abs(m[0,0])+abs(m[0,1])+abs(m[0,2])>32:continue
        for k in range(len(sd)):
            x,y,z=locate(p[f,k,0],p[f,k,1],p[f,k,2],m,o,h)
            if x<1 or x>g.shape[0]-2 or y<1 or y>g.shape[1]-2 or z<1 or z>g.shape[2]-2:continue
            d=get(g,x,y,z)
            s=sd[k]
            if d<res[f,s,0]:
                res[f,s,0]=d;res[f,s,1]=k
            if d<-.045:res[f,s,2]+=1
            if abs(d)<.12:res[f,s,3]+=1
    return res
def assess(p,tag,mx=mats):
    results=[]
    for i,field in enumerate(fields(mx)):
        data=report(p,side,*field)
        results.append(data)
        for s in (0,1):
            d=data[:,s,0];j=d.argmin()
            print(names[i],s,pct(d),'inside',int((d<-.045).sum()),'min',j+1,byframe(j), int(data[j,s,1]),'max count',int(data[:,s,2].max()),flush=True)
    r=np.stack(results,axis=1)
    np.save(w/(tag+'contacts.npy'),r)
    # bend of lower arm into palm, palm roll continuity relative to forearm
    W=(weights**3);W/=W.sum(0,keepdims=True)
    centers=np.concatenate([W.T@p[j:j+96] for j in range(0,len(p),96)],axis=0)
    np.save(w/(tag+'centers.npy'),centers)
    for s in (0,1):
        c=centers[:,26*s:]
        wrist=.66*c[:,2]+.34*c[:,3]
        forward=unit(c[:,3]-c[:,4]);palm=unit(c[:,12]-wrist)
        angle=np.degrees(np.arccos((palm*forward).sum(1).clip(-1,1)))
        lateral=unit(np.cross(c[:,8]-c[:,20],palm))
        roll=unit(np.cross(lateral,palm))
        print('bend',s,pct(angle),angle.argmax()+1,byframe(angle.argmax()))
        speed=np.degrees(np.arccos((roll[1:]*roll[:-1]).sum(1).clip(-1,1)))
        for e in cuts[:-1]:speed[e['end']-1]=0
        print('palm motion',pct(speed),speed.argmax()+1,byframe(speed.argmax()))
    for e in (cuts[0],cuts[6],cuts[9],cuts[28],cuts[44]):
        ids=getframes(e);q=r[ids]
        print(e['id'],'A / B',[(int(f+1),round(float(q[k,3,0,0]),2),round(float(q[k,4,0,0]),2)) for k,f in enumerate(ids) if (k%5==0 and e['mode']!='rest' and k<.65*len(ids))])
if __name__=='__main__':assess(xyz,'src')
