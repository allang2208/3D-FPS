"""Render matched close crops from the evaluated scene and original camera, without changing the animation."""
from paths import *
import screen
from screen import Scene,Image,ImageDraw,ImageFont,np
def zoom(sc,f,r,cam):
    return sc.draw(f,cam, r)
def centre(sc,f,actual=True):
    root=sc.M[f,57];focus=(root@np.array([.1086,0,.058,1]))[:3]
    eye=sc.C[f,:3,3].astype('d')
    if not actual:eye=focus+root[:3,:3]@np.array([.216,-.038,.072])
    back=screen.unit(eye-focus)
    horizontal=screen.unit(np.cross(sc.C[f,:3,1],back));up=np.cross(back,horizontal)
    cam=np.eye(4);cam[:3,3]=eye;cam[:3,:3]=np.stack([horizontal,up,back],axis=1)
    return cam
def title(board,x,y,label,size=26,col='#eae6dd',bold=False):
    f=ImageFont.truetype('C:/Windows/Fonts/msyhbd.ttc' if bold else 'C:/Windows/Fonts/msyh.ttc',size)
    ImageDraw.Draw(board).text((x,y),label,font=f,fill=col,anchor='lm')
if __name__=='__main__':
    current=Scene(780,620,4)
    f=622
    cam=centre(current,f)
    cmp=Image.new('RGB',(1566,704),'#121d24')
    cmp.paste(Image.fromarray(zoom(current,f,17.,cam)),(786,0))
    title(cmp,28,660,'R5    原版',29,'#a5bac4',True)
    title(cmp,815,660,'R6    新版',29,'#e7be83',True)
    title(cmp,1328,660,'同机位   /   F0622',22)
    gallery=Image.new('RGB',(2352,704),'#121d24')
    for i,(key,frame) in enumerate([('空仓',622),('单发保留',389),('双发就位',720)]):
        gallery.paste(Image.fromarray(current.draw(frame,centre(current,frame),17)),(i*786,0))
        title(gallery,i*786+24,660,key,31,'#edc78e',True)
        title(gallery,i*786+621,660,'F%04d'%frame,24)
    gallery.save(MOV/'Pocket_States.png')
    current.ctx.release()
    screen.WORK=BASE/'R5';screen.SRC=STATIC
    old=Scene(780,620,4)
    cmp.paste(Image.fromarray(zoom(old,f,17.,cam)),(0,0))
    cmp.save(MOV/'Pocket_Before_After.png')
