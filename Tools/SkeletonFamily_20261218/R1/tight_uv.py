from numba import njit
import numpy as np, cv2
# Positive endpoints for filled intervals and negated starts for free intervals.
@njit(nogil=True)
def position(table,segments,w,h,cap):
 for y in range(min(len(table)-h+1,cap-h)):
  x=0
  while x+w<=len(table):
   for j,l,r in segments:
    v=table[y+j,x+r]
    if v>0:x=v-l;break
    if -v>x+l:x=-v-l;break
   else:return x,y
 return -1,-1
@njit(nogil=True)
def apply(table,seg,x,y):
 for j,l,r in seg:
  a,b=x+l,x+r+1
  row=table[y+j]
  if a>0 and row[a-1]>0:
   a0=a-1
   while a0>0 and row[a0-1]>0:a0-=1
   a=a0
  if b<len(row) and row[b]>0:b=row[b]
  for i in range(a,b):row[i]=b
  while b<len(row) and row[b]<=0:
   row[b]=-row[x+l];b+=1
@njit(nogil=True)
def runs(img):
 seg=np.empty((np.count_nonzero(img[:,1:]!=img[:,:-1])+img.shape[0]*2,3),np.int32)
 k=0
 for j in range(len(img)):
  i=0
  while i<img.shape[1]:
   if img[j,i]==0:
    i+=1;continue
   a=i
   while i<img.shape[1] and img[j,i]!=0:i+=1
   seg[k,0]=j;seg[k,1]=a;seg[k,2]=i-1;k+=1
 return seg[:k]
def fit2(rows,density,strategy):
 grid=2048
 tab=np.zeros((grid,grid),np.int32);res=[];used=0
 for o,ids,geo,dims,ar in sorted(rows,key=lambda item:-(item[3][0]**strategy*item[3][1]**(1-strategy))):
  size=min(density,(grid-5)*2/dims[0])
  v=geo*(size*.5)
  w,h=(dims*size*.5+1).astype(int)+2
  shape=np.zeros((h,w),np.uint8)
  pv=(v+1.).astype('i')
  if ar>.994*np.prod(dims):
   shape[:]=1
  else:
   cv2.fillPoly(shape,list(pv),1)
   shape=cv2.dilate(shape,np.ones((3,3),'uint8'))
  candidate=None
  for inv in range(2 if w>h+1 else 1):
   M=shape if not inv else np.rot90(shape,k=3).copy()
   H,W=M.shape
   if candidate and H>=candidate[0]:continue
   sp=runs(M);order=np.argsort(sp[:,1]-sp[:,2],kind='stable')
   largest=order[:min(3,len(order))]
   order=np.r_[largest,order[len(largest):][::-1] if len(order)<5 else order[len(largest):]]
   sp=sp[order]
   x,y=position(tab,sp,W,H,candidate[0] if candidate else grid+1)
   if x<0:continue
   candidate=(y+H,x,y,sp,inv)
  if candidate is None:return None
  _,x,y,sp,inv=candidate
  apply(tab,sp,x,y)
  chosen=v+1.
  if inv:chosen=np.stack([h-chosen[:,:,1],chosen[:,:,0]],axis=-1)
  res.append((o,ids,(chosen+np.array([x,y]))/grid))
  used+=ar*size**2
 return res,used
