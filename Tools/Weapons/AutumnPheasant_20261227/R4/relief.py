"""Single-source hard-surface microrelief. All coordinates use the two registered plate charts."""
from paths import *
import cv2 as cv,numpy as np,json,hashlib
from PIL import Image
cv.setNumThreads(6)
N=4096
def sat(x):return np.clip(x,0.,1.)
def soft(x):
    t=sat(x);return t*t*(3-2*t)
def blur(a,s):return cv.GaussianBlur(a,(0,0),s)
def norm8(x):return (sat(x)*255+.5).astype('u1')
def rgba(dst,arr):
    if arr.ndim==3:arr=arr[:,:,::-1]
    if not cv.imwrite(str(dst),np.ascontiguousarray(arr),[cv.IMWRITE_PNG_COMPRESSION,3]):raise IOError(dst)
def horizon(h):
    # Horizon occlusion integrated over 32 azimuths. h is in texel units.
    out=np.zeros_like(h)
    for i in range(32):
        az=np.pi*i/16
        peak=np.zeros_like(h)
        for r in (2,5,11,23,45):
            u=int(np.round(np.cos(az)*r));v=int(np.round(np.sin(az)*r))
            delta=np.roll(h,(u,v),axis=(1,0))-h-.28
            np.maximum(peak,delta/np.hypot(u,v),out=peak)
        out+=peak*peak/(1.+peak*peak)
    return sat(1.-out/32.)
