from patches import *
def incidence(n):
 folder=V/('plan5'if n in ('rose','eclipse')else 'plan4')
 r=np.fromfile(V/'src1'/(n+'.raw'),dtype=dt)
 e=np.fromfile(folder/(n+'.plan'),dtype='i4').reshape(-1,4)
 pos=np.searchsorted(r['id'],e[:,0])
 c=r['c'].reshape(-1);vi=np.full(c['i'].max()+1,-1,'i4');vi[c['i']]=np.arange(len(c))
 z=np.arange(len(c),dtype='i4').reshape(-1,3);z[pos]=vi[e[:,1:]]
 alive=np.ones(len(r),bool);alive[pos[e[:,1]<0]]=False
 geom=np.column_stack([np.repeat(r['slot'],3),c['b'],c['p'].view('i4')]).astype('i4')
 v=np.unique(np.ascontiguousarray(geom).view('V20'),return_inverse=True)[1].ravel().astype('i4')
 def edges(t):
  a=t.ravel();b=np.roll(t,-1,1).ravel()
  u,cnt=np.unique(np.minimum(a,b).astype('int64')*10000000+np.maximum(a,b),return_counts=True)
  return set(u[cnt>2]),set(u[cnt==1])
 ai,ab=edges(v.reshape(-1,3));bi,bb=edges(v[z[alive]])
 print(n,'shared >2',len(ai),len(bi),'new',len(bi-ai),'open',len(ab),len(bb),'new',len(bb-ab),flush=True)
 return dict(before=len(ai),after=len(bi),added=len(bi-ai),openBefore=len(ab),openAfter=len(bb),openAdded=len(bb-ab))
if __name__=='__main__':
    result={k:incidence(k)for k in names}
    save(S/'edge-groups.json',result)
