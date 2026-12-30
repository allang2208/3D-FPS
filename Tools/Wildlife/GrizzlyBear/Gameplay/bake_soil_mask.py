"""Bake an original data mask from Grizzly R2 rest geometry and joint weights.
R = soil coverage; G = dry crust; B = clod/filament variation. No colour maps are read.
"""
from pathlib import Path
import numpy as np
from scipy import ndimage as nd
import struct,json,zlib,sys
out=Path(sys.argv[1])
out.mkdir(parents=True,exist_ok=True)
s=out.parent
p=s/'R2/Exports/GrizzlyBear_R2.glb'
data=p.read_bytes()
n=struct.unpack('<I',data[12:16])[0]; g=json.loads(data[20:20+n]); raw=data[28+n:]
def acc(i):
 a=g['accessors'][i];v=g['bufferViews'][a['bufferView']]; c={'VEC2':2,'VEC3':3,'VEC4':4,'SCALAR':1}[a['type']]; t={5121:'u1',5123:'<u2',5125:'<u4',5126:'<f4'}[a['componentType']];return np.frombuffer(raw,t,c*a['count'],v.get('byteOffset',0)+a.get('byteOffset',0)).reshape(-1,c)
primitive=g['meshes'][0]['primitives'][0]
attrs=primitive['attributes']
V=acc(attrs['POSITION'])
UV=acc(attrs['TEXCOORD_0'])
J=acc(attrs['JOINTS_0'])
W=acc(attrs['WEIGHTS_0'])
names=[g['nodes'][node]['name'] for node in g['skins'][0]['joints']]
legs=np.array([i for i,bone in enumerate(names) if bone.startswith(('frontFoot','frontLwr','frontHorselink','frontToe','rearFoot','rearLwr','rearLeg','rearHorselink','rearToe'))])
skin=(np.isin(J,legs)*W).sum(1)
tri=acc(primitive['indices']).reshape(-1,3).astype('i4')
size=2048
uv=UV*size-.5
# Interpolate rest-space positions, including separate masks at UV island boundaries.
field=np.zeros((size,size,4),'f4')
occupied=np.zeros((size,size),bool)
vertex=np.column_stack((V,skin))
for batch in np.array_split(tri,45):
    s0,s1,s2=np.moveaxis(uv[batch],1,0)
    lo=np.ceil(uv[batch].min(1)).astype(int).clip(0,size-1)
    hi=np.floor(uv[batch].max(1)).astype(int).clip(0,size-1)
    dx,dy=(hi-lo+1).clip(0).T
    cnt=dx*dy
    idx=np.repeat(np.arange(len(batch)),cnt)
    axis=np.arange(len(idx))-np.repeat(cnt.cumsum()-cnt,cnt)
    x=lo[idx,0]+axis%dx[idx];y=lo[idx,1]+axis//dx[idx]
    d1,d2=s1-s0,s2-s0
    det=d1[:,0]*d2[:,1]-d1[:,1]*d2[:,0]
    good=np.abs(det[idx])>1e-8
    div=np.where(good,det[idx],1)
    a,b=x-s0[idx,0],y-s0[idx,1]
    f=(a*d2[idx,1]-b*d2[idx,0])/div
    e=(b*d1[idx,0]-a*d1[idx,1])/div
    ok=good&(f>=-1e-6)&(e>=-1e-6)&(f+e<=1.000001)
    q=batch[idx[ok]];x=x[ok];y=y[ok]
    weights=np.stack([1-f-e,f,e],1)[ok]
    field[y,x]=np.einsum('ij,ijk->ik',weights,vertex[q])
    occupied[y,x]=1

def smooth(a,b,x):
    t=((x-a)/(b-a)).clip(0,1)
    return t*t*(3-2*t)
rng=np.random.default_rng(17031)
outmask=np.zeros((size,size,3),'f4')
active=occupied&(field[:,:,1]<.34)&(field[:,:,3]>.08)
x,y,z,weight=field[active].T
def noise(sx,sy=None,sz=None):
    if sy is None:sy=sx
    if sz is None:sz=sx
    raw=rng.standard_normal((71,87,67)).astype('f4')
    return nd.map_coordinates(raw,[x/sx,y/sy,z/sz],order=1,mode='grid-wrap')
patch=noise(.048,.043,.06)
mottle=noise(.021,.017,.023)
strand=noise(.003,.013,.003)
grit=noise(.0033)
clump=noise(.009)
toe=1-smooth(.026,.086,y)
# Large irregular wet smears under the pads; finer flecks higher up the pasterns.
line=.117+.043*patch+.028*mottle+.016*clump+.017*strand+.008*grit
soil=smooth(-.032,.023,line-y)*np.clip(.71+.20*toe+.15*clump+.10*grit+.1*strand,.27,1.)
specks=smooth(.72,1.24,clump*.70+grit*.65+strand*.34+.16*patch)*(1-smooth(.12,.286,y))
coverage=np.maximum(soil,.88*specks)*smooth(.16,.7,weight)*(1-smooth(.22,.32,y))
dry=np.clip(.24+.62*smooth(.018,.148,y)+.19*patch+.12*grit+.08*mottle,0,1)
grain=(.5+.16*clump+.14*strand+.14*grit+.08*mottle).clip(0,1)
outmask[active]=np.stack([coverage,dry,grain],1)
# Bleed into gutter texels only, retaining all body and face UVs.
dist,ref=nd.distance_transform_edt(~occupied,return_indices=True)
gutter=(~occupied)&(dist<6)
outmask[gutter]=outmask[ref[0][gutter],ref[1][gutter]]
data=np.rint(outmask*255).astype(np.uint8)
def chunk(tag,payload):
    return struct.pack('>I',len(payload))+tag+payload+struct.pack('>I',zlib.crc32(tag+payload))
header=struct.pack('>IIBBBBB',size,size,8,2,0,0,0)
texture=b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',header)+chunk(b'IDAT',zlib.compress(b''.join(b'\x00'+r.tobytes() for r in data),8))+chunk(b'IEND',b'')
(out/'T_Grizzly_SoilMask.png').write_bytes(texture)
info=dict(geometry='R2/Exports/GrizzlyBear_R2.glb',size=size,triangles=len(tri),joints=[names[i] for i in legs],used_texels=int(occupied.sum()),soil_texels=int((coverage>.15).sum()))
(out/'soil_source.json').write_text(json.dumps(info,indent=2))
print(info)
