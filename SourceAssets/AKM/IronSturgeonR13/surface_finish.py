"""Bake the Red Ridge R13 cosmetic into the R10 atlas. Run with CPython + numpy, cv2 and Pillow."""

import argparse
import hashlib
import json
import runpy
from pathlib import Path

import cv2 as cv
import numpy as np
from PIL import Image


HERE = Path(__file__).resolve().parent
ART = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/AKMIronSturgeon")
SOURCE = ART / "R10_UniformBody" / "Textures"
OUTPUT = ART / "R13_SeamFinish" / "Textures"
CONCEPT = HERE.parent / "Concepts/IronSturgeon/AKM_IronSturgeon_RedRidge_R10_UniformExterior.png"
LAYOUT = runpy.run_path(str(HERE.parent / "IronSturgeonR10/finish_layout.py"))
SIDE, CROWN, NOSE, JOIN = (LAYOUT[k] for k in ("SIDE", "CROWN", "NOSE", "JOIN"))
W, H = 4096, 2048
ROLES = ("BaseColor", "ORM", "Coat", "NormalGL", "Height16")
# R11 sight materials share the side fascia. Keep these samples including a
# filtering margin, then ease back to R13 outside each actual UV footprint.
SIGHT_SAMPLES = ((.07, .23, .58, .82), (.716, .796, .33, .49), (.527, .582, .80, .88))


def ramp(a, b, x):
    t = np.clip((x-a)/(b-a), 0, 1)
    return t*t*(3-2*t)


def mix(a, b, t):
    return a+(b-a)*t


def rgb(r, g, b):
    return np.stack(np.broadcast_arrays(r, g, b), axis=-1)


def band(s, t, rect):
    u0, u1, v0, v1 = rect
    ds = np.maximum.reduce((u0-s, s-u1, np.zeros_like(s)))
    dt = np.maximum.reduce((v0-t, t-v1, np.zeros_like(t)))
    return 1-ramp(.035, 1., np.hypot(ds/.045, dt/.12))


def chart(rect):
    u0, u1, v0, v1 = rect
    left, right = int(u0*W)-10, int(u1*W)+11
    top, bottom = int((1-v1)*H)-10, int((1-v0)*H)+11
    j, i = np.mgrid[top:bottom, left:right].astype(np.float32)
    s = np.clip(((i+.5)/W-u0)/(u1-u0), 0, 1)
    t = np.clip((1-(j+.5)/H-v0)/(v1-v0), 0, 1)
    return (slice(top, bottom), slice(left, right)), s, t


def texture_grain(shape, seed):
    rng = np.random.default_rng(seed)
    white = rng.standard_normal(shape, dtype=np.float32)
    medium = cv.GaussianBlur(white, (0, 0), 2.1)*6.1
    soft = cv.GaussianBlur(white, (0, 0), .70)*2.1
    return np.clip(soft, -2.7, 2.7), np.clip(medium, -2.5, 2.5)


def carbon(mm_x, mm_y, fine):
    # Two up, two down. Each crossing compares the two rounded tow sections
    # and their opposite crimp phases. The top tow supplies both dye and height.
    spacing = 1.55
    a = mm_x/spacing+.085*np.sin(mm_y*.091)+.041*np.sin(mm_x*.074)
    b = mm_y/spacing+.065*np.sin(mm_x*.066)-.035*np.cos(mm_y*.10)
    i, j = np.floor(a), np.floor(b)
    fa, fb = a-i-.5, b-j-.5
    warp = np.sqrt(np.maximum(0, 1-(fa/.505)**2))
    weft = np.sqrt(np.maximum(0, 1-(fb/.505)**2))
    warp_lift = warp*.68-.29*np.cos(np.pi*.5*(i-b))
    weft_lift = weft*.68+.29*np.cos(np.pi*.5*(a-j-1))
    weft_top = ramp(-.16, .16, weft_lift-warp_lift)
    ridge = np.maximum(warp_lift, weft_lift)
    # Finite-width fibre groups underneath the resin. Sub-texel fibres are
    # represented by the roughness, with optional visible grouping on the side.
    filaments = mix(np.cos(fa*4*np.pi), np.cos(fb*4*np.pi), weft_top)*fine
    gray = 40.5+6.3*weft_top+3.5*ridge+filaments*1.35
    return dict(color=rgb(gray*.985, gray*.991, gray*1.023),
                height=.018*(ridge-.59)+.0016*filaments,
                ao=.965+.032*ridge, rough=.371+.029*weft_top+.012*(1-ridge),
                metal=.11, coat=.335, gloss=.218+.019*weft_top)


def graphite(speckle, cloud, darker=0):
    value=60.5+2.45*speckle+1.2*cloud-6*darker
    return dict(color=rgb(value+1.7, value+.8, value), height=.0014*speckle+.0008*cloud,
                ao=.995, rough=.495+.016*speckle+.008*cloud, metal=.57,
                coat=.085, gloss=.31)


def layer(surface, finish, coverage):
    for key in surface:
        weight = coverage[..., None] if key == "color" else coverage
        surface[key] = mix(surface[key], finish[key], weight)


