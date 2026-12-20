"""Bearing detail plate in art coordinates. The same nominal line is horizontal in every view."""
from pathlib import Path
from PIL import Image, ImageFont,ImageDraw
import numpy as np,cv2,numba,json,sys
import mounts as art
src,w,out=map(Path,sys.argv[1:4]);art.inputs(src,w)
fit=json.loads((src.parent/'fit.json').read_text())
@numba.njit()
def paint(P,F,C,D,rgb):
    H,W=D.shape
    for i in range(len(F)):
        p,q,r=P[F[i,0]],P[F[i,1]],P[F[i,2]]
        a,b,c=q-p;d,e,g=r-p;det=a*e-b*d
        if abs(det)<1.e-8:continue
        x,y,z=p
        for j in range(max(0,int(min(y,q[1],r[1]))),min(H,int(max(y,q[1],r[1]))+1)):
            for k in range(max(0,int(min(x,q[0],r[0]))),min(W,int(max(x,q[0],r[0]))+1)):
                u=((k-x)*e-(j-y)*d)/det;v=((j-y)*a-(k-x)*b)/det
                if min(u,v,1-u-v)<0:continue
                t=z+c*u+g*v
                if t>D[j,k]:
                    D[j,k]=t
                    for h in range(3):rgb[j,k,h]=C[i,h]
def vec(x):return x/np.maximum(1.e-9,np.linalg.norm(x,axis=-1,keepdims=True))

def compare(v,f,device,entry):
    p,t,T=art.start(entry['key'],device)
    p=art.posed(entry['key'],p,np.array(entry['pose']))
    low=p[p[:,0]<p[:,0].min()+.58]
    mid=(low.max(0)+low.min(0))/2
    H,W=414,1260
    radius=42.3
    frame=W/(2*radius)
    D=np.full((H,W),-1000.,'f');img=np.zeros((H,W,3),'f')
    for k,(a,b,color) in enumerate([(v,f,(140,155,173)),(p,t,(242,148,99) if device=='RL01' else (233,191,111))]):
        bb=a[b]-mid
        b=b[((bb.min(1)<[23,49,24])&(bb.max(1)>[-22,-49,-24])).all(1)]
        c=vec(np.array([.036,-.033,-1.0]));i=vec(np.cross([1.,0,0],c));j=np.cross(c,i)
        pp=(a-mid)@np.stack([i,-j,c],axis=1)*[frame,frame,1]+[W/2,H*.625,0]
        nrm=vec(np.cross(a[b[:,1]]-a[b[:,0]],a[b[:,2]]-a[b[:,0]]))
        nrm*=np.sign(nrm@c)[:,None]
        shading=np.maximum(0,nrm@vec(np.array([.7,-.32,-.73])))[:,None]
        spec=np.clip(nrm@vec(np.array([.29,-.23,-1.])),0,1)[:,None]**20
        rgb=np.array(color)*(.43+.73*shading)+44.*spec
        paint(pp,b,rgb,D,img)
    ok=D>-900;depth=np.where(ok,D,0.)
    img*=np.exp(-np.maximum(0,cv2.GaussianBlur(depth,(0,0),17)-depth)/12.)[:,:,None]
    img[~ok]=[27,36,47]
    return Image.fromarray(np.clip(img,0,255).astype('uint8'))
S=2
plate=Image.new('RGB',(1610*S,1800*S),(13,19,27));draw=ImageDraw.Draw(plate)
def text(x,y,n,label,color='#f0f4f7',bold=False):
    draw.text((x*S,y*S),label,anchor='lt',fill=color,font=ImageFont.truetype('C:/Windows/Fonts/msyh'+('bd' if bold else '')+'.ttc',int(n*S)))
text(30,29,38,'镭射夹座  /  轨面接触检查',bold=True)
text(32,90,18,'以夹座为中心，旋转到同一观察方向　·　灰色为枪身与轨齿，暖色为设备　·　静态网格投影', '#adbdc9')
text(331,140,23,'RL-01    红色镭射','#efac8a',True)
text(977,140,23,'BL-01    赐福镭射','#efc470',True)
for row,k in enumerate((3,4,5,6,0,1,2)):
    v,f=art.gunmesh(k)
    y=182+row*222
    draw.rounded_rectangle((23*S,y*S,298*S,(y+207)*S),radius=16*S,fill=(24,33,43))
    label,name=('HK416','原厂 · 主槽') if k==3 else [('M4A1','原厂'),('M4A1','霜穹秘仪'),('M4A1','能量加速'),None,('HK416','原厂 · 副槽'),('HK416','寂静猎手'),('HK416','液压重锤')][k]
    text(45,y+56,22,label,'#7adace',True);text(45,y+104,28,name,bold=True)
    for i,tag in enumerate(art.devices[:2]):
        entry=next(item for item in fit['poses'] if item['key']==k and item['device']==tag)
        plate.paste(compare(v,f,tag,entry),((317+i*646)*S,y*S))
text(30,1749,18,'齿间凹槽是导轨原有结构。判定依据为三角面接触，未覆盖手部动作或游戏运行。','#b8c9d9')
plate.resize((1610,1800),Image.Resampling.LANCZOS).save(out/'LaserContact.png')
