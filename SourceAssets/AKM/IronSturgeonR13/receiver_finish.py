"""Final R13 bake. Build all five maps from R10 with registered front and rear skins."""
import argparse
from math import ceil, floor
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import sys

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import surface_finish as base
from receiver_layout import (BREADTH, CROWN, END, H, HEIGHT, HEM, JOIN, NOSE, REAR_CROWN,
                             REAR_SIDE, SIDE, SIGHTS, W, X_MAX, X_MIN, Z_MAX, Z_MIN)

ramp, mix, rgb, layer = base.ramp, base.mix, base.rgb, base.layer


def grid(rect):
    u0, u1, v0, v1 = rect
    x0, x1 = floor(u0*W)-10, ceil(u1*W)+10
    y0, y1 = floor((1-v1)*H)-10, ceil((1-v0)*H)+10
    j, i = np.mgrid[y0:y1, x0:x1].astype(np.float32)
    # Evaluate the physical field in the gutters. Edge clamping would zero the
    # height gradient on both sides of the join and create a specular hairline.
    s = ((i+.5)/W-u0)/(u1-u0)
    t = (1-(j+.5)/H-v0)/(v1-v0)
    return (slice(y0, y1), slice(x0, x1)), s, t


def original_z(px, py):
    # R7 art-to-mesh registration for the retained heel, measured in millimetres.
    top = np.interp(px, [1006,1170,1362,1710,1940,2061,2070,2094,2122,2131],
                    [266,261,259,260,260,261,268,298,329,340])
    bottom = np.interp(px, [960,1210,1595,1876,2058,2068,2094,2121,2131],
                       [488,490,490,488,487,480,452,423,412])
    lift = np.interp(px, [1020,1270,1700], [5.5,3.,1.3])
    return np.float32(29+(400-py)*.35+lift*(1-.46*np.clip((py-top)/(bottom-top),0,1)))


def silhouette(y, points):
    # Extend the measured first segment ahead of the cut. The front's fillets
    # can then arrive at the heel with the same direction and width.
    pts = np.asarray(points)
    ys = -.515+(pts[:,0]-39)*(.665/2092)
    zs = original_z(pts[:,0], pts[:,1])
    return np.where(y < ys[0], zs[0]+(y-ys[0])*(zs[1]-zs[0])/(ys[1]-ys[0]),
                    np.interp(y, ys, zs)).astype(np.float32)


ARCH = [(1351,386),(1481,365),(1543,294),(1657,294),(1715,365),
        (1902,405),(2010,383),(2083,368),(2128,361)]
LIP = [(1336,392.5),(1478,370.5),(1486,368),(1545,297.5),(1550,296.5),(1654,296.7),
       (1659,300),(1716,368),(1817,389.5),(1899,410.5),(1908,410),(2014,386.5),(2081,372.5)]
BRASS = [(1391,395,404),(1444,381,406),(1487,378,419),(1527,435,450)]
REAR_BRASS = [(1932,456,472),(1980,444,472),(2060,438,470),(2106,425,438)]
UNDERLEAF = [(1718,366,373),(1766,379,391),(1848,391,417),(1901,402,436),
             (1948,393,447),(2014,379,438),(2083,367,428),(2126,353,410)]


def graphite_cloud(y, z):
    # Small registered variations keep metallic and enamel coatings continuous.
    return .6*np.sin(y*1247+z*.29)*np.sin(y*679-z*1.3)+.28*np.cos(y*1921+z*1.63)


def split_heights(y, points):
    return (silhouette(y, [(x, p[i]) for x,*p in points]) for i in (0,1))


def stroke(z, upper, lower, feather=.18):
    return ramp(-feather, feather, np.minimum(upper-z,z-lower))


