"""Match display material surfaces, including the gem next to an unused robe lining section."""
from hand_verify import *
def summaries(a):
    t=a['t'];v=a['v'][t].astype('d')
    center=v.mean(1);s=mm.slots(a)
    area=np.linalg.norm(np.cross(v[:,1]-v[:,0],v[:,2]-v[:,0]),axis=1)*.5
    sums=np.bincount(s,weights=area)
    total=np.array([np.bincount(s,weights=x*area,minlength=len(sums))for x in center.T]).T
    return {i:(float(sums[i]),total[i]/sums[i])for i in range(len(sums))if sums[i]>0}
def evaluate(k,folder):
    initial=mm.unpack(k,True)[1]
    scale=float(np.linalg.norm(np.ptp(initial['v'],axis=0)))
    base=summaries(initial);samples=[];alert=[]
    for l,a in enumerate(mm.unpack(k,folder=folder)[1]):
        current=summaries(a)
        rows={}
        for i,(area,pt)in base.items():
            if i not in current:
                alert.append((l,i,'unused'));continue
            ar,c=current[i];offset=float(np.linalg.norm(c-pt))
            rows[int(i)]=dict(area=round(area,4),retained=round(ar/area,5),centroid_cm=round(offset,4))
            if offset>scale*(.06 if l==0 else .23) or ar>area*2.:alert.append((l,i,round(ar/area,3),round(offset,3)))
        samples.append(rows)
    return dict(name=specs[k]['item'],warnings=alert,sections=samples)
if __name__=='__main__':
    data={}
    versions=read(hand/'selected.json')if len(sys.argv)==1 else {k:sys.argv[1]for k in read(root/sys.argv[1]/'verified.json')}
    for k,v in versions.items():
        if specs[k]['kind']!='display':continue
        q=evaluate(k,root/v/'Geometry')
        print(q['name'],str(q['warnings'])[:210],flush=True)
        data[k]=q
    save(hand/('display.json'if len(sys.argv)==1 else sys.argv[1]+'_display.json'),data)
