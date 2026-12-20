from pose import *
from stage16 import Stage,ctx
from PIL import Image,ImageDraw
def side(a,center=[0.,27.,3.],view=[-32.,-5.,-9.]):
    look=unit(-np.array(view));x=unit(np.cross(look,[0,0,1.]));y=np.cross(x,look)
    return a[0]@mat(np.stack([x,y,-look],1),np.array(center)+view)
def frame(st,v,f,k,i,cam=None):
    d=make(v,f,k)
    a=d['actors'][i];p=m.deform(d['bones'][i:i+1].astype('d'))[0]
    mag='drum' if k.endswith('_drum') else 'ext' if k.endswith('_ext') else 'std'
    return Image.fromarray(st.frame(p,a,61 if cam else (65 if k=='aim_idle' else 78),side(a,*cam) if cam else None,v,f,mag,d['vis_mag'][i]))
if __name__=='__main__':
    print(ctx.info['GL_RENDERER'],flush=True)
    st=Stage(560,315,1.26)
    im=Image.new('RGB',(1680,315*4))
    for j,v in enumerate(variants):
        for i,(f,k,z,cam) in enumerate([('base','idle',1,None),('base','aim_idle',5,None),('angled','idle',0,([0,27,1],[-31,-6,-7])),('vertical','idle',1,None)]):
            pic=frame(st,v,f,k,z,cam); im.paste(pic,(560*j,315*i))
    im.save(W/'stage.jpg',quality=94)
