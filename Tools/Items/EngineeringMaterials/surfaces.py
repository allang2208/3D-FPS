"""Generate the shared 2K UV atlas in bottom-left pixel space. No concept pixels are used."""
from pathlib import Path
import argparse
import cv2
import numpy as np

N = 2048
rng = np.random.default_rng(12122026)
maps = {k: np.empty((N, N, 3), np.uint8) for k in ("BC", "ORM", "N")}

def noise(scale, aspect=1):
    h, w = y.shape
    raw = rng.standard_normal((max(3, round(h/scale/aspect)), max(3, round(w/scale)))).astype('f')
    return cv2.resize(raw, (w, h), interpolation=cv2.INTER_CUBIC)

def clip(a):
    return np.clip(a, 0, 1)

def sq(a):
    return np.exp(-a*a)

def fill(start, base, height, rough, metal=0.0, occlusion=1.0):
    # OpenGL tangent Y for the DCC. The UE importer reverses green exactly once.
    gy, gx = np.gradient(height)
    normal = np.stack((-gx, -gy, np.ones_like(gx)), axis=-1)
    normal /= np.linalg.norm(normal, axis=-1, keepdims=True)
    region = slice(start, start+len(height))
    maps['N'][region] = np.clip(normal*127.5+128, 0, 255)
    maps['BC'][region] = np.clip(base, 12, 215)
    orm = np.stack(np.broadcast_arrays(occlusion,rough,metal), axis=-1)
    maps['ORM'][region] = np.rint(clip(orm)*255)

def linen():
    global x,y
    y,x = np.indices((1120,N), dtype='f')
    grain, slub, pore = noise(65), noise(13), noise(1)
    # Alternating woven yarns, small variations in thread tension and broken fibres.
    a = (x + 0.7*noise(65) + 0.17*noise(9))/3.38
    b = (y + 0.6*noise(44) + 0.16*noise(11))/3.11
    weave = (np.cos(np.pi*a)*np.cos(np.pi*b))
    ribs = np.cos(a*np.pi*2)+np.cos(b*np.pi*2)
    fibres = noise(1.25,14)+noise(11,0.11)
    wear = clip((noise(4)+slub*.65 + grain*.55-2.02)*.72)
    # Irregular tuck lines pull towards the corners of the folded envelope.
    d = np.minimum(abs(x-28),abs(x-1028))
    e = np.minimum(abs(y-26),abs(y-526))
    crimp = (np.sin(.115*d+.17*e+slub*.4)*sq(e/68)*sq(d/130))
    fold = sq((e-.39*d-17+grain*1.7)/3)*sq(d/155)
    crease = sq((e-.39*d-22+grain*1.7)/4)*sq(d/155)
    relief = .28*weave + .135*ribs + .039*pore + .067*fibres + .14*slub + .27*grain
    relief += .33*crimp + .57*crease - .49*fold + .18*wear
    v = 5.6*grain + 4*slub + 4.5*pore + 5.4*weave + 3.4*ribs + 3*fibres + 17*wear
    v += 2*crimp + 5*crease - 8*fold
    color = np.array([163,128,90], 'f') + v[...,None]
    # Front island only. Worn hand-printed ten tooth gear with an unprinted circular centre.
    dx,dy = x-244+.64*noise(5), y-364+.69*noise(5)
    r = np.hypot(dx,dy)
    phi = np.remainder(np.arctan2(dy,dx)+np.pi/10, np.pi/5)-np.pi/10
    rim = np.maximum(98-r, np.minimum(129-r*np.cos(phi),18-abs(r*np.sin(phi))))
    ink = clip(np.minimum(rim, r-54)+.42)*clip(.91+.07*slub+.05*weave-.57*wear+.082*pore)
    color += (np.array([45,36,28],'f') + v[...,None]*.48-color)*ink[...,None]
    # Narrow ochre selvage under the central strap.
    mask = (x>1090) & (y>982)
    color[mask] = np.array([165,88,33]) + v[mask,None]
    fill(0, color, relief-.11*ink, .734+.045*grain+.036*pore+.051*weave-.06*ink,
         occlusion=.965+.025*ribs-.12*fold)

def hide():
    global x,y
    y,x = np.indices((560,N),dtype='f')
    macro,pebble,pore = noise(61),noise(6,1.45),noise(1)
    cracks = sq((noise(22,1.9)+.48*noise(7)+.13*pebble)/.085)*clip(.41+noise(56)*.35)
    scuff = clip((noise(8,.24)+.6*macro+.4*noise(19)-1.85)*1.2)
    v = 9*macro+5*pebble+4*pore+32*scuff + cracks*26
    h = .37*pebble+.1*pore+.35*macro-.76*cracks-.39*scuff
    albedo = np.array([99,53,30],'f')+v[...,None]*np.array([1,.85,.72],'f')
    rough = .49+.053*pebble+.058*macro+.04*pore-.10*scuff
    # Aligned to the UVs on the two straps. Repeated at exactly 64 saddle stitches per tile.
    edge = abs(y-142)
    channel = sq((edge-88)/4.4)
    u = np.remainder(x+16,32)-16
    t = (edge-88-.128*u + .38*noise(8))
    thread = np.hypot(np.maximum(abs(u)-9,0),t)
    holes = sq((abs(u)-13)/2.7)*sq(t/4)
    stitch = clip((3.2-thread)*1.65)
    h += 1.5*sq(thread/2.8)-1.36*holes-.94*channel
    h += .67*sq((edge-109)/3)-.84*sq((edge-104)/2.15)
    albedo += (13*sq((edge-109)/4)-18*sq((edge-104)/3)-17*holes-15*channel)[...,None]
    albedo += (np.array([195,139,80])+(.3*v + 7*np.sin(x*1.9+t))[...,None]-albedo)*stitch[...,None]
    rough += .18*stitch - .09*sq((edge-109)/6)
    # Darker, burnished belt edges.
    albedo[y>472] *= .68
    fill(1120, albedo, h, rough, occlusion=.974-.36*holes-.13*channel)

def iron():
    global x,y
    y,x = np.indices((368,N),dtype='f')
    forge, tool, pit = noise(38),noise(6),noise(1)
    oxide = clip(.39*forge+.35*tool+.18*pit-.13)
    polish = clip(noise(18,.2)*.46+.42*forge-.28)
    v = 12*forge+6*tool+7*pit + 45*polish
    base = np.array([93,87,79],'f') + v[...,None]
    base += (np.array([53,40,28],'f')-base)*oxide[...,None]
    fill(1680, base, .37*tool+.085*pit+.3*oxide+.2*forge, .36+.26*oxide-.14*polish+.04*pit,
         metal=.96-.57*oxide, occlusion=.99-.12*oxide)

if __name__ == "__main__":
    args=argparse.ArgumentParser()
    args.add_argument('root', type=Path)
    root=args.parse_args().root.resolve()
    if root.is_relative_to(Path("F:/FPSGAMEData/ArtProduction/SourceAssets/Items/EngineeringMaterials").resolve()):
        raise ValueError("Select a separate candidate directory")
    out=root/'Textures'
    out.mkdir(parents=True,exist_ok=False)
    linen()
    hide()
    iron()
    for channel, image in maps.items():
        path=out/f"T_EngineeringMaterials_{channel}.png"
        if not cv2.imwrite(str(path), np.ascontiguousarray(image[::-1,:,::-1])):
            raise OSError(path)
        print(path)
