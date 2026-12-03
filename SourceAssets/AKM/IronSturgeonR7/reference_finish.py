"""Build the registered Red Ridge exterior atlas from the two approved art plates.

The primary lateral UV is (x/2172, 1-(y-240)/543) in the R6 illustration.
The other five strips belong to the crown, folds, reveals, dark return and ruby.
Colour is sRGB. ORM, coat and OpenGL tangent normals are linear data.
"""
import argparse
from pathlib import Path

import cv2 as cv
import numpy as np
from PIL import Image
from scipy.ndimage import distance_transform_edt


REF_W, SOURCE_TOP, VIEW_H = 2172, 240, 543
WIDTH, HEIGHT = 4096, 1024
MAT = ("carbon", "garnet", "copper", "ruby", "pewter", "graphite", "piping")
PALETTE = {
    # dyed base sRGB; linear roughness, metallic, coat strength, coat roughness
    "carbon": ((38, 37, 38), .38, .12, .21, .25),
    "garnet": ((134, 13, 32), .24, .46, .63, .125),
    "copper": ((174, 73, 26), .32, .80, .20, .21),
    "ruby": ((150, 15, 29), .215, .15, .80, .105),
    "pewter": ((119, 113, 110), .30, .87, .17, .21),
    "graphite": ((35, 32, 32), .37, .70, .16, .24),
    "piping": ((162, 19, 34), .235, .54, .66, .14),
}
TOP_EDGE = [(38,402),(48,387),(76,378),(176,350),(346,317),(565,291),(825,273),
            (1090,261),(1400,259),(1790,260),(2059,260),(2068,262),(2132,335)]
BOTTOM_EDGE = [(38,404),(45,419),(63,434),(165,450),(342,466),(525,475),
               (785,483),(1090,487),(1430,489),(1955,488),(2063,487),(2132,410)]
LIP = [(43,402),(73,383),(182,397),(292,366),(523,417),(677,351),(953,381),
       (1039,386),(1101,395),(1194,418),(1483,370),(1543,300),(1657,300),
       (1712,366),(1898,411),(2083,370),(2100,387),(2129,366)]


def smooth(values, radius):
    return cv.GaussianBlur(values, (0,0), radius, borderType=cv.BORDER_REPLICATE)


def stroke(anchors, x):
    px, py = zip(*anchors)
    return np.interp(x, px, py).astype(np.float32)


def polygon(height, points):
    plane = np.zeros((height, REF_W), np.uint8)
    pts = np.int32([(x, y-SOURCE_TOP) for x,y in points])
    cv.fillPoly(plane, [pts], 1)
    return plane.astype(bool)


def masked_mean(values, mask, radius):
    weights = smooth(mask.astype("f"), radius)
    return smooth(values*mask, radius) / np.maximum(weights, .00001)


def outline_mask(rgb, lum):
    """Snap the design outline to its first object edge and exclude floor shadows."""
    height = len(rgb)
    x = np.arange(REF_W)
    top, bottom = stroke(TOP_EDGE,x)-SOURCE_TOP, stroke(BOTTOM_EDGE,x)-SOURCE_TOP
    derivative = cv.Sobel(smooth(lum, 1.1),cv.CV_32F,0,1,ksize=3,scale=.125)
    def snap(guess, sign, radius):
        window = np.arange(-radius,radius+1)[:,None]
        yy = np.clip(guess.astype(int)+window,1,height-2)
        score = sign*derivative[yy,x] - .31*np.abs(window)
        return yy[np.argmax(score,axis=0),x]
    top = snap(top,-1,7) + 2
    bottom = cv.medianBlur(snap(bottom,1,4).astype("f").reshape(1,-1),5)[0] - 2
    rows=np.arange(height)[:,None]
    return (x>=42)&(x<=2127)&(rows>=top)&(rows<=bottom), bottom


