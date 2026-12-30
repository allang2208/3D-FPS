"""Select and measure grizzly dens from UGrizzlyHabitatAuditCommandlet's saved-map survey.
Run on the game project workstation. Distances in the output CSV are in metres.
The planning tool writes working files only. Reviewed coordinates live in native source.
"""
from pathlib import Path
import csv, json, sys, os, re, struct
import numpy as np
from scipy import ndimage as nd
from scipy.spatial import cKDTree

project=Path(__file__).resolve().parents[4]
survey=project/'Work/GrizzlyBearR11'/'Survey'
planning='--plan' in sys.argv
dest=survey/'Proposal' if planning else survey
dest.mkdir(exist_ok=True)
source=Path(os.environ.get('FPS_FOREST_SURVEY_SOURCE',
    'F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/SulfurMine-R1/TerrainBuild'))
h=source/'Terrain'
grid=np.fromfile(survey/'forest.bin',dtype=[('z','<i2'),('road','u1'),('wet','u1')]).reshape(1024,1024)
tree=np.loadtxt(survey/'trees.csv',delimiter=',',skiprows=1)[:,:2]/100
sites={}
for name,x,y,r in list(csv.reader((survey/'sites.csv').open()))[1:]:
    sites[name]=np.array([float(x),float(y),float(r)])/100
lo=sites['ForestMin'][:2]
hi=sites['ForestMax'][:2]
assert np.allclose(hi-lo,[1024,1024])
src=np.fromfile(h/'paint.rg8','u1').reshape(1025,1025,2)[:,:,0]
# Include the 1 m source road surface, UE's actual 2 m map paint and the
# authored approach splines. Count any painted corner of a metre cell.
paint=np.maximum.reduce([src[a:a+1024,b:b+1024] for a in (0,1) for b in (0,1)])
road=(grid['road']>7)|(paint>7)
lanes={}
for path in sorted(h.glob('*.csv')):
    lanes[path.stem]=np.loadtxt(path,delimiter=',',skiprows=1,usecols=(0,1))
for name,x,y in list(csv.reader((survey/'routes.csv').open()))[1:]:
    lanes.setdefault(name,[]).append([float(x)/100,float(y)/100])
lanes['EastBridge']=[[58.5,565.5],[58.5,584.5]]
trace=np.zeros_like(road)
for points in lanes.values():
    xy=np.asarray(points)
    for a,b in zip(xy,xy[1:]):
        p=np.floor(np.linspace(a,b,2+int(np.linalg.norm(b-a)*4))-lo).astype(int)
        x,y=p[((p>=0)&(p<1024)).all(axis=1)].T
        trace[y,x]=True
road |= nd.distance_transform_edt(~trace)<=4.5
water=grid['wet']>0
# Fine woodland pools are baked at 25 cm spacing. Include small edge
# fragments that may not occupy the centre of a sampled metre square.
pool=np.fromfile(h/'Grass/pond_wet.u8','u1').reshape(4097,4097)
water |= pool[:-1,:-1].reshape(1024,4,1024,4).max(axis=(1,3))>0
# Include the full bank cells bordering wet depth vertices, including sub-metre shallows.
raw=(h/'river-lake.bin').read_bytes()
_,_,x0,y0,w,hg=struct.unpack_from('<6i',raw)
wet=np.frombuffer(raw,dtype='<i2',count=w*hg*4,offset=52)[1::4].reshape(hg,w)>0
water[int(y0-lo[1]):int(y0-lo[1])+hg-1,:] |= np.logical_or.reduce(
    [wet[a:a+hg-1,b:b+w-1] for a in (0,1) for b in (0,1)])
# Coordinates are cell centres. Subtract a full diagonal for raster boundary error.
dr=nd.distance_transform_edt(~road)-1.42
dw=nd.distance_transform_edt(~water)-1.42
Y,X=np.indices(road.shape,dtype=float)
X+=lo[0]+.5
Y+=lo[1]+.5
camp=np.full_like(X,np.inf)
for x,y,r in sites.values():
    if r>0:camp=np.minimum(camp,np.hypot(X-x,Y-y)-r)
vx,vy,_=sites['Village']
# The exterior wall half extents are 65 m by 50 m, rotated 90 degrees.
# Use the larger grading pad (70 by 55 m) and include the chapel in it.
dv=np.hypot(np.maximum(0,np.abs(X-vx)-55),np.maximum(0,np.abs(Y-vy)-70))
slope=np.hypot(*np.gradient(grid['z'].astype(float)/100))
peak=nd.maximum_filter(slope,size=9)
field=nd.uniform_filter(slope,size=43)
edge=np.minimum.reduce([(X-lo[0])%256,(Y-lo[1])%256,(hi[0]-X)%256,(hi[1]-Y)%256])
footprint=24+3.6
# A player on the verge should stay beyond the bear's 21 m passive
# acquisition distance, even at the outermost part of a patrol.
ok=(edge>=32)&(dr>footprint+25)&(dw>footprint+14)&(camp>footprint+35.5)&(dv>footprint+40)
ok &= (peak<.38)&(field<.34)
qy,qx=np.nonzero(ok)
pts=np.stack([X[ok],Y[ok]],axis=-1)
index=cKDTree(tree)
dist,nb=index.query(pts,k=16,distance_upper_bound=24.)
counts=np.isfinite(dist).sum(axis=1)
offsets=tree[np.minimum(len(tree)-1,nb)]-pts[:,None,:]
quarter=(offsets[:,:,0]>0)*2+(offsets[:,:,1]>0)
sectors=sum(((quarter==i)&np.isfinite(dist)).any(axis=1).astype(int) for i in range(4))
# Check trees beyond the patrol circle too. Prefer a clear centre surrounded by
# mature timber, on level terrain close to the middle of the district.
inner=(dist<=16).sum(axis=1)
dense=index.query_ball_point(pts,42.,return_length=True)
suitable=(counts>=5)&(sectors>=3)&(dist[:,0]>=5.25)&(dense>=13)&(inner>=2)
sector=np.floor((pts-lo)/256).astype(int)
cell=sector[:,0]+4*sector[:,1]
score=(counts*3.3+dense*.65+sectors*3+np.minimum(9,dist[:,0])*.8-
       21*field[ok]-16*peak[ok]+np.minimum(95,dr[ok])*.04+edge[ok]*.06)
