from preview import *
from PIL import ImageFilter
from film import font
dest=out/'Review'
# Offscreen product views, illuminated by the same softboxes as the hand performance.
def display(st,m,z):
    im=st.render(0,before[0]+np.array([-370.,-350.,0.],'f'),m,1.)
    depth=np.frombuffer(st.depth.read(),dtype='f').reshape(st.hi[1],st.hi[0])[::-1]
    a=Image.fromarray(((depth<.999999)*255).astype('u1')).resize((st.W,st.H),Image.Resampling.LANCZOS)
    img=Image.fromarray(im).convert('RGBA');img.putalpha(a)
    rect=a.getbbox()
    return img.crop(rect) if rect else img
def capture(rot,prev=False):
    st=s.Stage(2464,1386,1.35)
    a=np.tile(np.eye(4),(6,1,1))
    a[:4,:3,:3]=np.eye(3)*1.e-5
    a[0,:3,3]=[0,-38,13]
    target=np.array([0.,0.,4.48 if not prev else 3.96])
    a[4]=M(r('xyz',rot),-r('xyz',rot)@target)
    if prev:
        a[4]=a[4]@invert(rest)@M(pos=[9,0,0])
        s.objs[4]=saved[1]
    a[5]=view(np.array([-13.,-13.,1.4]),np.zeros(3))
    im=display(st,a,0)
    if prev:s.objs[4]=Decor()
    return im
def card():
    H=1290;W=2100
    y,x=np.mgrid[:H,:W];glow=np.exp(-((x-1360)/770)**2-((y-595)/626)**2)*.96+np.exp(-((x-290)/600)**2-((y-700)/880)**2)*.34
    canvas=Image.fromarray((np.array([11,17,24])+glow[:,:,None]*[40,49,55]).astype('u1')).convert('RGBA')
    ink='#f4f7fa';teal='#91dfcc';light='#98aebf'
    def paste(im,x,y,h):
        im=im.resize((round(im.width*h/im.height),h),Image.Resampling.LANCZOS)
        ul=(int(x-im.width/2),int(y-im.height/2))
        shadow=Image.new('RGBA',canvas.size)
        shadow.paste((0,0,0,135),(ul[0]+26,ul[1]+29,ul[0]+26+im.width,ul[1]+29+h),im.getchannel('A'))
        canvas.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(32)))
        canvas.alpha_composite(im,ul)
    d=ImageDraw.Draw(canvas)
    d.text((87,57),'FPSGAME    /    DE-50X    +    V9      •      R5.2',font=font('consolab.ttf',32),fill=teal)
    d.text((83,108),'换弹道具  /  外观调整',font=font('msyhbd.ttc',52),fill=ink)
    d.text((2010,139),'GRAPHITE     /     4K PBR',font=font('consola.ttf',29),fill=light,anchor='rm')
    d.line((85,205,2010,205),fill='#435661',width=2)
    d.line((1080,268,1080,1167),fill='#4b5c64',width=1)
    original=capture([0,0,10],True);result=capture([0,0,10]);detail=capture([9,18,-8])
    paste(original,296,1030-589/2,589);paste(result,792,1030-725/2,725)
    paste(detail,1555,674,840)
    d=ImageDraw.Draw(canvas)
    for xpos,q,color in [(296,'R5.1   /   原版',light),(792,'R5.2   /   新版',teal),(1555,'R5.2   /   侧面细节',ink)]:
        d.text((xpos,1148),q,font=font('msyhbd.ttc',32),anchor='mm',fill=color)
    canvas.convert('RGB').save(dest/'Prop.jpg',quality=97,subsampling=0)
    canvas.thumbnail((1140,720));canvas.convert('RGB').save(out/'asset.jpg',quality=95)
if __name__=='__main__':card()
