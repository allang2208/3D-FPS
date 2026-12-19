"""Render matching before/after samples in the source lens, without changing camera transforms."""
from library import *
from stage import Stage
from PIL import Image,ImageDraw,ImageFont
import cv2
from scipy.ndimage import gaussian_filter1d
class Detail:
    def __init__(self,w=1408,ss=1.35):
        self.w=w;self.h=w*9//16
        self.st=Stage(self.w,self.h,ss)
        self.frames={}
    def draw(self,k,i,a):
        m=a['actors'][i].astype('d')
        fov=86 if 'inspect' in k else 77
        p=deform(a['bones'][i:i+1].astype('d'))[0]
        return self.st.frame(p,m,a['empty'][i],fov,k)
    def crop(self,k,i,a,c=(.5,.5),box=(.45,.45)):
        img=self.draw(k,i,a)
        x,y=c[0]*self.w,c[1]*self.h;w=int(box[0]*self.w);h=int(box[1]*self.h)
        X=int(np.clip(x-w/2,0,self.w-w));Y=int(np.clip(y-h/2,0,self.h-h))
        return img[Y:Y+h,X:X+w]
def sheet(views,name,fn=oldclip,cols=3,W=400,H=260,res=1280):
    book=Image.new('RGB',(cols*W,H*((len(views)+cols-1)//cols)),(10,16,23))
    det=Detail(res);font=ImageFont.truetype('C:/Windows/Fonts/consola.ttf',15)
    for j,(k,i,x,y,span) in enumerate(views):
        a=fn(k)
        box=(span,span*16/9*H/W)
        p=det.crop(k,i,a,(x,y),box);im=Image.fromarray(cv2.resize(p,(W,H),interpolation=cv2.INTER_AREA))
        dr=ImageDraw.Draw(im);dr.text((5,3),k+' / '+str(i)+'f',font=font,fill='#edf6ff',stroke_width=2,stroke_fill='#16212c')
        book.paste(im,(j%cols*W,j//cols*H))
    book.save(work/name,quality=97)
focus=[('idle',1,.52,.71,.35),('ads_in',13,.5,.64,.36),('aim_idle',2,.5,.64,.36),('inspect',156,.51,.46,.33),('inspect_empty',124,.51,.45,.33),('inspect',412,.68,.54,.49),('inspect_empty',288,.29,.60,.41),('inspect_empty',320,.35,.63,.36),('inspect_empty',340,.33,.65,.4)]
if __name__=='__main__':sheet(focus,'reference.jpg')
