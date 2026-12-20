"""Pick an M4 slot-one rigid transform on the right-hand side.
The face offset matches the tooth crest. The height matches the clamp's bearing centre.
Use the existing shoulder for the energy shell, pending an art change."""
from source_rails import *
from fit import samples
from scipy.ndimage import maximum_filter
from scipy.spatial import cKDTree
mounts=Path(sys.argv[2])
anchors=json.loads((mounts/'layout.json').read_text())
report=[]
for b,tag in enumerate(('factory','frost','energy')):
    p=rails/f'ue_m4a1__{b}_1'
    v,f=raw(p/'receiver.bin');v[:,0]*=-1
    y=np.arange(233,412,.1);z=np.arange(47,100,.1)
    host=samples(v,f,y,z,-1)
    Y=328.0 if b==0 else 326.5 if b==1 else 328.
    for dev in ['RL01','BL01','Light']:
        inp=np.load(mounts/('Light1.npz' if dev=='Light' else f'{dev}_{b}_1.npz'))
        r=inp['p'].copy();t=inp['f']
        y0,z0=anchors[str(b)+'_-1'][dev][0]['old']
        r[:,2]*=-1
        zref=71.8
        py=round(Y-y0,2);pz=round(zref+z0,2)
        r[:,1]-=py;r[:,2]+=pz
        # Match each profile on one of the rail lands. Keep both jaw faces over the rail width.
        device=samples(r,t,y,z,1)
        use=device<110
        iy,ix=np.where(use)
        ry=slice(iy.min(),iy.max()+1);rx=slice(ix.min(),ix.max()+1)
        h=device[ry,rx]
        best=None
        for dz in range(-6,7):
            for dy in (range(-46,47,2) if dev=='Light' else range(-15,16,5)):
                s=host[ry.start+dz:ry.stop+dz,rx.start+dy:rx.stop+dy]
                gap=h-s;limit=.045-float(gap.min())
                mask=(gap+limit)<.16
                area=mask.sum()*.01
                count=min(mask[:len(mask)//2].sum(),mask[len(mask)//2:].sum())*.01
                score=min(area,82)*.32+min(count,20)*.88-abs(dz)*.37-abs(dy)*.034
                if best is None or score>best[0]:best=(score,dy,dz,limit,area,count)
        _,dy,dz,dx,area,count=best
        X=round(-dx,3);F=round(py+dy*.1,3);Z=round(pz+dz*.1,3)
        print(tag,dev,'XYZ mm',X,F,Z,'centre',round(y0+F,2),round(Z-z0,2),'land mm2',round(area,2),round(count,2))
        report.append(dict(name=tag,source=b,device=dev,position=[X,F,Z],station=[y0+F,Z-z0],near_area_mm2=float(area)))
(mounts/'solution.json').write_text(json.dumps(report,indent=2))
