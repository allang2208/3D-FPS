from core import *
# Per-frame ray/triangle hand intersection. Hash triangles in yz to limit work.
@njit(parallel=True,cache=True)
def crosscheck(p,rfaces,left):
    n=len(p);u=np.zeros((n,len(left)),np.uint8)
    for f in prange(n):
        a=p[f]
        heads=np.full(192*192,-1,np.int32)
        link=np.empty((320000,2),np.int32);k=0
        for it in range(len(rfaces)):
            i,j,l=rfaces[it]
            x,y,z=a[i]
            y1,z1=a[j,1],a[j,2];y2,z2=a[l,1],a[l,2]
            for g in range(max(0,int(min(y,y1,y2)*1.6+70)),min(191,int(max(y,y1,y2)*1.6+70))+1):
                for h in range(max(0,int(min(z,z1,z2)*1.6+135)),min(191,int(max(z,z1,z2)*1.6+135))+1):
                    key=g*192+h
                    if k<len(link):
                        link[k,0]=it;link[k,1]=heads[key];heads[key]=k;k+=1
        for it in range(len(left)):
            vi=left[it];x,y,z=a[vi]
            g=int(y*1.6+70);h=int(z*1.6+135)
            if g<0 or g>191 or h<0 or h>191:continue
            k=heads[g*192+h];a0=a1=0
            while k>=0:
                ix=link[k,0];k=link[k,1]
                i,j,l=rfaces[ix];ax,ay,az=a[i]
                by,bz=a[j,1]-ay,a[j,2]-az;cy,cz=a[l,1]-ay,a[l,2]-az
                d=by*cz-bz*cy
                if abs(d)<1.e-9:continue
                b=((y-ay)*cz-(z-az)*cy)/d;c=(by*(z-az)-bz*(y-ay))/d
                if b<0 or c<0 or b+c>1:continue
                xi=ax+b*(a[j,0]-ax)+c*(a[l,0]-ax)
                if xi<x:a0+=1
                else:a1+=1
            if a0%2 and a1%2:u[f,it]=1
    return u
idsL=np.flatnonzero((side==0)&((weights[:,2]+weights[:,3]+weights[:,7:26].sum(1))>.2))
triR=faces[side[faces[:,0]]==1]
def run(p,name):
    start=time.time()
    u=crosscheck(p,triR,idsL)
    np.save(w/(name+'_hands.npy'),u)
    count=u.sum(1);print('touch',name,'affected',int((count>0).sum()),'max',count.max(),count.argmax()+1,byframe(count.argmax()),'distribution',pct(count),'seconds',time.time()-start,flush=True)
    for j,e in enumerate(cuts):
        a=count[getframes(e)]
        if a.max()>0 and (j<12 or j>29):print(e['id'],int(a.max()),int(a.argmax()+e['start']),round(float(a.mean()),1))
if __name__=='__main__':
    run(np.load(w/'clean.npy','r'),'new')
