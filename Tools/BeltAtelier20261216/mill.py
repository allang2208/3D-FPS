"""40 mm repeating material fields. Units in the height calculations are microns."""
from pathlib import Path
import json
import numpy as np
from scipy.ndimage import gaussian_filter
from PIL import Image

R=Path("F:/FPSGAMEData/ArtProduction/BeltAtelier20261216")
T=R/'Surfaces'
T.mkdir(exist_ok=True,parents=True)
# Surface type, sRGB tint, roughness adjustment, exposed-edge gain, internal light.
styles={
 'Belt_CharcoalNylon':('Twill','424952',0,.38,0),
 'Belt_BlackWebbing':('Rib','292e36',0,.42,0),
 'Belt_OliveWebbing':('Twill','827f64',-.04,.39,0),
 'Belt_SpacerMesh':('Air','282a31',0,.2,0),
 'Belt_GraphiteShell':('Grain','353e45',.02,.57,0),
 'Belt_Gunmetal':('Satin','939faa',.045,.5,0),
 'Belt_Elastic':('Rib','25282a',.10,.25,0),
 'Belt_Tonal_Stitch':('Cord','afa786',0,.16,0),
 'Leather_Chestnut':('Hide','763d20',.022,.58,0),
 'Leather_BurnishedEdge':('Calf','4c2518',-.08,.82,0),
 'Leather_Suede':('Nap','754a34',0,.25,0),
 'Metal_AgedBrass':('Patina','ffbd62',-.02,.52,0),
 'Metal_OxidizedBrass':('Patina','996035',.10,.55,0),
 'Leather_Reinforcement':('Calf','592616',.025,.64,0),
 'Flax_Waxed_Stitch':('Cord','edbe79',0,.2,0),
 'Melee_CharcoalNylon':('Twill','484449',.035,.4,0),
 'Melee_BlackWebbing':('Rib','342a2c',-.04,.38,0),
 'Melee_SpacerMesh':('Air','272325',0,.27,0),
 'Melee_OxbloodLeather':('Hide','65261e',-.01,.7,0),
 'Melee_BurnishedEdge':('Calf','522219',-.04,.55,0),
 'Melee_GraphiteMetal':('Forged','5b606c',.015,.88,0),
 'Melee_BrushedTitanium':('Satin','c6c6bc',0,.54,0),
 'Melee_DarkLining':('Nap','2e2222',0,.19,0),
 'Melee_Tonal_Stitch':('Cord','c58e62',0,.42,0),
 'Arcane_IndigoLeather':('Calf','30467e',-.02,.64,0),
 'Arcane_BurnishedEdge':('Calf','191e45',-.055,.6,0),
 'Arcane_NavyLining':('Nap','232942',0,.3,0),
 'Arcane_SatinSilver':('Satin','d2deff',-.04,.52,0),
 'Arcane_OxidizedSilver':('Forged','444b74',-.06,.62,0),
 'Arcane_ChampagneBrass':('Patina','ffd579',-.07,.46,0),
 'Arcane_SilverGrey_Thread':('Cord','bbc5de',0,.13,0),
 'Arcane_SmokyVioletQuartz':('Jewel','792ed9',.025,.41,.14),
 'Arcane_RecessedRuneEnamel':('Jewel','b586ff',.08,.3,1.1),
 'Arcane_DarkRecess':('Grain','141434',0,.21,0),
 'Accent_Copper':('Patina','ef9760',-.02,.55,0),
 'Accent_Ochre':('Rib','ec9744',-.02,.32,0)
}
def lin(t):
    return [round(((v/255+.055)/1.055)**2.4,6) for v in bytes.fromhex(t)]
