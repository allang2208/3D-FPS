from pathfit import *
def out(name,pp):
 labels=np.zeros(len(lab),np.int32)
 for i,j in enumerate([10,16,13,19,22],1):
  labels[(lab>=j)&(lab<=j+2)]=i
  if parent[j]!=3:labels[lab==parent[j]]=i
 vv=np.stack([skin(np.linalg.inv(p[26])@p) for p in pp])
 np.savez(V/(name+'.npz'),v=vv,label=labels,tri=tri)
if __name__=='__main__':
 for name in sys.argv[1:]:out(name,cur if name=='before' else np.load(V/(name+'.npy')))
