from paths import *
import numpy as np
pt=np.dtype([('i','i4'),('v','i4'),('b','i4'),('p','3f4'),('n','3f4'),('uv','2f4'),('other','u4')])
dt=np.dtype([('id','i4'),('slot','i4'),('c',pt,(3,))])
def survey(src,key):
    raw=np.fromfile(V/src/(key+'.raw'),dtype=dt)
    t=load(S/'targets.json')[key];c=raw['c']
    print(key,len(raw),'rigid',np.mean(c['b']>=0),'bounds',c['p'].min((0,1)),c['p'].max((0,1)))
    for i,label in enumerate(t['slots']):
        v=c[raw['slot']==i]
        if not len(v):continue
        p=v['p'];e=np.roll(p,1,axis=1)-p
        l=np.linalg.norm(e,axis=-1)
        a=v['uv'][:,1:]-v['uv'][:,:1]
        print(i,label.split('/')[-1].split('.')[0][:22],len(v),'pt',len(np.unique(v['v'])),'rigid%.2f'%np.mean(v['b']>=0),'col',len(np.unique(v['other'])),'edge_mm',np.round(np.percentile(l,[25,50,90])*10,3),'flatUV%.3f'%np.mean(abs(a[:,0,0]*a[:,1,1]-a[:,1,0]*a[:,0,1])<1e-12))
if __name__=='__main__':
    for k in sys.argv[2:]:survey(sys.argv[1],k)
