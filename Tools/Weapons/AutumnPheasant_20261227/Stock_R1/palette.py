"""Single tiled finish atlas for the new metallic, polymer and textile parts."""
from paths725 import *
FINISH=[
 ('Graphite satin',(.071,.087,.105),.89,.305,0,448),
 ('Black chrome',(.018,.024,.032),.85,.23,448,768),
 ('Smoked titanium',(.21,.245,.276),.89,.307,768,1216),
 ('Satin champagne',(.83,.42,.102),.936,.23,1216,1536),
 ('Polished silver',(.51,.565,.62),.97,.18,1536,1728),
 ('Recess',(.004,.006,.009),.35,.435,1728,1920),
 ('Rubber',(.014,.018,.022),.04,.53,1920,2112),
 ('Moulded suede',(.036,.043,.052),.025,.565,2112,2368),
 ('Shoulder rubber',(.021,.026,.032),.025,.415,2368,2720),
 ('Obsidian twill',(.044,.054,.069),.51,.299,2720,3136),
 ('Oil walnut',(.141,.035,.009),.02,.235,3136,4096)]
def bake():
    import numpy as np,cv2
    rng=np.random.default_rng(7254)
    dst=OUT/'Textures';dst.mkdir(exist_ok=True)
    n=4096;bc=np.empty((n,n,3),'uint8');orm=bc.copy();norm=bc.copy()
    for k,(key,c,m,r,y0,y1) in enumerate(FINISH):
        h=y1-y0;q=slice(n-y1,n-y0)
        a=rng.standard_normal((h,n),dtype='f')
        g=cv2.resize(rng.standard_normal((13,54),dtype='f'),(n,h),interpolation=cv2.INTER_CUBIC)
        band=cv2.GaussianBlur(a,(29,1),6)*4.6
        albedo=np.ones((h,n,1),'f')*np.asarray(c,dtype='f')
        if k<6:
            scale=1+.02*g+.019*band+.006*a
            bump=band*.026+.004*a
        elif k<9:
            b=cv2.GaussianBlur(a,(5,5),.85)
            scale=1+g*.045+b*.13
            bump=.16*b+.03*a
        elif k==9:
            y,x=np.mgrid[0:h,0:n].astype('f')
            weave=np.sin(.36*(x+y))*np.cos(.36*(y-x))
            bump=.17*weave
            scale=1+.61*weave+.055*g
        else:
            y,x=np.mgrid[0:h,0:n].astype('f')
            v=y+31*np.sin(x*.0028+y*.008)+12*g+13*np.sin(x*.0061+.005*y)
            grain=np.sin(v*.145)+.34*np.sin(v*.59)+.63*np.sin(v*.042+g)
            scale=np.exp(.37*grain+.149*band+.25*g)
            bump=band*.035+grain*.029
        val=np.clip(albedo*scale[:,:,None],0,1)
        bc[q]=(255*np.where(val<=.0031308,12.92*val,1.055*val**(1/2.4)-.055)).clip(0,255)
        orm[q,:,0]=255;orm[q,:,1]=((r+g*.017+band*.011+a*.008)*255).clip(7,240);orm[q,:,2]=round(m*255)
        gy,gx=np.gradient(bump)
        v=np.stack([-gx,gy,np.ones_like(gx)],axis=2)
        norm[q]=((v/np.linalg.norm(v,axis=2,keepdims=True)*.5+.5)*255).clip(0,255)
    for k,x in [('BaseColor',bc),('NormalDX',norm),('ORM',orm)]:
        if not cv2.imwrite(str(dst/('T_725_Furniture_'+k+'.png')),x[:,:,::-1]):raise RuntimeError(k)
if __name__=='__main__':bake()