def receiver_side(y, z):
    """World-space twill and traced material contours, shared across the cut."""
    cloth = base.carbon((y-NOSE)*1000, z-HEM*1000, 1.)
    cloth_original = cloth.copy()
    grain = graphite_cloud(y, z)
    rear = ramp(-.200, JOIN-.004, y)
    # The original R13 lower wedge starts below the lower silhouette. Its two
    # material boundaries rise to the casting's measured arch and copper fold.
    guess_t = .25
    joint_pos, joint_px = -.361+.046*guess_t, 436+106*guess_t
    px = joint_px+(1270-joint_px)*(y-joint_pos)/(JOIN-joint_pos)
    lower_y = np.interp(px,[950,985,1065,1140,1190,1250,1270],
                        [315,308,297,285,277,269,265])
    front_edge = np.float32(HEM*1000 + HEIGHT*1000*(307-lower_y)/135)
    edge = mix(front_edge, silhouette(y,ARCH), rear)
    lip = mix(front_edge-.62, silhouette(y,LIP), rear)
    high, low = split_heights(y, BRASS)
    copper_hi = mix(front_edge-.95, high, rear)
    copper_lo = mix(front_edge-.95-5.46*ramp(982,1191,px), low, rear)
    # The outer face of the R7/R8 folded lacquer supplies most of this shading
    # geometrically. The pigment carries a much shallower version under clearcoat.
    ridge = silhouette(y, [(1368,443),(1474,429),(1547,476),(1707,419),
                           (1845,442),(1915,450),(1952,453)])
    facet = np.clip((z-ridge)/14,-1,1)
    wine = dict(color=rgb(76+4.4*facet+.70*grain,9.4+.8*facet,20.6+1.35*facet),
                height=.015+.015*facet, ao=.992, rough=.222+.008*facet+.004*grain,
                metal=.29, coat=.835, gloss=.128+.005*facet)
    seat = dict(color=rgb(27+.4*grain,22+.4*grain,23+.4*grain), height=-.012,
                ao=.91, rough=.32, metal=.48, coat=.13, gloss=.27)
    copper = dict(color=rgb(176+1.65*grain,86+1.4*grain,47+grain), height=.013+.0007*grain,
                  ao=.99, rough=.282+.009*grain, metal=.90, coat=.175, gloss=.215)
    piping = dict(color=rgb(99+2*grain,10+.4*grain,22+.6*grain), height=.023,
                  ao=.986, rough=.204+.005*grain, metal=.29, coat=.84, gloss=.123)
    layer(cloth,wine,ramp(-.20,.20,edge-z))
    layer(cloth,seat,1-ramp(.14,.69,np.abs(edge-z)))
    layer(cloth,piping,(1-ramp(.37,.83,np.abs(lip-z)))*ramp(-.172,-.110,y))
    px_old = 39+(y+.515)*(2092/.665)
    reveal = stroke(z,copper_hi,copper_lo)*(1-ramp(1514,1527,px_old))
    high,low = split_heights(y,REAR_BRASS)
    reveal = np.maximum(reveal,stroke(z,high,low)*ramp(1932,1941,px_old)*(1-ramp(2099,2106,px_old)))
    layer(cloth,copper,reveal)
    high,low = split_heights(y,UNDERLEAF)
    leaf = stroke(z,high,low)*ramp(1718,1723,px_old)*(1-ramp(2120,2126,px_old))
    layer(cloth,cloth_original,leaf)
    # The lower silhouette is a narrow graphite return behind the old gem.
    bottom = silhouette(y, [(1210,490),(1595,490),(1876,488),(2058,487),(2068,480),
                             (2094,452),(2121,423),(2131,412)])
    skirt = (1-ramp(.7,1.7,z-bottom))*ramp(-.174,-.115,y)
    layer(cloth,base.graphite(grain,grain,1.),skirt)
    return cloth


def crown(y, x):
    s = (y-NOSE)/(JOIN-NOSE)
    t = .5+x/BREADTH
    tooth, cloud = base.texture_grain(y.shape,13002)
    coating = base.graphite(tooth,cloud)
    cloth = base.carbon((y-NOSE)*1000,(x+BREADTH*.5)*1000,.16)
    cross = 1-ramp(.33,.475,np.abs(t-.5))
    layer(coating,cloth,ramp(.44,.76,s)*mix(cross,1.,ramp(.73,.946,s)))
    return coating


def channels(surface, rect, width_mm, height_mm):
    h = surface["height"]
    dy, dx = np.gradient(h)
    nx = -dx*1.35*(rect[1]-rect[0])*W/width_mm
    ny = dy*1.35*(rect[3]-rect[2])*H/height_mm
    magnitude = np.sqrt(nx*nx+ny*ny+1)
    uv_normal = rgb(nx/magnitude,ny/magnitude,1/magnitude)
    # Broadcast scalar material constants over the chart only when necessary.
    def pack(a,b,c):
        return rgb(np.broadcast_to(a,h.shape),np.broadcast_to(b,h.shape),np.broadcast_to(c,h.shape))
    return {
        "BaseColor":surface["color"], "Height16":65535*(.5+h), "NormalGL":127.5*(uv_normal+1),
        "ORM":255*pack(surface["ao"],surface["rough"],surface["metal"]),
        "Coat":255*pack(surface["coat"],surface["gloss"],.5+h),
    }


