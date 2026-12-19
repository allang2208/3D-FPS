"""Crop both evaluated views at the same frame and same projective centre. The focal length is fixed."""
from films10 import *
from audio10 import makegif
from scipy.ndimage import gaussian_filter1d
shots=work/'Show'
def build():
    a=np.load(w9/'inspect/evaluated.npy','r')
    b=np.load(work/'inspect/evaluated.npy','r')
    data=np.load(w9/'inspect.npz');bone=data['bones'];m=data['m']
    align=inv(m[:,5])@bone[:,index['index_02_r']]
    focus=align[:,:3,3]
    focus=gaussian_filter1d(focus,2.3,axis=0)
    base=Image.new('RGB',(1536,810),dark)
    draw=ImageDraw.Draw(base)
    for k,(tag,name,col) in enumerate([('R9','调整前',amber),('R10','右食指精修',mint)]):
        x=k*768
        draw.rounded_rectangle((x+32,26,x+39,65),3,fill=col)
        draw.text((x+57,45),tag+'   /   '+name,font=font('msyhbd.ttc',30),fill=white,anchor='lm')
    draw.text((1498,45),'DE-50X     •     V9',font=sm,fill=dim,anchor='rm')
    draw.text((32,768),'普通检视   ·   同机位局部对照',font=note,fill=white,anchor='lm')
    draw.text((1504,768),'INSPECT     /     FPV',font=sm,fill=dim,anchor='rm')
    enc=Encoder('Index_Compare',1536,810)
    stage=ReviewStage(3840,2160,1.05,90.)
    for i in list(range(504,686,2)):
        cx,cy,cz=focus[i]
        x=int(np.clip(1920-1440*cx/cz-384,0,3840-768))
        y=int(np.clip(1080+1440*cy/cz-320,0,2160-640))
        page=base.copy()
        for j,data in enumerate([a,b]):
            change(j==1)
            tile=stage.draw(data[i],m[i])[y:y+640,x:x+768]
            page.paste(Image.fromarray(tile),(768*j,88))
        d=ImageDraw.Draw(page);d.line((768,88,768,727),fill='#283746',width=3)
        d.text((768,768),'%5.3f s'%(i/180),font=num,anchor='mm',fill=mint)
        if i in [548,600,672]:page.save(shots/('Index_%04d.jpg'%i),quality=98,subsampling=0)
        enc.send(np.asarray(page))
        enc.send(np.asarray(page))
    enc.end()
    shutil.copyfile(dest/'Index_Compare.mp4',shots/'Index_Compare.mp4')
    makegif('Index_Compare','Index_Compare',1056,25)
if __name__=='__main__':build()