def classify(rgb, inside, bottom):
    h=rgb.shape[0]
    r,g,b=rgb.transpose(2,0,1)
    x=np.arange(REF_W)
    y=np.arange(h)[:,None]+SOURCE_TOP
    approx=stroke(LIP,x)
    # The exact lower edge of carbon is the elongated shift from neutral to red.
    red=(r>g*1.48+4)&(r>b*1.36+4)
    hint=(np.abs(y-approx)<17)&red&inside
    has=hint.any(axis=0)
    lip=np.where(has,SOURCE_TOP+hint.argmax(axis=0),approx).astype("f")
    lip=cv.medianBlur(lip.reshape(1,-1),5)[0]
    carbon=(y<lip)&inside
    # Behind the scarlet piping the last woven leaf turns DOWN over the
    # copper. The lower outline of the leaf and the red highlight are separate.
    underleaf=polygon(h,[(1709,362),(1817,384),(1898,401),(2084,364),
                         (2129,341),(2129,407),(2103,424),(1950,450),
                         (1928,448),(1884,434),(1804,405),(1720,377)])
    carbon |= underleaf & inside
    graphite=(y>bottom[None,:]+SOURCE_TOP-5)&(~carbon)
    # Recover the complete copper folds using the red-to-yellow hue change.
    copper=((g-b)>np.maximum(6,(r-b)*.19))&(r>g*1.17)&(r>24)
    copper=cv.medianBlur(copper.astype("uint8"),3).astype(bool)
    copper &= inside & ~carbon & ~graphite
    ruby=polygon(h,[(1494,394),(1549,313),(1650,313),(1703,393),(1653,477),(1547,477)])
    little_ruby=polygon(h,[(1789,434),(1803,406),(1830,406),(1846,434),(1830,461),(1804,461)])
    pewter=polygon(h,[(1712,435),(1730,403),(1765,403),(1782,434),(1766,464),(1731,464)])
    graphite |= polygon(h,[(1483,393),(1540,302),(1660,303),(1711,392),(1659,483),(1541,482)])&~ruby
    graphite |= polygon(h,[(1707,435),(1728,399),(1768,399),(1787,434),(1767,468),(1726,468)])&~pewter
    piping=(x>1010)&(x<2080)&(y>=lip-1)&(y<lip+6)&red
    classes=np.full((h,REF_W),MAT.index("garnet"),np.uint8)
    for name,mask in (("copper",copper),("graphite",graphite),("carbon",carbon),
                      ("piping",piping),("ruby",ruby|little_ruby),("pewter",pewter)):
        classes[mask] = MAT.index(name)
    return classes


