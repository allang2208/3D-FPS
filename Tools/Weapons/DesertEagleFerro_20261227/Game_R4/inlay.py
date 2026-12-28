from finish import *
import numba
@numba.njit
def atlas(a):
    ids=np.full((N,N),-1,dtype=np.int16)
    xyz=np.zeros((N,N,3),dtype=np.float32)
    overlap=np.zeros(1000,dtype=np.int32)
    for tri in a:
        A,B,C=tri
        u,v=A[0],A[1]
        x,y=B[0]-u,B[1]-v
        h,k=C[0]-u,C[1]-v
        den=x*k-y*h
        if abs(den)<.0000001:continue
        for j in range(max(0,int(min(v,B[1],C[1]))),min(N,int(max(v,B[1],C[1]))+1)):
            for i in range(max(0,int(min(u,B[0],C[0]))),min(N,int(max(u,B[0],C[0]))+1)):
                p=i+.5-u;q=j+.5-v
                a1=(p*k-h*q)/den;a2=(x*q-p*y)/den
                if min(a1,a2,1-a1-a2)<-1e-12:continue
                ind=int(A[5]);t=N-1-j
                if ids[t,i]>=0 and min(a1,a2,1-a1-a2)>.0001:overlap[ind]+=1
                ids[t,i]=ind
                for l in range(3):xyz[t,i,l]=A[l+2]+a1*(B[l+2]-A[l+2])+a2*(C[l+2]-A[l+2])
    return ids,xyz,overlap
g=np.load(r6/'geo0.npy')
mi=np.load(r6/'mat0.npy')
g[:,:,5]=mi[:,None]
ids,xyz,_=atlas(g.astype('d'))
occ=ids>=0
_,lab=cv2.distanceTransformWithLabels((~occ).astype(np.uint8),cv2.DIST_L2,5,labelType=cv2.DIST_LABEL_PIXEL)
yy,xx=np.nonzero(occ)
outside=np.where(~occ);seq=lab[outside]-1
src=yy[seq],xx[seq]
ids[outside]=ids[src];xyz[outside]=xyz[src]
del lab,yy,xx,seq
zone=ids==3;red=ids==2
def get(k):
    mat=cv2.imread(str(r1/'Textures'/('T_Ferro_Shell_'+k+'.png')),cv2.IMREAD_COLOR)
    return cv2.cvtColor(mat,cv2.COLOR_BGR2RGB)
bc=get('BC');orm=get('ORM');n=get('N_GL')
# The empty grip option is an uncorded, fine satin polymer. Keep all receiver markings.
pbc=bc.copy();pn=n.copy();po=orm.copy()
pbc[zone]=np.clip(13+bc[zone].astype('f')*.56,0,255)
pbc[red]=np.clip(np.array([17,18,21])+bc[red,:1]*.09,0,255)
pn[zone]=np.clip((n[zone].astype('f')-[128,128,255])*.14+[128,128,255],0,255)
po[zone,1]=116;po[red,1]=131;po[red,2]=30
h=cv2.imread(str(r1/'Textures/T_Ferro_Shell_Height.png'),-1).astype('f')
h=(h-32768)/32000.
ph=h.copy();ph[zone]*=.13;write('Ferro_Plain',pbc,po,pn,ph)
del pbc,po,pn,ph
x,y,z=xyz[zone].T
q=forward(y,z)
# Trace the original R6 sealing rib, preserving its asymmetrical lower return.
t=10.+(z+35.)*.104
u=q-t
groove,ridge,index=flutes(u,z)
stip=granules(q,z)
edge=smooth((u-.58)/1.3)*smooth((26.6-q)/1.7)
bc[red]=np.clip(bc[red].astype('f')*[1.25,1.,.86]+[9,1,1],0,230)
pebble=np.clip(bc[zone].astype('f')*.68+np.array([6,7,8])+10.6*stip[:,None],0,255)
pebble=mix(pebble,np.array([11,12,14]),groove[:,None])
pebble=mix(pebble,np.array([54,56,57]),ridge[:,None]*.55)
pebble=mix(pebble,np.array([186,53,41]),index[:,None])
bc[zone]=mix(bc[zone].astype('f'),pebble,edge[:,None]).clip(0,255)
orm[zone,1]=np.clip(148+stip*11-groove*38-index*29,0,255)
h[zone]+=edge*(-.44*groove+.13*ridge+.087*stip)
nn=normals(h,.59)
n[zone]=nn[zone]
write('Ferro_RedSpine',bc,orm,n,h)
print('Rebaked',int(zone.sum()),'pebble texels')
