"""Source inspection in the same camera. Draw decoded finger centers, not an estimated glove."""
from library import *
from sourcefit import samples,readmesh
from stage import Stage
import cv2,imageio_ffmpeg as ff,subprocess
from PIL import Image,ImageDraw,ImageFont
from scipy.ndimage import gaussian_filter1d
from numba import njit
@njit(cache=True)
def triangle_image(img,Z,projected,triangles,color):
    H,W=Z.shape
    for n,face in enumerate(triangles):
        a,b,h=projected[face[0]];c,d,m=projected[face[1]];e,f,v=projected[face[2]]
        D=(c-a)*(f-b)-(d-b)*(e-a)
        if abs(D)<.000001:continue
        for y in range(max(0,int(min(b,d,f))),min(H,int(max(b,d,f))+1)):
            for x in range(max(0,int(min(a,c,e))),min(W,int(max(a,c,e))+1)):
                u=((x-a)*(f-b)-(y-b)*(e-a))/D
                k=((y-b)*(c-a)-(x-a)*(d-b))/D
                if min(u,k,1.-k-u)<0.:continue
                z=h+(m-h)*u+(v-h)*k
                if z>Z[y,x]:
                    Z[y,x]=z
                    for i in range(3):img[y,x,i]=color[n,i]
typeface='C:/Windows/Fonts/'
def font(n):return ImageFont.truetype(typeface+'msyhbd.ttc',n)
def mono(n):return ImageFont.truetype(typeface+'consola.ttf',n)
W=720;H=528
def canvas():
    a=Image.new('RGB',(2*W,H+158),(13,22,30));d=ImageDraw.Draw(a)
    for x,c,h,q in [(23,'#efc18c','GMod  ·  原包关节','REC 114    /    30 Hz'),(W+23,'#85d3c8','NIGHTJAR N9  ·  R4','V9    /    60 Hz')]:
        d.rounded_rectangle((x,20,x+4,46),radius=2,fill=c)
        d.text((x+18,14),h,font=font(24),fill=c)
        d.text((x+W-47,22),q,font=mono(18),fill='#beccd3',anchor='ra')
    d.text((26,H+78),'空仓检视    /    左拇指',font=font(19),fill='#e7eceb')
    d.text((26,H+114),'橙色表示原包拇指骨链',font=font(16),fill='#e8b778')
    d.text((324,H+70),'指端标记与弹匣的距离',font=font(15),fill='#98abb6')
    return np.asarray(a).copy()
