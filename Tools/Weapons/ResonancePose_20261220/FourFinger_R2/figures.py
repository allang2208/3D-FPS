from draw3 import *
import numba,cv2
from project import vec,paint
@numba.njit
def smooth(P,F,C,D,rgb):
    H,W=D.shape
    for i in range(len(F)):
        a,b,c=F[i];o=P[a];s=P[b]-o;r=P[c]-o;det=s[0]*r[1]-s[1]*r[0]
        if abs(det)<1.e-8:continue
        for y in range(max(0,int(min(o[1],P[b,1],P[c,1]))),min(H,1+int(max(o[1],P[b,1],P[c,1])))):
            for x in range(max(0,int(min(o[0],P[b,0],P[c,0]))),min(W,1+int(max(o[0],P[b,0],P[c,0])))):
                u=((x-o[0])*r[1]-(y-o[1])*r[0])/det
                v=((y-o[1])*s[0]-(x-o[0])*s[1])/det
                if min(u,v,1-u-v)<0:continue
                z=o[2]+s[2]*u+r[2]*v
                if z>D[y,x]:
                    D[y,x]=z
                    for l in range(3):rgb[y,x,l]=C[a,l]*(1-u-v)+C[b,l]*u+C[c,l]*v
def board(objects,width,height,scale,centre,eye,ss=2):
    c=vec(np.array(eye,dtype=float));r=vec(np.cross([0,0,1],c));u=np.cross(c,r)
    H=ss*height;W=ss*width
    D=np.full((H,W),-900.,'f');img=np.zeros((H,W,3),'f')
    for p,f,col,sm in objects:
        V=(p-centre)@np.stack([r,-u,c],axis=1)*[scale*ss,scale*ss,1]+[W*.5,H*.5,0]
        norm=vec(np.cross(p[f[:,1]]-p[f[:,0]],p[f[:,2]]-p[f[:,0]]))
        if sm:
            z=np.zeros_like(p)
            for k in range(3):np.add.at(z,f[:,k],norm)
            # Coincident points on UV/material splits share a smoothing normal.
            _,ids=np.unique(p.round(3),axis=0,return_inverse=True);ids=ids.ravel()
            summed=np.zeros_like(p)
            np.add.at(summed,ids,z)
            norm=vec(summed[ids])
        norm*=np.sign(norm@c)[:,None]
        L=np.maximum(0,norm@vec(.74*c+.72*u-.55*r))[:,None];glow=np.maximum(0,norm@vec(.52*c-.67*u+.32*r))[:,None]
        spec=np.maximum(0,norm@vec(c+.38*u-.24*r))[:,None]**23
        rgb=np.array(col)*(.46+.65*L+.14*glow)+33*spec
        if sm:smooth(V,f,rgb,D,img)
        else:paint(V,f,rgb,D,img)
    valid=D>-900
    steep=cv2.GaussianBlur(np.where(valid,D,0.),(0,0),ss*6.8)
    steep2=cv2.GaussianBlur(np.where(valid,D,0.),(0,0),ss*2.2)
    img*=np.exp(-np.maximum(0,steep-D)*.041-np.maximum(0,steep2-D)*.072)[:,:,None]
    img[~valid]=[25,34,45]
    return Image.fromarray(np.clip(img,0,255).astype('uint8')).resize((width,height),Image.Resampling.LANCZOS)
def font(size,b=True):return ImageFont.truetype('C:/Windows/Fonts/msyh'+('bd' if b else '')+'.ttc',size)
def text(i,pos,s,size=20,col='#e7eaee',b=True):ImageDraw.Draw(i).text(pos,s,font=font(size,b),fill=col)
def show(n,state='four',size=(700,478),eye=(-1,-.12,-.17),arm=False,glove=True,field=None,middle=None):
    W,H=size
    delta=np.array([0.,0.,0.]) if n=='ash12_0' else np.array([-2.953,98.599,45.706])
    base=before if state=='original' else w
    prefix=n+'_three' if state=='three' else n
    B=np.load((w/f'grip_{n}_2.npz') if state=='four' else (before/f'grip_{n}_1.npz'))
    g=B['p'];t=B['f']
    center=delta+(np.array(middle) if middle is not None else np.array([0.,177.,-58.]))
    C=[]
    b,r=trim(*raw(work/n/'body.bin'),center-[300,355,215],center+[350,335,235])
    C.append((b,r,[126,142,157],False));C.append((g,t,[225,158,77],False))
    if arm:
        skin=np.load(base/f'{prefix}_arm_skin.npz')
        gt=skin['f']
        if arm!='full':gt=gt[(skin['weight'][:,:4].sum(1)[gt]<.6).all(1)]
        if glove:gt=gt[(skin['weight'][:,:7].sum(1)[gt]>.87).all(1)]
        C.append((skin['posed'],gt,[191,145,110] if not glove else [117,140,163],True))
    if glove:
        h=np.load(base/f'{prefix}_arm_gloves.npz')
        C.append((h['posed'],h['f'],[149,177,212] if state!='original' else [150,162,182],True))
    return board(C,W,H,W/field if field else min(W/207,H/172),center,eye)
def wrist():
    img=Image.new('RGB',(1500,1370),'#0b121b')
    for j,n in enumerate(NAMES):
        for i,eye in enumerate([(.67,-1.,-.44),(.26,1.,-.33),(-.67,-.05,-1.)]):
            im=show(n,'four',(744,448),eye,True,False,347,[89,165,-41])
            img.paste(im,(j*750,i*454))
    img.save(w/'wrist.png')
def choose():
    shots=[[-.78,.94,-.4],[-.45,1.,-.38],[-.1,1.,-.77],[-1.,.13,-1.1],[-.65,-.46,-1.],[.2,-1.,-.46],[.48,-1.,-.58],[.92,-.96,-.48],[.27,1.,-.44]]
    img=Image.new('RGB',(3*480,3*300),'#0b121b')
    for i,eye in enumerate(shots):
        im=show('ash12_0','four',(476,296),eye,True,False,345,[97.,165.,-53.])
        img.paste(im,((i%3)*480,(i//3)*300))
    img.save(w/'choices.png')
if __name__=='__main__':choose()