def tile(kind,seed):
    n=2048 if kind in ('Hide','Calf','Satin','Forged','Twill') else 1024
    y,x=np.mgrid[:n,:n].astype('f')/n
    rng=np.random.default_rng(838+seed)
    def blur(a,r):return gaussian_filter(a,r,mode='wrap')
    def grain(r=0):
        v=rng.standard_normal((n,n),dtype=np.float32)
        if r:v=blur(v,r)
        return v/v.std()
    def fog(count):
        v=rng.standard_normal((count,count),dtype=np.float32)
        from scipy.ndimage import zoom
        return zoom(v,n/count,grid_mode=True,mode='grid-wrap')
    def clip(a):return np.clip(a,0,1)
    def cos(a):return np.cos(np.pi*2*a)
    noise=grain(.6);cloud=fog(8);mottle=fog(32);fiber=fog(128)
    metal=0;shade=0;warm=0
    if kind in ('Calf','Hide'):
        # Distorted branching grain and finer stretched pores in the troughs.
        from scipy.spatial import cKDTree
        seeds=rng.random((2350 if kind=='Hide' else 4400,2))
        k=cKDTree(seeds,boxsize=1)
        dist=k.query(np.stack([(x+.002*mottle+.0006*fiber)%1,(y+.002*fog(32)+.0007*fog(128))%1],axis=-1),k=2)[0].astype('f')
        crease=blur(np.exp(-(dist[:,:,1]-dist[:,:,0])*530),1.2)
        pore=clip((-grain((1.35,2.3))-1.27)*.75)
        h=(21*fiber+15*mottle-78*crease-25*pore+3*noise)*(.62 if kind=='Calf' else 1.)
        shade=.25*crease+.10*pore
        v=.034*cloud+.036*mottle+.035*fiber-.11*crease-.08*pore+.012*noise
        warm=.022*cloud+.012*mottle
        rough=.49+.072*crease+.045*mottle+.043*pore-.035*cloud
    elif kind in ('Rib','Twill','Cord'):
        freq={'Rib':72,'Twill':60,'Cord':48}[kind]
        u=x*freq+.03*mottle;w=y*(freq if kind=='Twill' else 38)+.018*fiber
        if kind=='Twill':
            phase=(np.floor(u)+np.where(y<.5,1,-1)*np.floor(w))%4
            warp=blur((phase<2).astype('f'),n/900)
            a=cos(u+.5);b=cos(w+.5)
            yarn=(a*.58+.42*cos(w*.5))*warp+(b*.58+.42*cos(u*.5))*(1-warp)
            strand=warp*cos(5*u+w)+(1-warp)*cos(5*w-u)
        else:
            yarn=.71*cos(u+(w*.5 if kind=='Cord' else 0))+.29*cos(w)*cos(u*.5)
            strand=cos(4*u+w)
        h=42*yarn+3.8*strand+3*noise
        shade=.3*clip(-yarn+.18);v=.18*yarn+.028*strand+.035*mottle+.023*noise
        rough=.72-.099*yarn+.034*fiber
    elif kind=='Air':
        # Staggered cells with a knitted rim.
        u=x*16;w=y*18
        d=np.hypot((u+.5*(np.floor(w)%2))%1-.5,w%1-.5)
        hole=clip((.37-d)*10);lip=np.exp(-((d-.39)*19)**2)
        h=-360*hole+56*lip+10*cos(96*x+32*y)+5*noise
        shade=.74*hole;v=.1*lip-.51*hole+.03*fiber;rough=.79+.13*hole
    elif kind in ('Patina','Forged','Satin'):
        brush=grain((.58,n*.045))
        pit=clip((-fiber-.58*mottle-1.31)*1.1)
        age={'Satin':.20,'Patina':.86,'Forged':.56}[kind]
        # Short scuffs in a second direction, no baked highlights.
        scuff=clip((grain((n*.004,.55))-2.28)*.85)
        h=2.8*brush+1.2*noise-7*scuff+age*(25*mottle-29*pit+9*fiber)
        shade=.18*pit*age;v=.032*brush+.018*noise+.045*scuff+age*(.054*mottle+.047*cloud-.24*pit)
        warm=.07*(cloud-2*pit)*age
        metal=.98-.43*pit*age
        rough=.28+.11*age+.032*brush+.062*scuff+age*(.064*mottle+.14*pit)
    elif kind=='Jewel':
        vein=clip((.16-np.abs(cloud*.52+.24*mottle+.012*fiber))*7)
        ray=cos(4*x-6*y+.11*mottle)
        h=.42*noise+2*vein;v=.20*ray+.28*vein+.19*cloud
        warm=.20*cloud+.1*ray;rough=.14+.09*vein+.025*fiber
        metal=.23
    elif kind=='Grain':
        h=5*noise+8*fiber;v=.037*noise+.03*cloud+.024*fiber;rough=.47+.038*fiber+.025*noise
    else:
        nap=grain((2.8,.8));h=10*nap+5*noise+9*fiber
        v=.061*nap+.067*mottle+.065*cloud+.04*fiber;rough=.88+.044*fiber+.025*noise
    h=blur(h,.65)
    np.savez_compressed(T/(kind+'.npz'),microns=h.astype('f'),tile_mm=40.)
    dy,dx=[(np.roll(h,-1,a)-np.roll(h,1,a))*(n/80000) for a in (0,1)]
    normal=np.stack([-dx,dy,np.ones_like(dx)],axis=2)
    normal/=np.linalg.norm(normal,axis=-1,keepdims=True)
    c=.88+v
    maps={'BaseColor':np.stack([c+warm*.46,c,c-warm],axis=2),'Normal':.5+.5*normal,
          'ORM':np.stack([1-shade+0*x,rough,metal+0*x],axis=2)}
    for label,data in maps.items():
        Image.fromarray((255*clip(data)+.5).astype('uint8')).save(T/f'T_{kind}_{label}.png',compress_level=3)
    print(kind,n,flush=True)
    return n
if __name__=='__main__':
    import sys
    types=json.loads((R/'mill.json').read_text())['tiles'] if len(sys.argv)>1 else {}
    for n,k in enumerate(sorted(set(v[0] for v in styles.values()))):
        if len(sys.argv)==1 or k in sys.argv[1:]:types[k]=tile(k,n)
    recipe={k:dict(tile=tile_name,rgb=lin(rgb),rough=rough,edge=edge,light=glow) for k,(tile_name,rgb,rough,edge,glow) in styles.items()}
    (R/'mill.json').write_text(json.dumps(dict(tiles=types,styles=recipe),indent=2),encoding='utf8')