def main():
    k='inspect_empty';d=samples(k)
    ref=readmesh('mag');a=np.load(clips/(k+'.npz'))
    read=np.load(work/'CloseRead'/(k+'.npz'));frames=read['p'];lookup={f:j for j,f in enumerate(read['ids'])}
    src=native(114)
    ids=np.arange(278,362)
    # Other digits are context. Explicitly use the thumb, wrist and prop samples re-read for this revision.
    srcworld=basis(src.sample(ids/60))
    sw={name:srcworld[:,i] for i,name in enumerate(names)}
    for name,t in d.items():sw[name]=t[ids]
    m=a['actors'][ids].astype('d');cam=inv(m[:,12])
    st=Stage(1784,1004,1.12)
    focus=st.H*2/(3*np.tan(np.radians(43)))
    def project(v):
        t=mv(cam[:,None,:3,:3],v)+cam[:,None,:3,3]
        return np.stack([st.W*.5-focus*t[:,:,0]/t[:,:,2],st.H*.5+focus*t[:,:,1]/t[:,:,2],t[:,:,2]],2)
    rawmag=sw['j_mag1']
    magazine=project(xform(ref.vertices,rawmag))
    nrm=np.array(ref.face_normals)
    palm=sw['j_wrist_le'][:,:3,3]
    chains=[]
    for digit in ['pinky','ring','mid','index','thumb']:
        points=[palm]+[sw['j_'+digit+'_le_'+str(j)][:,:3,3] for j in range(1,4)]
        if digit in ('thumb','index'):points.append(sw['j_'+digit+'_le_4'][:,:3,3])
        chains.append(project(np.stack(points,1)))
    ctr=gaussian_filter1d(.49*chains[-1][:,2,:2]+.51*(magazine[:,:,:2].min(1)+magazine[:,:,:2].max(1))*.5,1.7,axis=0)
    trace=np.load(work/'Reference/mag_readout.npz')['dist'][ids]
    look=(.2+np.arange(H*2)[:,None,None]/(H*2))*np.array([10,14,17])[None,None,:]+np.array([10,16,21])
    bg=np.tile(look,(1,W*2,1)).astype('u1');bg[:,::80]+=6;bg[::80]+=6
    template=canvas()
    xx=np.linspace(324,1100,len(ids))
    yy=H+133-50*trace/trace.max()
    pts=np.stack([xx,yy],axis=1).round().astype('i')
    cv2.polylines(template,[pts],False,(105,87,72),2,cv2.LINE_AA)
    movie=[]
    for r,t in enumerate(ids):
        display=template.copy()
        width=int(st.W*.485);height=round(width*H/W)
        u=int(np.clip(ctr[r,0]-width/2,0,st.W-width));v=int(np.clip(ctr[r,1]-height*.51,0,st.H-height))
        def crop(data):
            t=data.copy();t[:,0]=(t[:,0]-u)*2*W/width;t[:,1]=(t[:,1]-v)*2*H/height
            return t
        shade=bg.copy()
        normals=nrm@(cam[r,:3,:3]@rawmag[r,:3,:3]).T
        energy=(.30+.62*np.abs(normals@unit(np.array([-.51,.54,.64]))))[:,None]
        tri_color=np.round(energy*np.array([140,162,181])).astype('u1')
        triangle_image(shade,np.full((H*2,W*2),-1.e6),crop(magazine[r]),np.asarray(ref.faces),tri_color)
        for j,chain in enumerate(chains):
            p=crop(chain[r])[:,:2].round().astype('i')
            color=(250,182,93) if j==4 else (139,184,199)
            cv2.polylines(shade,[p],False,(13,23,29),17 if j==4 else 11,cv2.LINE_AA)
            cv2.polylines(shade,[p],False,color,10 if j==4 else 5,cv2.LINE_AA)
            for z,x in enumerate(p):
                radius=15 if j==4 else 9
                cv2.circle(shade,tuple(x),radius+3,(18,28,34),-1,cv2.LINE_AA)
                cv2.circle(shade,tuple(x),radius,color,-1,cv2.LINE_AA)
                if z<len(p)-1:cv2.circle(shade,tuple(x),radius//2,(18,28,34),-1,cv2.LINE_AA)
        display[64:64+H,:W]=cv2.resize(shade,(W,H),interpolation=cv2.INTER_AREA)
        target=st.frame(frames[lookup[t]],m[r],a['empty'][t],86,k)
        display[64:64+H,W:]=cv2.resize(target[v:v+height,u:u+width],(W,H),interpolation=cv2.INTER_LANCZOS4)
        display[64:64+H,W-1:W+1]=(65,76,80)
        cv2.polylines(display,[pts[:r+1]],False,(246,180,94),2,cv2.LINE_AA)
        cv2.circle(display,tuple(pts[r]),5,(250,204,141),-1,cv2.LINE_AA)
        cv2.putText(display,'F %03d    %05.2f s'%(t,t/60.),(1174,H+112),cv2.FONT_HERSHEY_SIMPLEX,.70,(224,233,240),1,cv2.LINE_AA)
        if t==320:Image.fromarray(display).save(reviews/'N9_Thumb_Source.png')
        movie.append(display)
    pipe=subprocess.Popen([ff.get_ffmpeg_exe(),'-v','error','-y','-f','rawvideo','-pix_fmt','rgb24','-r','30','-s',f'{2*W}x{H+158}','-i','-','-c:v','libx264','-pix_fmt','yuv420p','-preset','veryfast','-threads','4','-crf','15','-movflags','+faststart',str(reviews/'N9_Thumb_Source.mp4')],stdin=subprocess.PIPE)
    for speed,indices in [('1x',range(0,len(ids),2)),('0.25x',range(len(ids)))]:
        for r in indices:
            fr=movie[r].copy()
            cv2.putText(fr,speed,(1166,H+139),cv2.FONT_HERSHEY_SIMPLEX,.5,(127,216,190),1,cv2.LINE_AA)
            count=1 if speed=='1x' else (29 if ids[r]==320 else 2)
            for _ in range(count):pipe.stdin.write(fr.tobytes())
    pipe.stdin.close()
    if pipe.wait():raise RuntimeError('encode')
if __name__=='__main__':main()
