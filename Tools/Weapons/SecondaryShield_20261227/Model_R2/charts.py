"""Develop turned parts and socket profiles with RL-01's packer. Densities target SD-01 surfaces."""
from pathlib import Path
import sys
rl=Path(__file__).resolve().parents[2]/'RedLaser_20261219'
sys.path.insert(0,str(rl))
text=(rl/'atlas.py').read_text(encoding='utf-8-sig').split("if __name__==")[0]
# Don't apply RL's per-part integer indices to SD-01, whose parts are sorted by name.
first=text.index('        scale=1.0')
last=text.index('        if lathe and',first)
text=text[:first]+'''        scale=1.
        if label.startswith(('ID ceramic','Recessed buckler','Fractured sapphire')):scale=1.94
        if label.startswith(('Shouldered side','Front shroud','Top • milled')):scale=1.28
        if label.startswith(('Black ceramic','Crown flute','Window shadow','Foreseal','Tail seal','Top • gasket','Rubber rim','Rear seal','Shadow in flute','Vent bed','Wiper seal','Backer')):scale=.57
'''+text[last:]
text=text[:text.index('        elif (9<=i')]+text[text.index('        if not len(ids):continue'):]
text=text[:text.index('            if len(a)>8')]+'''            normal=unit(per_face(P[F[a]]).sum(0))
            if label.startswith(('ID ceramic','Shouldered side','Fractured sapphire')):
                if normal[1]*V[:,:,1].mean()<-.95:factor*=.24
            elif label.startswith(('Front shroud','Recessed buckler','Steel retainer','Emitter |')) and normal[0]>.88:
                factor*=.25
            elif label.startswith(('Top •','Pad ears','Momentary pad')) and normal[2]<-.88:
                factor*=.31
            elif label.startswith('Battery end cap') and normal[0]<-.88:factor*=.25
'''+text[text.index('            add(a,q,scale*factor)'):]
exec(compile(text,str(rl/'atlas.py'),'exec'))
from nest import nest
charts=build(p,f,oi,tags)
print('Charts',len(charts),flush=True)
nested=nest(charts)
print('Packed groups',len(nested),flush=True)
uv,density=max((pack(nested,4096,4096,6,len(f),10,a) for a in [-1,.23,.61,1.05]),key=lambda x:x[1])
uv/=4096.
np.save(tmp/'uv.npy',uv)
stats=dict(charts=len(charts),groups=len(nested),area=float(abs(np.linalg.det(uv[:,1:]-uv[:,:1])).sum()*.5),
           density=float(density),gutter_px=6)
(tmp/'density.json').write_text(json.dumps(stats))
print(stats,flush=True)