def paint(rect, plate):
    window,s,t = grid(rect)
    if rect == SIDE:
        y = NOSE+s*(JOIN-NOSE)
        z = 1000*(HEM+t*HEIGHT)
        surface = base.side_art(plate,s,t)
        # Inside this lower handoff the two cloth fields are the same function
        # of world location. Only the lacquer/copper contour changes course.
        lower = ramp(-.206,-.185,y)*(1-ramp(.52,.59,t))
        layer(surface,receiver_side(y,z),lower)
        width,height = (JOIN-NOSE)*1000,HEIGHT*1000
    elif rect == REAR_SIDE:
        y = JOIN+s*(END-JOIN)
        surface = receiver_side(y,1000*mix(Z_MIN,Z_MAX,t))
        width,height = (END-JOIN)*1000,(Z_MAX-Z_MIN)*1000
    else:
        if rect == CROWN:
            y,x = NOSE+s*(JOIN-NOSE),(t-.5)*BREADTH
            width,height = (JOIN-NOSE)*1000,BREADTH*1000
        else:
            y,x = JOIN+s*(END-JOIN),mix(X_MIN,X_MAX,t)
            width,height = (END-JOIN)*1000,(X_MAX-X_MIN)*1000
        surface = crown(y,x)
    baked = channels(surface,rect,width,height)
    for role,value in baked.items():
        dtype = np.uint16 if role == "Height16" else np.uint8
        baked[role] = np.rint(np.clip(value,0,np.iinfo(dtype).max)).astype(dtype)
    return window,baked


def copy_sight_swatch(atlas, rect, offset):
    u0,u1,v0,v1 = rect
    dx,dy = offset
    x0,x1 = floor(W*u0)-15,ceil(W*u1)+15
    y0,y1 = floor(H*(1-v1))-15,ceil(H*(1-v0))+15
    atlas[y0-dy:y1-dy,x0+dx:x1+dx] = atlas[y0:y1,x0:x1]


def bake(source,output,concept):
    if source.resolve()==output.resolve():
        raise ValueError("The revision output must be separate from the source maps.")
    output.mkdir(parents=True,exist_ok=True)
    with Image.open(concept) as image:
        plate = np.asarray(image.convert("RGB"))
    charts = [paint(rect,plate) for rect in (SIDE,CROWN,REAR_SIDE,REAR_CROWN)]
    outputs = {}
    with TemporaryDirectory(prefix="receiver_",dir=output.parent) as work:
        for role in base.ROLES:
            name = f"RR_{role}.png"
            with Image.open(source/name) as image:
                atlas = np.array(image)
            for rect,offset in SIGHTS.values():
                copy_sight_swatch(atlas,rect,offset)
            for window,baked in charts:
                atlas[window] = baked[role]
            path = Path(work)/name
            Image.fromarray(atlas).save(path,format="PNG",compress_level=3)
            outputs[role] = {"file":name,"bytes":path.stat().st_size,"sha256":base.digest(path)}
        for spec in outputs.values():
            name = spec["file"]
            (Path(work)/name).replace(output/name)
    receipt = dict(revision="R13_SeamFinish",pass_name="registered receiver",
        source=str(source.resolve()),output=str(output.resolve()),recipe=str(Path(__file__).resolve()),
        uv_recipe=str(HERE/"receiver_uv.py"),dimensions=[W,H],height_bits=16,roles=outputs,
        front_side=SIDE,front_crown=CROWN,rear_side=REAR_SIDE,rear_crown=REAR_CROWN,
        sight_swatch_translations_px={k:v[1] for k,v in SIGHTS.items()},
        twill={"spacing_mm":1.55,"phase_origin_y":NOSE,"phase_origin_z":HEM,"cut_y":JOIN},
        imported_into_ue=False)
    marker = output.parent/"receiver_ready.json"
    temporary = marker.with_suffix(".writing")
    temporary.write_text(json.dumps(receipt,indent=2)+"\n",encoding="utf8")
    temporary.replace(marker)
    print(marker)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source",type=Path,default=base.SOURCE)
    parser.add_argument("--output",type=Path,default=base.OUTPUT)
    parser.add_argument("--concept",type=Path,default=base.CONCEPT)
    args = parser.parse_args()
    bake(args.source,args.output,args.concept)
