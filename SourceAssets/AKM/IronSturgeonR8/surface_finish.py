"""Build the colour, material channels, normal and signed relief for Red Ridge R8.

The upper 1024 rows preserve the R7 reference registration. The lower 1024
rows are horizontally tileable finishes for the hexagonal panels and sight
ornament. Height is linear; 32768 is the neutral point of the 16-bit master.
"""
import argparse
import sys
from pathlib import Path

import cv2 as cv
import numpy as np
from PIL import Image
from scipy.ndimage import distance_transform_edt

sys.dont_write_bytecode = True
SOURCE = Path(__file__).resolve().parent
sys.path.insert(0, str(SOURCE.parent / "IronSturgeonR7"))
import reference_finish as r7


W, H = 4096, 2048
HALF = H // 2
TAU = np.float32(2 * np.pi)
REFS = SOURCE.parent / "Concepts" / "IronSturgeon"
EMBLEM = [(1494,394),(1549,313),(1650,313),(1703,393),(1653,477),(1547,477),(1494,394)]
HEM = [(1025,383),(1114,402),(1194,418),(1344,391),(1484,368),(1545,298),
       (1655,298),(1716,368),(1817,390),(1899,410),(2014,385),(2081,371)]
FOLDS = [
    [(61,395),(90,397),(167,416),(234,439)],
    [(203,395),(301,434),(433,437),(543,454)],
    [(550,394),(679,414),(872,430),(1029,462)],
    [(961,393),(1042,455),(1197,452),(1380,430),(1468,421)],
    [(1716,396),(1837,436),(1913,449)],
]


def save(path, pixels):
    pending = path.with_suffix(".writing")
    Image.fromarray(pixels).save(pending, format="PNG", compress_level=5)
    pending.replace(path)


def distance_to_strokes(shape, strokes):
    # Subpixel drawing makes narrow, shallow lips survive the normal bake.
    mask = np.full(shape, 255, dtype=np.uint8)
    for stroke in strokes:
        pts = np.rint([(x*4, (y-r7.SOURCE_TOP)*4) for x,y in stroke]).astype(np.int32)
        cv.polylines(mask, [pts], False, 0, 1, cv.LINE_8, 2)
    return cv.distanceTransform(mask, cv.DIST_L2, cv.DIST_MASK_PRECISE)


def registered_relief(reference):
    art = np.asarray(Image.open(reference).convert("RGB"),dtype="f")
    rgb = art[r7.SOURCE_TOP:r7.SOURCE_TOP+290]
    lum = rgb @ np.float32([.27,.54,.19])
    inside, bottom = r7.outline_mask(rgb, lum)
    material = r7.classify(rgb, inside, bottom)
    relief = np.zeros_like(lum)
    for idx,name in enumerate(r7.MAT):
        mask = (material == idx) & inside
        source = lum if name in ("carbon","graphite","pewter") else rgb[:,:,0]
        # Cross-material neighbours do not contribute to surface relief.
        fine = np.log((source+18)/(r7.masked_mean(source,mask,1.25)+18)).clip(-1.25,1.25)
        med = r7.masked_mean(source,mask,2.9)
        bundle = np.log((med+16)/(r7.masked_mean(source,mask,8.5)+16)).clip(-.95,.95)
        if name == "carbon":
            # Broad carbon tows sit proud of compressed interstices. The individual
            # filament normal remains smaller than the tow normal, even in highlights.
            detail = .125*np.tanh(1.7*bundle) + .074*np.tanh(1.55*fine)
        elif name in ("copper","pewter","graphite"):
            detail = .027*np.tanh(bundle) + .017*np.tanh(fine)
        elif name == "ruby":
            detail = .018*np.tanh(bundle) + .011*np.tanh(fine)
        else:
            detail = .031*np.tanh(bundle) + .012*np.tanh(fine)
        border = cv.distanceTransform(mask.astype("uint8"),cv.DIST_L2,3)
        relief[mask] = (detail*np.minimum(1,border/3))[mask]
    yy,xx = np.mgrid[:relief.shape[0], :relief.shape[1]]
    yy = yy.astype("f")+r7.SOURCE_TOP
    edge = r7.stroke(r7.LIP, np.arange(relief.shape[1]))
    signed = yy-edge[None,:]
    # Only intentional relief elements receive a macro profile. In particular,
    # changing pigment on one continuous face does not create a displacement wall.
    relief += .080*np.exp(-((signed+2.8)/2.5)**2) - .110*np.exp(-((signed-4.0)/2.8)**2)
    hem = distance_to_strokes(relief.shape,[HEM])
    relief += .115*np.exp(-(hem/2.5)**2) - .039*np.exp(-((hem-4.9)/2.1)**2)
    bezel = distance_to_strokes(relief.shape,[EMBLEM])
    relief -= .12*np.exp(-((bezel-1.6)/2.2)**2)
    fold = distance_to_strokes(relief.shape,FOLDS)
    relief += .047*np.exp(-(fold/3.2)**2)
    # Signed heights remain stable at the portrait silhouette including gutter bleed.
    edge_fade = cv.distanceTransform(inside.astype("uint8"),cv.DIST_L2,3)
    relief *= np.minimum(1,edge_fade/3.5)
    _,nearest = distance_transform_edt(~inside,return_indices=True)
    field = relief[tuple(nearest)]
    xmap,ymap=np.meshgrid((np.arange(W,dtype="f")+.5)*r7.REF_W/W-.5,
                           (np.arange(HALF,dtype="f")+.5)*r7.VIEW_H/HALF-.5)
    return cv.remap(field,xmap,ymap,cv.INTER_CUBIC,borderMode=cv.BORDER_REPLICATE)


