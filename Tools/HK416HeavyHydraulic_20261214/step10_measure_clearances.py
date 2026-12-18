"""Postprocess the V8-V10 UE -HydraulicMotion -IdleGIF capture directory, no mesh or pose edits.

Positions use game-model units. Per-section bounds and a radial envelope against
visible hand vertices are diagnostic estimates, not a rigid-body collision simulation.
"""
import csv,sys,json,math
from pathlib import Path
import numpy as np
root=Path(__file__).resolve().parents[2]
batch=Path(sys.argv[1])
doc=json.loads((root/'SourceAssets/HK416Reworked20260930/authoring.json').read_text(encoding='utf-8'))
t=np.eye(4)
t[:3,3]=np.array(doc['source_to_weapon_root'])[:3,3]
matrix=np.diag([100,-100,100,1]) @ np.asarray(doc['root_matrix']) @ t @ np.diag([-.001,-.001,.001,1])
inv=np.linalg.inv(matrix)
def local(p):
    return p@inv[:3,:3].T+inv[:3,3]
v=np.fromfile(batch/'groups.f32',dtype='<f4').reshape((-1,4))
p=local(v[:,:3])
a=np.rint(v[:,3]).astype(np.int64)
mask=a%256
upper=(a//256)%256>127
mark=(a//65536)>127
records=list(csv.DictReader((batch/'motion.csv').open(encoding='utf-8-sig')))
print("Tags",np.unique(mask,return_counts=True))
# V10 tags the long rod separately and adds a second set of markers on
# top. Do not include those in the side clearance envelope.
v10=bool((mask==32).any())
travel={0:1.,32:.39,64:.06,128:-.075,255:.40} if v10 else {0:1.,64:.14,128:-.22,255:.54}
if v10:
    top=(p[:,2]>=108.)
    for side in (-1,1):
        near=top & (p[:,0]*side>0)
        band=p[near&(mask==0),1]
        supports=p[near&(mask==191),1]
        if len(band) and len(supports):
            print("V10 top",side,"shuttle",band.min(),band.max(),"stationary extent",supports.min(),supports.max())
profile={}
for side in (-1,1):
    for up,z in ((True,94.5),(False,64.5)):
        key=side,up
        profile[key]={}
        for group in travel:
            m=(p[:,0]*side>0)&(mask==group)&(upper==up)
            if v10: m &= p[:,2]<108.0
            coords=p[m]
            if not len(coords): continue
            r=np.hypot(coords[:,0]-side*25.4,coords[:,2]-z)
            yr=np.round(coords[:,1],2)
            ringy=np.unique(yr)
            radii=np.array([r[yr==y].max() for y in ringy])
            if side<0 and up:print("group",group, "n",len(coords),"Y",ringy.min(),ringy.max(),"max radius",round(r.max(),3))
            profile[key][group]=ringy,radii
def coverage(r):
    img=batch/(r['stage']+'_'+str(int(r['frame'])).zfill(2))
    file=img.with_suffix('.hand')
    hand=local(np.fromfile(file,dtype='<f4').reshape((-1,3))) if file.exists() else np.empty((0,3))
    out=[]
    for side,up in profile:
        stroke=float(r['upper_cm' if up else 'lower_cm'])*10
        parts=profile[side,up]
        moving={g:(y-travel[g]*stroke,rad) for g,(y,rad) in parts.items()}
        rod=moving[32 if v10 else 0][0]
        front=moving[128][0]
        sleeve=moving[255][0]
        braid=moving[64][0]
        yy=hand[:,1]
        dist=np.hypot(hand[:,0]-side*25.4,hand[:,2]-(94.5 if up else 64.5))
        d={}
        for g,(y,rad) in moving.items():
            # The long shaft and its raised band share an ID. Omit artificial ramps
            # outside the band when computing the hand clearance.
            radius=np.interp(yy,y,rad)
            if g==0:
                band=(yy>=207-stroke)&(yy<=224.7-stroke)
                radius=np.where(band,radius,np.minimum(radius,2.88))
            depth=np.minimum(np.minimum(yy-y.min(),y.max()-yy),radius-dist)
            d[g]=max(0,depth.max(initial=-1.))
        out.append(dict(stage=r['stage'],frame=r['frame'],side=side,row='upper' if up else 'lower',
                    stroke_mm=stroke,front_seating_mm=rod.max()-front.min(),rear_seating_mm=braid.max()-sleeve.min(),
                    slider_room_mm=(207-stroke)-sleeve.max(),hand_depth_mm=max(d.values()),hand_part=max(d,key=d.get),hand_samples=len(hand)))
    return out
rows=[s for r in records for s in coverage(r)]
summary={}
with (batch/'clearances.csv').open('w',newline='') as file:
    writer=csv.DictWriter(file,fieldnames=list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)
for stage in ('rest','first','six','resume','prime','heavy'):
    group=[r for r in rows if r['stage']==stage]
    if not group: continue
    worst=max(group,key=lambda r:r['hand_depth_mm'])
    unseated=sorted(set(int(r['frame']) for r in group if r['front_seating_mm']<0))
    for s in (-1,1):
        for name in ('upper','lower'):
            part=[r for r in group if r['side']==s and r['row']==name]
            summary.setdefault(stage,{})[str(s)+'_'+name]={
                'frames':len(part),
                'min_front_overlap_mm':round(float(min(r['front_seating_mm'] for r in part)),3),
                'front_gap_frames':[int(r['frame']) for r in part if r['front_seating_mm']<0],
                'hand_sampled_frames':sum(1 for r in part if r['hand_samples']),
                'hand_inside_frames':sum(1 for r in part if r['hand_depth_mm']>.15),
                'hand_peak_inside_envelope_mm':round(float(max(r['hand_depth_mm'] for r in part)),3)}
    print(stage,len(group)//4,'poses','travel',max(r['stroke_mm'] for r in group),'min_front/rear/slider_mm', [round(min(r[k] for r in group),3) for k in ['front_seating_mm','rear_seating_mm','slider_room_mm']], 'front_gap_frames',unseated,'hand n=',max(r['hand_samples'] for r in group),'hand_max_mm',round(worst['hand_depth_mm'],3),'part',worst['hand_part'],'frame',worst['frame'],'side',worst['side'],'row',worst['row'])

summary['finding']={'hand_intersection_estimated':any(r['hand_depth_mm']>.15 for r in rows),
                    'front_gap':any(r['front_seating_mm']<0 for r in rows)}
(batch/'contact_summary.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')
print("V8_CONTACT",summary['finding'])