def main():
    rng=np.random.default_rng(1128)
    filename=SOURCE/'Pheasant.png'
    rgb=np.asarray(Image.open(filename).convert("RGB"),'f')/255.
    ih,iw=rgb.shape[:2]
    print('source size',iw,ih,flush=True)
    # 40 artwork texels per reference unit, y up. Lower half is the near face.
    a=np.arange(4096,dtype='f')[None,:]+.5;b=np.arange(2048,dtype='f')[:,None]+.5
    x=(a-2048)/39+609.5; z=(b-1024)/39+42.61
    q=(z-42.61)/20.84
    right=22.0-np.sqrt(np.maximum(x-638.58,0)**2+((z-42.61)*22/20.84)**2)
    left=4.6-np.sqrt(np.maximum(563.-x,0)**2+np.maximum(abs(z-42.61)-16.24,0)**2)
    edge=np.minimum(np.where(x<594,left,right),20.84-abs(z-42.61))
    taper=soft((x-625)/31)
    xx=(x-561.4+taper*2.55*q*q)/96.65
    yy=.5-(z-42.61)/37.91
    art=cv.remap(rgb,(xx*iw-.5).astype('f'),np.broadcast_to(yy*ih-.5,xx.shape).copy(),cv.INTER_CUBIC,borderMode=cv.BORDER_CONSTANT)
    bright=art[:,:,0]*.39+art[:,:,1]*.47+art[:,:,2]*.14
    # Compressed lighting range. The image is a key for membership and local detail, not painted lighting.
    cover=soft((bright-.032)/.100)*soft((edge-2.24)/.61)
    key=soft(((art[:,:,0]-art[:,:,2])/(.07+bright)-.063)/.136)
    gold=blur(cv.morphologyEx(key,cv.MORPH_CLOSE,np.ones((7,7),np.uint8)),1.5)*cover
    gold=np.where((x<575)|(x>651),0,gold)
    dist=cv.distanceTransform((cover>.47).astype('u1'),cv.DIST_L2,5)
    feather=sat(bright*1.09)
    sculpt=blur(feather,4.2)
    contour=.58*soft(dist/13)+.42*soft(dist/64)
    body=blur(gold,22)
    # Multiple scale relief separates the curved field, the bird, veins and tiny cuts.
    large=cover*(.074+.27*contour+.19*sculpt)+body*.115
    details=(feather-sculpt)*.195+(feather-blur(feather,1.75))*.055
    chiselled=.218+large+cover*details-.078*blur(cover,3.3)*(1.-cover)
    beaded=np.exp(-((edge-1.02)/.16)**2)
    undercut=np.exp(-((edge-2.09)/.125)**2)
    wire=np.exp(-((edge-1.67)/.102)**2)
    rim=soft((2.02-edge)/.55)*soft((edge+.28)/.78)
    edge_mask=soft((edge+.38)/.7)
    # Hammered field, subtle wear and cut-edge response are computed in the same chart.
    grain=rng.standard_normal(cover.shape,dtype='f')
    hammer=blur(grain,1.27)*4.45
    h=chiselled+.195*rim+.063*beaded-.063*undercut+.047*wire
    h=h+.009*hammer*(1.-cover)+.0038*grain
    h=.218+edge_mask*(blur(sat(h),.78)-.218)
    # Avoid identifying the microcuts as holes in the metal.
    gold=sat(gold+wire*.91)
    support=soft((edge-1.45)/.52)
    shadow=horizon(h*20.2)
    ao=blur(np.maximum(.18,shadow),.69)
    print('height + horizon',float(h.min()),float(h.max()),flush=True)
    cavity=blur(h,2.6)-h
    convex=sat(-cavity*8.5)
    foil=soft((cover-.16)/.75)
    fresh=sat(.61*foil+.24*convex+.26*rim)
    line=blur(grain,3.4)*6
    metal= .978-.12*(1.-ao)-.05*(1.-cover)*support
    # Sulphide retained in burin cuts, including the eye, collar, wing quills and tail bars.
    cut=cover*sat((.64*blur(feather,6)+.36*.54-feather)*3.2+.65*(.41-feather))
    burn=cover*soft((.47-feather)*3.5)
    base=np.zeros((*h.shape,3),'f')
    for c,(ground,high,gilt) in enumerate(((100.,202.,229.),(98.,199.,176.),(91.,186.,95.))):
        silver=ground+fresh*(high-ground)+27*rim+38*convex-19*undercut
        silver+=support*(22*(feather-sculpt)+18*(sculpt-.32)*cover)
        silver+=np.where(edge<0,71,0)
        silver-=18.*(1.-cover)*support
        shade=silver*(1-gold)+gold*(gilt+8.*convex+39*(feather-.59))
        shade*=1.-.47*cut-.27*burn
        shade-=cover*15.*(1.-convex)
        base[:,:,c]=np.clip(shade*(.84+.16*ao)+1.82*grain+1.8*line,3,247)
    rough=.44-.118*fresh-.073*rim-.067*gold-.042*convex+.035*hammer+.014*grain+.085*(1-ao)
    rough=np.where(edge<0,.287+.015*grain,rough)
    rough+=.085*cut+.04*burn
    metal-=.16*cut
    mx=sat(.16*rim+.05*gold)
    ids=np.where((gold>.48)[:,:,None],[243,185,64],np.where(((cover>.22)|(edge<2.1))[:,:,None],[201,210,219],[69,72,81])).astype('u1')
    tex=MASTER/'Textures'/'Chase';tex.mkdir(exist_ok=True,parents=True)
    def put(k,near):
        # Reverse chart's U is reversed. Tangent X sign must be reversed too.
        far=near[:,::-1].copy()
        if k.startswith('Normal'):far[:,:,0]=255-far[:,:,0]
        rgba(tex/('AP_Chase_'+k+'_4K.png'),np.vstack([far[::-1],near[::-1]]))
    put('BaseColor',base.astype('u1'));put('Roughness',norm8(rough));put('Metallic',norm8(metal));put('Coat',norm8(mx))
    put('AO',norm8(ao));put('ORM',norm8(np.dstack([ao,rough,metal])))
    put('MaterialID',ids);put('Height16',(h*65535+.5).astype('u2'))
    put('Curvature',norm8(.5-cavity*4.8))
    calc=blur(h,1.03)
    dx,dy=[cv.Sobel(calc,cv.CV_32F,k,1-k,ksize=3,scale=1./8)*20.2 for k in (1,0)]
    nor=np.dstack([-dx,-dy,np.ones_like(h)])
    nor/=np.linalg.norm(nor,axis=2,keepdims=True)
    put('NormalGL',norm8(.5+.5*nor));nor[:,:,1]*=-1;put('NormalDX',norm8(.5+.5*nor))
    rgba(HEIGHT/'Plate_Height16.png',(h[::-1]*65535+.5).astype('u2'))
    rgba(HEIGHT/'Plate_Gold.png',norm8(gold[::-1]))
    rgba(HEIGHT/'Plate_MasterMask.png',norm8(cover[::-1]))
    np.save(WORK/'plateH.npy',h)
    # Correspondence between the quantized output height and its unquantized field.
    rr=cv.imread(str(HEIGHT/'Plate_Height16.png'),-1)[::-1].astype('f')/65535
    corr,offset=cv.findTransformECC(cv.resize(h,(1024,512)),cv.resize(rr,(1024,512)),np.eye(2,3,dtype='f'),cv.MOTION_TRANSLATION,(3,20,1e-6))
    stats=dict(source=filename.name,source_px=[iw,ih],native_height_chart=[4096,2048],sampler='one field, two facing charts',horizon_directions=32,
       quantization_ECC=float(corr),quantization_offset_px=(4*offset[:,2]).tolist(),height_max=float(h.max()),height_min=float(h.min()),original_sha256=hashlib.sha256(filename.read_bytes()).hexdigest())
    (MASTER/'Relief.json').write_text(json.dumps(stats,indent=2))
    print(stats)
if __name__=='__main__':main()
