from anatomy import *
from PIL import Image
import cv2
de='de' in sys.argv
def setup(W,H,ss=1.15):
    if de:
        sys.path.insert(0,str(here5.parent/de_work.name))
        sys.path.remove(str(here5.parent/'NightjarN9_20261217'))
        import skin10 as sk
        sk.change(True)
        st=sk.ReviewStage(W,H,ss,90.)
        return lambda p,m,a,i,key,modern=True:st.draw(p.astype('f'),m)
    from stage import Stage
    st=Stage(W,H,ss)
    from skin5 import show5
    def draw(p,m,a,i,key,modern=True):
        show5(modern)
        return st.frame(p.astype('f'),m,a['empty'][i],86,key)
    return draw
def track(a,ids,W,H):
    m=a['actors'][ids].astype('d')
    camera=inv(m[:,5 if de else 12])
    p=a['bones'][ids][:,chain][:,:,:3,3].mean(1)
    p=mv(camera[:,:3,:3],p)+camera[:,:3,3]
    length=H*2/(3*np.tan(np.radians(45 if de else 43)))
    return np.stack([W*.5-length*p[:,0]/p[:,2],H*.5+length*p[:,1]/p[:,2]],1)
def crop(img,xy,w,h):
    x,y=np.maximum(np.minimum(np.rint(xy-[w/2,h/2]).astype(int),[img.shape[1]-w,img.shape[0]-h]),0)
    return img[y:y+h,x:x+w]
def test():
    w,h=2688,1512
    draw=setup(w,h,1.12)
    rows=[]
    for key,i in ([('de',600),('de',506)] if de else [('inspect_empty',124),('inspect',156)]):
        a=eagle() if de else previous(key)
        xy=track(a,[i],w,h)[0];print(key,xy)
        m=a['actors'][i].astype('d')
        before=a['p'][i] if de else deform(a['bones'][i:i+1].astype('d'))[0]
        row=[]
        for v in range(-1,3):
            p=before.copy()
            if v>=0:
                if de:p[zone]=pose50(a,i,v)
                else:
                    b,u,delta=pose9(a,v)
                    p[zone]=skin(skin_matrix(b[i].astype('d')),ref[zone]+delta*u[i])
            img=draw(p,m,a,i,key)
            row.append(cv2.resize(crop(img,xy,576,496),(432,372),interpolation=cv2.INTER_AREA))
        rows.append(np.hstack(row))
    Image.fromarray(np.vstack(rows)).save(work/('test50.jpg' if de else 'test9.jpg'),quality=96)
if __name__=='__main__':test()