def periodic_noise(rows, cols, minor, major, seed):
    """Noise on a cylinder: cycling in longitude keeps adjacent block UVs continuous."""
    rng=np.random.default_rng(seed)
    knots=rng.uniform(-1,1,(minor+2,major)).astype("f")
    yy,xx=np.mgrid[:rows,:cols].astype("f")
    return cv.remap(knots,xx*(major/cols),1+yy*(minor/max(1,rows)),
                    cv.INTER_CUBIC,borderMode=cv.BORDER_WRAP)


def woven_sample(reference,rows):
    image=np.asarray(Image.open(reference).convert("RGB"),dtype="f")
    luma=np.float32([.27,.54,.19])
    # Read the direction of the tows from the main plate; the closer view supplies
    # only the fine filaments so that the pattern stays legible on the three facets.
    panel=image[186:275,628:920] @ luma
    strand=image[555:661,400:715] @ luma
    pattern=r7.seamless_sample(np.log((panel+12)/(r7.smooth(panel,11)+12)))
    micro=r7.seamless_sample(np.log((strand+14)/(r7.smooth(strand,1.35)+14)))
    yy,xx=np.mgrid[:rows,:W].astype("f")
    phase=TAU*xx/W
    # An integral number of longitudinal repeats. Warp phase repeats at U=1; there is
    # no mirrored sampling, so the twill never changes handedness at a block edge.
    s=xx*(14*pattern.shape[1]/W)+2.2*np.sin(3*phase+yy/69)+1.2*np.sin(phase-yy/39)
    t=yy*2.9+2.1*np.sin(5*phase)+1.2*np.sin(phase+yy/108)
    coarse=cv.remap(pattern,np.mod(s,pattern.shape[1]).astype("f"),
                    np.mod(t,pattern.shape[0]).astype("f"),cv.INTER_CUBIC,borderMode=cv.BORDER_WRAP)
    filaments=cv.remap(micro,np.mod(s*1.48,micro.shape[1]).astype("f"),
                       np.mod(t*1.48,micro.shape[0]).astype("f"),cv.INTER_CUBIC,borderMode=cv.BORDER_WRAP)
    bundles=r7.smooth(coarse,1.18)
    fine=.68*(coarse-bundles)+.32*filaments
    return bundles,fine