def registered_maps(art):
    # The last hundred rows are deliberate bleed under the object's lower silhouette.
    rgb=art[SOURCE_TOP:SOURCE_TOP+290].astype("f")
    lum=rgb@np.float32([.27,.54,.19])
    inside,bottom=outline_mask(rgb,lum)
    ids=classify(rgb,inside,bottom)
    z=np.zeros(lum.shape,"f")
    base=np.zeros_like(rgb)
    orm=np.zeros_like(rgb)
    coat=np.zeros_like(rgb)
    height=np.zeros_like(lum)
    for key,name in enumerate(MAT):
        mask=inside&(ids==key)
        dye,rough,metal,clear,clear_rough=PALETTE[name]
        # The red channel carries much more grain information than luma on ruby lacquer.
        val=rgb[:,:,0] if name in ("garnet","ruby","piping","copper") else lum
        local=masked_mean(val,mask,1.4)
        ribbon=masked_mean(val,mask,5.0)
        broad=masked_mean(val,mask,26)
        pivot=np.median(broad[mask])
        fine=np.clip(np.log((val+13)/(local+13)),-1.55,1.40)
        strand=np.clip(np.log((local+15)/(ribbon+15)),-1.05,1.20)
        relief=np.clip(np.log((ribbon+17)/(broad+17)),-1.1,1.30)
        shading=np.clip(np.log((broad+22)/(pivot+22)),-1.2,1.2)
        if name=="carbon":
            gain=np.exp(.53*fine+.43*strand+.35*relief+.13*shading)
            detail=.55*fine+.43*strand+.12*relief
        else:
            micro,medium=(.32,.27) if name=="ruby" else (.18,.17)
            gain=np.exp(micro*fine+medium*strand+.29*relief+.23*shading)
            detail=(.095*fine+.045*strand) if name=="ruby" else (.037*fine+.024*strand)
        # Preserve the colour of the pigments while discarding neutral softbox reflections.
        colour=gain[...,None]*np.array(dye,dtype="f")
        if name in ("garnet","copper","ruby","piping"):
            hue=np.clip((rgb[:,:,1]-rgb[:,:,2])/(rgb[:,:,0]+24),-.3,.45)
            colour[:,:,1] *= 1+.17*hue
            colour[:,:,2] *= 1-.11*hue
        # Keep continuously varying pigment and small imperfections; a discrete
        # material mask must not introduce a flat-coloured border at a sheet edge.
        neutral=np.min(rgb,axis=2)
        peak=np.max(rgb,axis=2)
        original=rgb
        if name not in ("carbon","pewter","graphite"):
            reflected_white=np.maximum(neutral-peak*.33,0)
            original=np.clip(rgb-reflected_white[...,None]*.55,2,245)
        retained={"carbon":.41,"garnet":.64,"copper":.63,"ruby":.74,
                  "piping":.69,"graphite":.57,"pewter":.56}[name]
        base[mask]=np.clip((1-retained)*colour[mask]+retained*original[mask],2,247)
        roughness=np.clip(rough-.035*fine-.032*strand-.016*relief,.11,.63)
        occ=np.clip(.985+.055*np.minimum(relief,0)+.024*np.minimum(fine,0),.87,1)
        for dest,values in ((orm,(occ,roughness,metal+z)),(coat,(clear+z,clear_rough-.012*strand,z))):
            dest[mask]=np.stack(values,axis=2)[mask]*255
        # Let the real geometry handle panel steps; tangent normals only describe the finish.
        edge=cv.distanceTransform(mask.astype("uint8"),cv.DIST_L2,3)
        height[mask]=(detail*np.clip((edge-1)/2.8,0,1))[mask]
    _,indices=distance_transform_edt(~inside,return_indices=True)
    idx=tuple(indices)
    return [base[idx], orm[idx], coat[idx], height[idx], ids[idx]]


