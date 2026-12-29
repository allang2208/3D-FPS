"""Visual contact check from the actual equipped UE triangles (not a gameplay screenshot)."""
from survey import *
from PIL import Image,ImageDraw,ImageFont
import cv2
def view(token,which,scale=4,other_side=False):
    folder,lines,mesh,origin=bundle(token,'Input' if which=='Design' else which)
    frame=frames[origin];step=1./scale
    w=178*scale;h=110*scale
    # Each camera ray sees the nearest rendered surface. Pixel coordinates
    # are in the original presentation frame for a like-for-like overlay.
    def render(surfaces):
        depth=np.full((w,h),-100,'f')
        for p,f in surfaces:
            pts=p[:,[0,2,1]].copy()
            if not other_side:pts[:,2]*=-1
            paint(pts,f,depth,-94.,-32.,step,-38.,38.)
        return depth.T[::-1].copy()
    base=render([(p,f) for _,_,p,f in meshes(token,'Input' if which=='Design' else which)])
    if which=='Design':
        design=json.loads((work/'manifest.json').read_text())
        key=next(k for k,v in design.items() if token in v['cases'])
        with np.load(work/'FBX'/key/'review.npz') as data:
            p=((data['p']-frame['T'])@np.array(frame['R'])/frame['scale']).astype('f')
            f=data['f']
    else:p,f=readmesh(folder/'optic.bin',frame)
    optic=render([(p,f)])
    depth=np.maximum(base,optic);mask=depth> -99
    zgrid=78-(np.arange(h)+1)/scale;xgrid=np.arange(w)/scale-94
    body=(optic>=base)&mask;edge=(optic>=base)&mask&(zgrid[:,None]<13.1)
    background=np.full((h,w,3),[244,247,246],dtype='f')
    color=np.full((h,w,3),[141,157,170],dtype='f')
    color[body]=[50,73,85];color[edge]=[26,124,126]
    if not other_side:
        color[body&((np.hypot(xgrid[None,:]+31.5,zgrid[:,None]-22.8)<8)&(np.hypot(xgrid[None,:]+31.5,zgrid[:,None]-22.8)>7.1))]=[200,77,46]
    d=np.where(mask,depth,-10);dx,dz=np.gradient(d*scale)
    light=(1.+.48*dx+.23*dz)/(1+dx*dx+dz*dz)**.5
    factor=(.60+.44*light+.035*depth.clip(-8,23)/15.)*np.exp(-.14*np.maximum(0,cv2.GaussianBlur(d,(0,0),3.)-d).clip(0,5))
    background[mask]=(color*factor[:,:,None])[mask]
    return Image.fromarray(background.clip(0,255).astype(np.uint8))
def page(tokens,which,label):
    c=Image.new('RGB',(1600,70+((len(tokens)+3)//4)*289),'#e3eaeb')
    d=ImageDraw.Draw(c)
    fn=ImageFont.truetype('C:/Windows/Fonts/msyhbd.ttc',19)
    small=ImageFont.truetype('C:/Windows/Fonts/consola.ttf',14)
    title=ImageFont.truetype('C:/Windows/Fonts/msyhbd.ttc',26)
    d.text((23,14),'HX-10    /    '+{'Final':'R5  装配复核','Input':'原装配','Design':'R5  制作源试装'}[which]+'      ·      '+label,fill='#193041',font=title)
    d.text((1168,24),'UE  LOD0   /   '+('RIGHT' if label.endswith('右侧') else 'LEFT')+'   /   ORTHOGRAPHIC',font=small,fill='#305869')
    for j,k in enumerate(tokens):
        x=12+(j%4)*397;y=61+(j//4)*289
        d.rectangle((x,y,x+384,y+277),fill='#f4f7f6')
        im=view(k,which,4,label.endswith('右侧'))
        c.paste(im.resize((356,220),Image.Resampling.LANCZOS),(x+14,y+49))
        d.text((x+15,y+7),cases[k]['name'],fill='#163344',font=fn)
        subtitle=cases[k]['body'] if cases[k]['body']!='false' else 'Factory'
        if cases[k]['stock']!='false':subtitle+=' / carrier'
        d.text((x+15,y+33),subtitle,fill='#596c79',font=small)
        d.text((x+345,y+9),str(list(cases).index(k)+1).zfill(2),fill='#007e80',font=small)
    return c
def contact(which):
    dest=work/(which+'_views');dest.mkdir(exist_ok=True)
    factory=[k for k in cases if k.endswith('__0')]
    for key,tokens,label in [('Factory',factory,'全枪系'),('Bodies',[k for k in cases if k not in factory],'替换枪身及枪管')]:
        for side in ('左侧','右侧'):
            sheet=page(tokens,which,label+'   /   '+side)
            fn=key+('_left' if side=='左侧' else '_right')
            sheet.save(dest/(fn+'.png'))
            if side=='左侧':sheet.resize((960,int(sheet.height*.6)),Image.Resampling.LANCZOS).save(dest/(fn+'_thumb.png'))
if __name__=='__main__':contact(sys.argv[1])
