from reseat import *
def quality(a,k,fam,hz,sk):
 p,r,lp,lr=chain(a);x,y=local(p,r);q,w=local(p,r,mag)
 v=sk.skin(p,r);empty='empty' in k
 ext=k.endswith('_ext')
 box=field('ext' if ext else 'factory')
 time=np.arange(len(a))*60./hz; pickup=47 if empty else 55
 hold=np.load(O/('hold_'+('ext' if ext else 'factory')+'.npz'))
 def check(n,d):
  d=d*10
  i,j=np.unravel_index(d.argmin(),d.shape)
  bad=np.where(d.min(1)<-.03)[0]
  if len(bad):print(n,round(-d[i,j],2),sk.group[j],time[i],v[i,j].round(1),'at',[(time[g[0]],time[g[-1]])for g in np.split(bad,np.where(np.diff(bad)>1)[0]+1)][:5],end=' | ')
  return float(d.min())
 results={}
 for n in ['fore','body']+([] if fam=='base' else [fam]):results[n]=check(n,field(n)(v))
 loc=(v-q[:,None])@w
 d=box(loc)
 d[(time>=(44 if empty else 50))&(time<pickup)]=50
 results['box']=check('box',d)
 carried=((v-x[:,None])@y)@hold['rot'].T+hold['pos']
 d=box(carried);d[(time<16)|(time>=pickup)]=50
 results['incoming']=check('incoming',d)
 i=int(pickup*hz/60)
 results['seam_mm']=float(length((x[i]-q[i])@w[i]-hold['pos'])*10)
 results['seam_deg']=float(R.from_matrix((w[i]@hold['rot']).T@y[i]).magnitude()*57.29578)
 for n in ['hand_l','lowerarm_l','upperarm_l','thumb_01_l']:
  b=R.from_matrix(inv(lr[n][:-1])@lr[n][1:]).magnitude()*57.29578
  results[n]=[float(b.max()),float(time[b.argmax()])]
 print('turn',[(round(results[n][0],1),results[n][1])for n in ('hand_l','lowerarm_l','upperarm_l')],round(results['seam_mm'],4),flush=True)
 return results
if __name__=='__main__':
 sk=Skin(3,True)
 for f in (sys.argv[1:] or ['base','angled']):
  for k in ['reload','reload_empty','reload_ext','reload_empty_ext']:
   a,hz=author(f,k);print(f,k,end=' ');quality(a,k,f,hz,sk)