def seamless_sample(patch):
    """Blend the source patch at its wrap; never mirror diagonal fibres into a chevron."""
    result=patch.astype("f")
    for axis in (0,1):
        p=np.swapaxes(result,0,axis)
        pad=min(24,p.shape[0]//6)
        result=p[pad:].copy()
        weight=np.linspace(0,1,pad,dtype="f")[:,None]
        weight=weight*weight*(3-2*weight)
        result[-pad:]=p[-pad:]*(1-weight)+p[:pad]*weight
        result=np.swapaxes(result,0,axis)
    return result


def micro_samples(closeup, h):
    crop=closeup[557:697,108:655].astype("f")@np.float32([.27,.54,.19])
    coarse=smooth(crop,9)
    relief=np.clip(np.log((crop+13)/(coarse+13)),-1.35,1.35)
    texture=seamless_sample(relief)
    yy,xx=np.mgrid[:h,:WIDTH].astype("f")
    # Small continuous, periodic shifts break up long repeats along the return faces.
    s=xx*.90+14*np.sin(yy/72)+6*np.sin(xx/493+yy/89)
    t=yy*1.65+8*np.sin(xx/118)+5*np.sin(xx/313)
    # Reduce the indices before interpolation: otherwise some OpenCV backends
    # clamp distant repeated samples to a constant even with BORDER_WRAP.
    s=np.mod(s,texture.shape[1]).astype("f")
    t=np.mod(t,texture.shape[0]).astype("f")
    return cv.remap(texture,s,t,cv.INTER_CUBIC,borderMode=cv.BORDER_WRAP)


def build(primary,closeup,directory):
    rgb=np.asarray(Image.open(primary).convert("RGB"))
    macro=np.asarray(Image.open(closeup).convert("RGB"))
    side_base,side_orm,side_coat,side_height,side_mat=registered_maps(rgb)
    xx=(np.arange(WIDTH,dtype="f")+.5)*(REF_W/WIDTH)-.5
    yy=(np.arange(HEIGHT,dtype="f")+.5)*(VIEW_H/HEIGHT)-.5
    sx,sy=np.meshgrid(xx,yy)
    def mapped(a,method=cv.INTER_LINEAR):
        return cv.remap(a,sx,sy,method,borderMode=cv.BORDER_REPLICATE)
    base=mapped(side_base,cv.INTER_CUBIC)
    orm=mapped(side_orm)
    coat=mapped(side_coat)
    height=mapped(side_height,cv.INTER_CUBIC)
    ids=mapped(side_mat,cv.INTER_NEAREST)
    macro_weave=micro_samples(macro,HEIGHT)
    v=1-(np.arange(HEIGHT,dtype="f")+.5)/HEIGHT
    woven=(ids==MAT.index("carbon")) & (v[:,None]>=.50)
    sub=macro_weave-smooth(macro_weave,1.15)
    height[woven]+=.045*sub[woven]
    base[woven]*=np.exp(.055*sub[woven])[:,None]

    rng=np.random.default_rng(716)
    grain=rng.normal(0,.55,(HEIGHT,WIDTH)).astype("f")
    bands=[("carbon",.327,.495),("garnet",.204,.327),("copper",.132,.204),
           ("graphite",.057,.132),("ruby",-.001,.057)]
    for name,lo,hi in bands:
        rows=(v>lo)&(v<=hi)
        dye,rough,metal,clear,clear_rough=PALETTE[name]
        if name=="carbon":
            relief=macro_weave[rows]
            gain=np.exp(np.clip(relief,-1.25,1.25)*.57)
            n=.73*relief
        else:
            fine=grain[rows]
            waves=.13*np.sin((sx[rows]+sy[rows]*2)*.10)+.18*np.sin(sx[rows]*.43-sy[rows]*.67)
            relief=fine+waves
            gain=np.exp(np.clip(relief,-1.45,1.45)*(.071 if name in ("ruby","copper") else .042))
            n=(.048 if name in ("ruby","copper") else .025)*relief
        base[rows]=gain[...,None]*np.asarray(dye,dtype="f")
        orm[rows, :,0]=255*np.clip(.985+.037*np.minimum(relief,0),.89,1)
        orm[rows, :,1]=255*np.clip(rough-.026*relief,.12,.69)
        orm[rows, :,2]=255*metal
        coat[rows, :,0]=255*clear
        coat[rows, :,1]=255*np.clip(clear_rough-.011*relief,.08,.32)
        coat[rows, :,2]=0
        height[rows]=n

    # V grows up in tangent space and down in the source bitmap.
    height=smooth(height,.46)
    dx=-cv.Sobel(height,cv.CV_32F,1,0,ksize=3,scale=.32)
    dy=cv.Sobel(height,cv.CV_32F,0,1,ksize=3,scale=.32)
    length=np.sqrt(1+dx*dx+dy*dy)
    normal=127.5+127.5*np.stack((dx/length,dy/length,1/length),axis=2)
    directory.mkdir(parents=True,exist_ok=True)
    for name,image in (("BaseColor",base),("ORM",orm),("NormalGL",normal),("Coat",coat)):
        path=directory/f"RR_{name}.png"
        tmp=path.with_suffix(".writing")
        Image.fromarray(np.rint(image).clip(0,255).astype("uint8")).save(tmp,format="PNG",compress_level=5)
        tmp.replace(path)


if __name__=="__main__":
    args=argparse.ArgumentParser()
    args.add_argument("destination",type=Path)
    opts=args.parse_args()
    refs=Path(__file__).resolve().parent.parent/"Concepts"/"IronSturgeon"
    build(refs/"AKM_IronSturgeon_RedRidge_R6_Exterior.png",
          refs/"AKM_IronSturgeon_RedRidge_R2.png",opts.destination)