def panel_faces(px, py):
    # The fan and the lower return are traced in design coordinates. The small
    # affine height changes describe the clear surface over the modelled facets.
    ring = [(540, 171), (1128, 169), (885, 213), (721, 244), (592, 242), (487, 246)]
    cx, cy = 771., 194.
    height, face = np.zeros_like(px), np.zeros_like(px)
    dyes = (.55, -.65, -.26, .30, -.40, .10)
    for k, (ax, ay) in enumerate(ring):
        bx, by = ring[(k+1) % len(ring)]
        det = (by-cy)*(ax-cx)+(cx-bx)*(ay-cy)
        u = ((by-cy)*(px-cx)+(cx-bx)*(py-cy))/det
        v = ((cy-ay)*(px-cx)+(ax-cx)*(py-cy))/det
        inside = (u>=0)&(v>=0)&(u+v<=1)
        height[inside] = .035*(1-u[inside]-v[inside])
        face[inside] = dyes[k]
    lower = (py>246)&(px<720)
    face[lower] = np.where(py[lower] > 246.+(720.-px[lower])*.13, .32, -.45)
    return height, face


def side_art(plate, s, t):
    y = NOSE+(JOIN-NOSE)*s
    joint = -.361+.046*t
    q = y-joint
    joint_px = 436+106*t
    # This is the R10 reference-to-side registration used by the actual mesh.
    px = np.where(q<0, 42+(joint_px-42)*(y-NOSE)/(joint-NOSE),
                  joint_px+(1270-joint_px)*q/(JOIN-joint))
    py = 307-135*t
    samples = cv.remap(plate, px, py, cv.INTER_LINEAR, borderMode=cv.BORDER_REPLICATE)
    pigment = np.clip((samples[..., 0].astype(np.float32)-samples[..., 1]-38)/75, -.50, .75)
    pigment = cv.GaussianBlur(pigment, (0, 0), 3.4)
    tooth, cloud = texture_grain(s.shape, 13001)
    # The short angled cut at the bottom of the graphite step is visible in both reference views.
    return_face = ramp(-.7, .7, px-(424.+(py-251)*.76))*ramp(250.3, 252, py)
    cap = graphite(tooth, cloud, return_face)
    cap["height"] -= .008*return_face
    ribbon = 1-ramp(.038, .051, np.abs(t-.47))
    thread = 1-ramp(.010, .016, np.abs(t-.466))
    layer(cap, dict(color=rgb(24+.5*cloud, 24+.5*cloud, 27+.5*cloud),
                    height=-.026, ao=.88, rough=.435, metal=.4, coat=.08, gloss=.30), ribbon)
    layer(cap, dict(color=rgb(96+cloud, 10+.3*cloud, 22+.4*cloud), height=-.012, ao=.96,
                    rough=.24, metal=.24, coat=.76, gloss=.16), thread)
    surface = carbon(442*s, 85.582*t, 1.)
    upper_edge = np.interp(px, [436, 545, 710, 840, 960, 1070, 1140, 1190, 1250, 1270],
                           [306, 288, 260, 235, 215, 195, 184, 177, 169, 166]).astype(np.float32)
    lower_edge = np.interp(px, [950, 985, 1065, 1140, 1190, 1250, 1270],
                           [315, 308, 297, 285, 277, 269, 265]).astype(np.float32)
    from_upper = upper_edge-py
    from_lower = py-lower_edge
    inside = np.maximum(from_upper, from_lower)
    lacquer = ramp(-.18, .42, inside)
    facet_height, face = panel_faces(px, py)
    wine = 76+6.2*pigment+3.6*face+.43*cloud
    coating = dict(color=rgb(wine, 9.2+1.55*pigment+.85*face, 20.5+2.4*pigment+face),
                   height=.009+facet_height, ao=.992, rough=.222+.013*face+.004*cloud,
                   metal=.29, coat=.835, gloss=.128+.012*face+.004*cloud)
    layer(surface, coating, lacquer)
    # The shallow rim at each carbon / wine boundary is recessed under the copper inlay.
    slit = 1-ramp(.30, 1.25, np.abs(inside-.18))
    layer(surface, dict(color=rgb(27+.4*cloud, 22+.4*cloud, 23+.4*cloud),
                        height=-.012, ao=.91, rough=.32, metal=.48, coat=.13, gloss=.27), slit)
    copper = dict(color=rgb(176+1.65*cloud, 86+1.4*cloud, 47+1.*cloud),
                  height=.013+.0007*tooth, ao=.99, rough=.282+.009*cloud,
                  metal=.90, coat=.175, gloss=.215)
    upper_width = ramp(855, 1144, px)*10.4
    lower_width = ramp(982, 1191, px)*8.6
    sweep = np.maximum((1-ramp(upper_width-.35, upper_width+.35, from_upper))*ramp(.9, 1.75, from_upper),
                       (1-ramp(lower_width-.35, lower_width+.35, from_lower))*ramp(.9, 1.75, from_lower))
    layer(surface, copper, sweep)
    layer(surface, cap, 1-ramp(-.00025, .00025, q))
    # Seat the narrow diagonal copper fillet in one dark reveal. These masks
    # are concentric with the silhouette join, including the thin end on the thread.
    seat = 1-ramp(.00130, .00166, np.abs(q-.00065))
    trim = 1-ramp(.00066, .00092, np.abs(q-.00068))
    layer(surface, dict(color=rgb(27+.55*cloud, 23+.4*cloud, 23+.4*cloud),
                        height=-.022, ao=.88, rough=.36, metal=.49, coat=.09, gloss=.27), seat)
    layer(surface, copper, trim)
    return surface


