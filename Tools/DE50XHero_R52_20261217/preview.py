from base import *
import stage as s
from PIL import Image,ImageDraw,ImageFont
tex=[s.color(out/'Rig'/'Maps'/('T_AW52_'+b+'.png')) for b in ['BaseColor','NormalGL','ORM']]
class Decor:
    def __init__(self):
        me=np.load(out/'Shell.npz')
        data=np.column_stack((me['co'][me['vi']],me['norm'],me['uv'])).astype('f')
        self.buf=s.ctx.buffer(data)
        self.zvao=s.ctx.vertex_array(s.zprog,[(self.buf,'3f 20x','pos')])
        self.vao=s.ctx.vertex_array(s.prog,[(self.buf,'3f 3f 2f','pos','no','uv')])
    def paint(self):
        for i,t in enumerate(tex):t.use(i)
        s.prog['kind'].value=1;self.vao.render()
saved=s.objs[3:5];s.objs[3:5]=[Decor()]*2
def load(name):
    d=np.load(out/(name+'.npz'))
    return d['p'],d['m']
def sheets(named,idxs,tag,width=480,ncol=3):
    a,b=load(named);h=width*9//16
    st=s.Stage(width,h,1.5)
    sheet=Image.new('RGB',(ncol*width,h*((len(idxs)+ncol-1)//ncol)))
    for j,i in enumerate(idxs):
        im=Image.fromarray(st.render(i,a[i],b[i],near=8.))
        ImageDraw.Draw(im).text((9,8),str(i),fill='white')
        sheet.paste(im,(j%ncol*width,j//ncol*h))
    sheet.save(out/(tag+'.jpg'),quality=94)
if __name__=='__main__':
    if len(sys.argv)>1:
        name=sys.argv[1]
        p,m=load(name)
        if len(sys.argv)>2:sheets(name,list(map(int,sys.argv[2:])),name+'_sheet')
        else:
            st=s.Stage(512,288,1.65)
            views(st,p,m,[0],name+'_idle')
            views(st,p,m,[1],name+'_grip',3)
