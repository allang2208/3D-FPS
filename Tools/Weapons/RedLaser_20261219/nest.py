"""Nest small surfaces into mechanical cut-outs without compromising the perimeter gutter."""
import cv2,numpy as np

def large_rect(a):
    heights=np.zeros(a.shape[1]+1,dtype=np.int32)
    best=0;rect=None
    for row,b in enumerate(a):
        heights[:-1]=(heights[:-1]+1)*b
        stack=[-1]
        for x,v in enumerate(heights):
            while heights[stack[-1]]>v:
                h=heights[stack.pop()];w=x-1-stack[-1]
                score=h*w*min(1,min(h,w)/12.)
                if score>best:
                    rect=(x-w,row-h+1,w,h);best=score
            stack.append(x)
    return rect
def nest(charts):
    # Coordinates on a conservative grid in the density-weighted plane.
    r=6;gap=6
    src={i:c for i,c in enumerate(charts)}
    size=np.array([np.ptp(q,axis=(0,1)) for a,q in charts])
    areas=size[:,0]*size[:,1]
    order=list(np.argsort(-areas))
    result=[]
    for key in order:
        if key not in src:continue
        first=src.pop(key);inside=[first]
        idx,uv=first
        waste=areas[key]-abs(np.linalg.det(uv[:,1:]-uv[:,:1])).sum()*.5
        if waste>24:
            w,h=np.ceil(size[key]*r).astype(int)
            mask=np.zeros((h+1,w+1),np.uint8)
            for face in np.rint(uv*r).astype('int32'):
                cv2.fillConvexPoly(mask,face,1)
            mask=cv2.dilate(mask,np.ones((gap*2+1,)*2,np.uint8))
            for _ in range(60):
                rect=large_rect(1-mask)
                if rect is None:break
                x,y,w,h=rect
                if w*h<40:break
                take=None
                for j in order:
                    if j not in src:continue
                    a,b=np.ceil(size[j]*r).astype(int)
                    if a<=w and b<=h:take=(j,False,a,b);break
                    if b<=w and a<=h:take=(j,True,b,a);break
                if take is None:mask[y:y+h,x:x+w]=1;continue
                j,rot,a,b=take;ids,q=src.pop(j)
                if rot:q=np.stack([q[:,:,1],q[:,:,0].max()-q[:,:,0]],axis=-1)
                inside.append((ids,q+[x/r,y/r]))
                mask[max(0,y-gap):y+b+gap+1,max(0,x-gap):x+a+gap+1]=1
        result.append((np.concatenate([a for a,b in inside]),np.concatenate([b for a,b in inside])))
    return result