def crown_art(s, t):
    tooth, cloud = texture_grain(s.shape, 13002)
    surface = graphite(tooth, cloud)
    twill = carbon(442*s, 63.515*t, .16)
    # The slim return stays graphite along its outside chamfer. The woven
    # centre grows naturally into the inherited crown at the rear.
    cross = 1-ramp(.33, .475, np.abs(t-.5))
    layer(surface, twill, ramp(.44, .76, s)*cross)
    return surface


def maps(surface, rect, physical_height):
    h = surface["height"]
    dy, dx = np.gradient(h)
    pitch_x = 442/((rect[1]-rect[0])*W)
    pitch_y = physical_height/((rect[3]-rect[2])*H)
    nx, ny = -dx*1.35/pitch_x, dy*1.35/pitch_y
    magnitude = np.sqrt(nx*nx+ny*ny+1)
    normal = rgb(nx/magnitude, ny/magnitude, 1/magnitude)*.5+.5
    all_pixels = np.zeros_like(h)
    coat = rgb(surface["coat"]+all_pixels, surface["gloss"]+all_pixels, .5+h)
    orm = rgb(surface["ao"]+all_pixels, surface["rough"]+all_pixels, surface["metal"]+all_pixels)
    return dict(BaseColor=surface["color"], ORM=255*orm, Coat=255*coat, NormalGL=255*normal,
                Height16=65535*(.5+h))


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def bake(source, output, concept):
    if source.resolve() == output.resolve():
        raise ValueError("Select a new revision directory for the output.")
    output.mkdir(parents=True, exist_ok=True)
    with Image.open(concept) as image:
        plate = np.asarray(image.convert("RGB"))
    work = []
    for rect in (SIDE, CROWN):
        window, s, t = chart(rect)
        surface = side_art(plate, s, t) if rect==SIDE else crown_art(s, t)
        channels = maps(surface, rect, 85.582 if rect==SIDE else 63.515)
        inherited = ramp(.755+.055*t, .968+.019*t, s)
        if rect == SIDE:
            for swatch in SIGHT_SAMPLES:
                inherited = np.maximum(inherited, band(s, t, swatch))
        work.append((window, channels, inherited))
    outputs = {}
    for role in ROLES:
        filename = "RR_"+role+".png"
        original, target = source/filename, output/filename
        with Image.open(original) as image:
            atlas = np.array(image)
        for window, channels, inherited in work:
            old = atlas[window]
            weight = inherited[..., None] if old.ndim==3 else inherited
            result = mix(channels[role], old, weight)
            if role == "NormalGL":
                v = result/127.5-1.
                unit = v/np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-8)
                result = np.where(weight>=1, old, (unit+1.)*127.5)
            old[...] = np.rint(np.clip(result, 0, np.iinfo(atlas.dtype).max)).astype(atlas.dtype)
        temporary = target.with_suffix(".writing")
        Image.fromarray(atlas).save(temporary, format="PNG", compress_level=3)
        temporary.replace(target)
        outputs[role] = dict(file=filename, bytes=target.stat().st_size, sha256=digest(target))
    receipt = dict(revision="R13_SeamFinish", source=str(source.resolve()), output=str(output.resolve()),
                   recipe=str(Path(__file__).resolve()), reference=str(concept.resolve()),
                   dimensions=[W, H], roles=outputs, atlas_charts={"SIDE":SIDE, "CROWN":CROWN},
                   sight_footprints_preserved=SIGHT_SAMPLES, height_bits=16,
                   materials={
                       "graphite":{"roughness":.495, "metallic":.57, "coat":.085},
                       "wine":{"roughness":.222, "metallic":.29, "coat":.835, "coat_roughness":.128},
                       "copper":{"roughness":.282, "metallic":.90, "coat":.175},
                       "carbon":{"pattern":"2/2 twill", "tow_spacing_mm":1.55, "roughness":[.37,.42],
                                 "coat":.335, "height_function":"opposed tow crimp and rounded profiles"}},
                   join="y=-0.361+0.046*t", unchanged_geometry_interface="s>=0.968+0.019*t",
                   imported_into_ue=False)
    marker = output.parent/"finish_ready.json"
    temp = marker.with_suffix(".writing")
    temp.write_text(json.dumps(receipt, indent=2)+"\n", encoding="utf-8")
    temp.replace(marker)
    print(marker)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source", type=Path, default=SOURCE)
    p.add_argument("--output", type=Path, default=OUTPUT)
    p.add_argument("--concept", type=Path, default=CONCEPT)
    args = p.parse_args()
    bake(args.source, args.output, args.concept)