candidates=[np.flatnonzero(suitable&(cell==i)) for i in range(16)]
# Reserve the most constrained territories first, and enforce separation for
# every possible cross-district combination, including all alternate dens.
picks=[[] for _ in range(16)]
for k in range(3 if planning else 0):
    for i in sorted(range(16),key=lambda z:len(candidates[z])):
        ids=candidates[i]
        if not len(ids):continue
        safe=np.ones(len(ids),dtype=bool)
        for j,prior in enumerate(picks):
            for r in prior:
                delta=np.linalg.norm(pts[ids]-pts[r],axis=1)
                safe&=delta>=(160.1 if i!=j else 9.)
        if k:
            if not picks[i]:continue
            safe&=np.linalg.norm(pts[ids]-pts[picks[i][0]],axis=1)<42
        ids=ids[safe]
        if len(ids):picks[i].append(int(ids[np.argmax(score[ids])]))
if not planning:
    # Always report the actual positions checked in UE. New terrain heights can
    # affect the optional planner's ranking, even between two valid locations.
    log=(survey.parent/'map-review.log').read_text(encoding='utf-8',errors='replace')
    audited=re.findall(r'GRIZZLY_DEN zone=(\d+) option=(\d+) xy=(-?\d+),(-?\d+) trees=\d+ safe=(\d+)',log)
    if not audited:raise RuntimeError('No engine site records')
    for z,option,x,y,safe in audited:
        i=int(z)-1
        r=np.flatnonzero((pts[:,0]==int(x)/100.)&(pts[:,1]==int(y)/100.))
        if safe!='1' or len(r)!=1 or cell[r[0]]!=i or int(option)!=len(picks[i])+1:
            raise RuntimeError(f'Invalid site: zone {z} option {option}')
        if not suitable[r[0]]:raise RuntimeError(f'Tree clearance failed: zone {z} option {option}')
        picks[i].append(int(r[0]))
table=[]
for i,ids in enumerate(picks):
    for k,r in enumerate(ids):
        y,x=qy[r],qx[r]
        table.append(dict(zone=i+1,option=k+1,x_m=X[y,x],y_m=Y[y,x],ground_m=grid['z'][y,x]/100,
            road_m=dr[y,x],water_m=dw[y,x],camp_edge_m=camp[y,x],village_edge_m=dv[y,x],
            trees_24m=counts[r],trees_42m=dense[r],nearest_tree_m=dist[r,0],quadrants=sectors[r]))
print('available',list(map(len,candidates)),'options',list(map(len,picks)))
if not table:raise RuntimeError('No covered woodland sites.')
with (dest/'dens.csv').open('w',newline='',encoding='utf-8-sig') as stream:
    f=csv.DictWriter(stream,fieldnames=table[0]);f.writeheader()
    for row in table:f.writerow({a:round(b,3) for a,b in row.items()})
pairs=[(float(np.linalg.norm(pts[r]-pts[s])),i+1,j+1) for i,q in enumerate(picks)
    for j,p in enumerate(picks[:i]) for r in q for s in p]
summary=dict(occupied=sum(bool(q) for q in picks),points=len(table),closest_pair=min(pairs) if pairs else None,
    route_sets=list(lanes),harvest_trees=len(tree),paint_changed_cells=int(np.sum(grid['road'][::2,::2]!=src[1::2,1::2])),
    reserve_m=footprint,clearance={})
for key in ['road_m','water_m','camp_edge_m','village_edge_m']:
    near=min(table,key=lambda r:r[key])
    summary['clearance'][key]={'zone':int(near['zone']),'option':int(near['option']),
        'from_home':round(float(near[key]),3),'outside_patrol_body':round(float(near[key]-footprint),3)}
if not pairs or min(pairs)[0]<160:raise RuntimeError('Territory overlap')
print(summary)
(dest/'summary.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')
lines=['// Generated from the authored L_ForestPathVillage survey. Units: cm.',
       '// One resident per row. Alternatives stay in that same district.',
       '#pragma once','#include "CoreMinimal.h"','namespace GrizzlyForestSites','{',
       '    struct FZone { int32 Count; FIntPoint Sites[3]; };',
       '    inline const FZone Zones[16] = {']
for i,q in enumerate(picks):
    coords=['{%d,%d}'%tuple(np.rint(pts[r]*100).astype(int)) for r in q]+['{0,0}']*(3-len(q))
    lines.append('        {%d,{%s}}, // %02d'%(len(q),','.join(coords),i+1))
lines+=['    };','}']
text='\n'.join(lines)+'\n'
if not planning and text.strip()!=(project/'Source/FPSGAME/Monsters/GrizzlyForestSites.h').read_text(encoding='utf-8-sig').strip():
    raise RuntimeError('UE audit does not match the current list of dens')
(dest/'GrizzlyForestSites.h').write_text(text,encoding='utf-8')