def satin(rows,seed):
    yy,xx=np.mgrid[:rows,:W].astype("f")
    phase=TAU*xx/W
    large=periodic_noise(rows,W,5,16,seed)
    flow=periodic_noise(rows,W,42,69,seed+1)
    trace=np.cos(TAU*yy*.26+8*phase+.44*flow+.64*large)
    hair=np.maximum(0,(trace-.76)/.24)*np.clip((flow+.28)*1.5,0,1)
    fleck=periodic_noise(rows,W,max(24,rows//2),W//3,seed+2)
    return large,hair,fleck


def fill_strip(name, rows, macro, seed):
    # Sufficient overrun on either edge of each UV range protects bilinear samples and mips.
    finishes={
        "steel":((40,43,48),.44,.84,.14,.25),
        "silver":((136,140,144),.32,.9,.13,.23),
        "copper":((170,70,26),.315,.80,.21,.20),
        "lacquer":((126,13,32),.235,.43,.67,.125),
        "carbon":((38,37,39),.425,.13,.18,.26),
    }
    dye,rough,metal,coat,coat_rough=finishes[name]
    if name=="carbon":
        tow,filament=woven_sample(macro,rows)
        relief=.146*np.tanh(tow*1.7)+.075*np.tanh(filament*1.55)
        gain=np.exp(np.clip(.60*tow+.52*filament,-.92,.79))
        rvar=-.063*tow-.032*filament
    else:
        broad,scratch,fleck=satin(rows,seed)
        if name=="lacquer":
            # Subtle orange-peel finish under a smoother continuous coat.
            relief=.024*broad+.012*fleck-.012*scratch
            gain=1+.075*broad+.016*fleck+.018*scratch
            rvar=.020*broad+.013*fleck+.024*scratch
        else:
            depth={"steel":.070,"silver":.056,"copper":.035}[name]
            relief=.021*broad+.012*fleck-depth*scratch
            gain=1+.049*broad+.022*fleck+(.125 if name=="steel" else .086)*scratch
            rvar=.032*broad+.025*fleck+.072*scratch
    colour=gain[:,:,None]*np.asarray(dye,dtype="f")
    one=np.ones_like(relief)
    orm=np.stack((np.clip(.982+.26*np.minimum(relief,0),.87,1),
                  np.clip(rough+rvar,.105,.66),one*metal),axis=2)*255
    coat_map=np.stack((one*coat,np.clip(coat_rough+.24*rvar,.09,.31),one*0),axis=2)*255
    return colour,orm,coat_map,relief


def bytes8(values):
    return np.rint(values).clip(0,255).astype(np.uint8)


def normal_map(field):
    # OpenGL tangent Y increases up the image. Compute across a wrapped U border.
    wrapped=np.pad(field,((2,2),(2,2)),mode="wrap")
    filtered=cv.GaussianBlur(wrapped,(3,3),.48)
    sx=cv.Scharr(filtered,cv.CV_32F,1,0,scale=-7.2/32)[2:-2,2:-2]
    sy=cv.Scharr(filtered,cv.CV_32F,0,1,scale=7.2/32)[2:-2,2:-2]
    denom=np.sqrt(sx*sx+sy*sy+1)
    return bytes8(127.5+127.5*np.stack((sx/denom,sy/denom,1/denom),axis=2))


def build(out,old):
    out.mkdir(exist_ok=True,parents=True)
    macro=REFS/"AKM_IronSturgeon_RedRidge_R2.png"
    primary=REFS/"AKM_IronSturgeon_RedRidge_R6_Exterior.png"
    images={}
    for role in ("BaseColor","ORM","Coat"):
        full=np.empty((H,W,3),np.uint8)
        with Image.open(old/f"RR_{role}.png") as saved:
            full[:HALF]=np.asarray(saved.convert("RGB"))
        images[role]=full
    height=np.zeros((H,W),dtype="f")
    height[:HALF]=registered_relief(primary)
    # Reconstruct relief on the retained R7 return bands at their existing UV.
    original_v=1-(np.arange(HALF,dtype="f")+.5)/HALF
    sample=r7.micro_samples(np.asarray(Image.open(macro).convert("RGB")),HALF)
    carbon=(original_v>.327)&(original_v<=.495)
    coarse=r7.smooth(sample,1.55)
    height[:HALF][carbon]=(.14*np.tanh(coarse*1.85)+.069*np.tanh((sample-coarse)*1.5))[carbon]
    for seed,(name,lo,hi) in enumerate((("lacquer",.204,.327),("copper",.132,.204),
                                         ("steel",.057,.132),("ruby",0,.057)),119):
        rows=np.flatnonzero((original_v>lo)&(original_v<=hi))
        broad,scratch,fleck=satin(len(rows),seed)
        depth=.041 if name in ("copper","steel") else .013
        height[rows]=.015*broad+.009*fleck-depth*scratch

    v=1-(np.arange(H,dtype="f")+.5)/H
    # v intervals are padded around the visible design bands.
    for seed,(name,lo,hi) in enumerate((("steel",0,.10),("silver",.10,.18),
                                         ("copper",.18,.26),("lacquer",.26,.36),
                                         ("carbon",.36,.50)),308):
        rows=np.flatnonzero((v>lo)&(v<=hi))
        base,orm,coat,field=fill_strip(name,len(rows),macro,seed)
        images["BaseColor"][rows]=bytes8(base)
        images["ORM"][rows]=bytes8(orm)
        images["Coat"][rows]=bytes8(coat)
        height[rows]=field
    height=np.clip(height+.5,.035,.965)
    # Single canonical displacement shared by the geometric bake and the shader.
    encoded=np.rint(height*65535).astype("uint16")
    images["Coat"][:,:,2]=np.rint(encoded.astype("f")/257).astype("uint8")
    images["NormalGL"]=normal_map(height)
    for role,data in images.items():
        save(out/f"RR_{role}.png",data)
    # The geometry process watches the height master as the final published input.
    save(out/"RR_Height16.png",encoded)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("output",type=Path)
    parser.add_argument("--r7-textures",type=Path)
    args=parser.parse_args()
    old=args.r7_textures or args.output.parent.parent/"R7_Model02"/"Textures"
    build(args.output,old)
