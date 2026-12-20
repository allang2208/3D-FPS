from measure import *
def resample(a):
 b=np.zeros((len(a)*2-1,len(names),10));b[::2]=a;b[1::2]=.5*(a[1:]+a[:-1])
 q=a[:,:,3:7]
 b[1::2,:,3:7]=unit(q[1:]+q[:-1]*np.where((q[1:]*q[:-1]).sum(2,keepdims=True)<0.,-1.,1.))
 return b
if __name__=='__main__':
 mode=sys.argv[1];step=int(sys.argv[2]);h=Skin(step,True)
 out={}
 for f in sys.argv[3:] or families:
  out[f]={}
  for k in ['idle','aim_idle','sprint_loop','super_sprint_in','super_sprint_loop','super_sprint_out','reload_drum','reload_empty_drum']:
   if mode=='live':a=source(k,'R2/'+f)
   else:
    a=make(f,k)
    a=a[::2] if rate(k)==240 else resample(a if k not in ('idle','aim_idle') else a[:1])
   if len(a)<2:a=np.repeat(a,2,axis=0)
   print(f,k,end=' ',flush=True)
   out[f][k]=measure(a,k,f,h,2)
   (O/(mode+'_measure.json')).write_text(json.dumps(out,indent=1),'utf8')
