"""Contact sheets for the selected preview, generated from animation bone samples."""
from stage import *
from PIL import Image,ImageDraw
import time
folder=WORK/'Review'
folder.mkdir(exist_ok=True)
st=Stage(576,324,1.3)
print('Renderer',ctx.info['GL_RENDERER'],flush=True)
def image(key,t,var,size=20,view=None):
    c=make_clip(key)
    dst,m,_,_=get_clip(c,[min(t,c.duration)],dict(variant=var,capacity=size))
    p=deform(dst)[0]
    cam=None
    if view:
        pos,at=view
        d=unit(np.array(at)-pos)
        x=unit(np.cross(d,[0,0,1]));y=np.cross(x,d)
        cam=m[0,0]@mat(np.stack([x,y,-d],axis=1),np.array(pos))
    return Image.fromarray(st.frame(p,m[0],fov=78.,custom_cam=cam,variant=var,size=size,vis=tuple(mag_is_visible(m[0,0],m[0,j]) for j in (5,6))))
def sheet(keys,name):
    im=Image.new('RGB',(1728,324*len(keys)))
    for x,var in enumerate(('OT','EX','RL')):
        for y,key in enumerate(keys):
            img=image(*key[:2],var,*key[2:])
            im.paste(img,(576*x,324*y))
    im.save(folder/(name+'.jpg'),quality=92)
sheet([('idle',0),('aim_idle',0),('inspect',2.6),('reload_empty',.4),('reload_empty',1.68)],'poses2')
sheet([('super_sprint_loop',.4),('sprint_loop',.4),('draw_first',.9),('reload_empty',2.55),('reload_fast',.80,30)],'more')
sheet([('idle',0,20,([33.,-1.,-10.],[0.,19.,-14.])),('idle',0,20,([-26.,53.,-6.],[0.,30.,-14.])),('reload_empty',.44,30,([33.,-13.,-9.],[0.,-4.,-22.])),('draw_first',.62,20,([30.,7.,2.],[0.,20.,-6.]))],'contact2')
