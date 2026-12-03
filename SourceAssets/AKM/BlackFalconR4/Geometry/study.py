"""Evaluate only the photographed portions of the game artwork after export."""
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont


HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/"BlackFalconR3/Geometry"))
import measure_projection as m
from reference import ANGLE,BASE


OUT=BASE/"R4/Body"
m.NAMES=["BF_Coat","BF_Steel","BF_Polymer","BF_ForeBand","BF_Liner"]
art=json.loads((OUT/"export.json").read_text(encoding="utf8"))
reference=json.loads((BASE/"R3/Body/reference-landmarks.json").read_text())


def sample(arr,u,v):
    return arr[int((v-m.V0)*m.SCALE),int((u-m.U0)*m.SCALE)]


summary={"reference_pixel_span":320,"window_rows":{},
         "scope":"Surface visibility in the printed camera plane, unobstructed lower and central apertures only."}
plates=[]
for tag,path in (("R3",BASE/"R3/PocketFinish"/art["glb"]),("R4",OUT/art["glb"])):
    for side in (1,-1):
        depth,mat,normal=m.raster(path,art,side)
        donor=m.donor_skin(art,side)
        rows={}
        for row in ("main_windows","lower_slits","upper_dimples","lower_dimples"):
            boxes=reference[row]
            measurements=[]
            for mark in boxes:
                if len(mark)==3:
                    u,v,r=mark
                    l,t,right,b=u-r,v-r,u+r,v+r
                else:
                    l,t,right,b=mark
                    u,v=(l+right)*.5,(t+b)*.5
                y0,y1=[int((s-m.V0)*m.SCALE) for s in (t+.75,b-.75)]
                x0,x1=[int((s-m.U0)*m.SCALE) for s in (l+.9,right-.9)]
                region=(slice(y0,y1),slice(x0,x1))
                section=depth[region]
                wall=sample(depth,l-2.4,v)
                visible=section[mat[region]==(5 if tag=="R4" else 3)]
                measurements.append({"liner_visibility":round(float(len(visible)/section.size),3),
                   "median_setback":round(float(wall-np.median(visible)),3) if len(visible) else None,
                   "wood_in_front":int(np.sum((donor[region]>section+.01) & (mat[region]>0))),
                   "reversed_front_pixels":int(np.sum(normal[region]<0))})
            rows[row]=measurements
        summary["window_rows"][f"{tag} side {side}"]=rows
        if side==1:
            u=np.arange(m.WW)[None,:]/m.SCALE+m.U0
            v=np.arange(m.HH)[:,None]/m.SCALE+m.V0
            use=(u>110)&(u<374)&(v>119)&(v<145)&(mat>0)
            summary[tag+"_upper_native_overlap_pixels"]=int(((donor>depth+.01)&use).sum())
            if tag=="R4":
                back_read=(u>145)&(u<310)&(v>129)&(v<139.7)
                for l,t,right,b in [(174.5,132.1,213.2,137.3),(224.,132.45,262.3,137.3),(273.,132.65,309.5,137.4)]:
                    back_read=back_read&~((u>l-.4)&(u<right+.4)&(v>t-.4)&(v<b+.4))
                summary["liner_pixels_on_solid_upper_band"]=int(((mat==5)&back_read).sum())
            dy,dx=np.gradient(np.where(mat>0,depth,0.))
            light=np.clip(-dy*.94-dx*.3,-.44,.9)
            tones=np.array([[86,90,94],[97,101,106],[83,88,94],[40,43,47],[54,59,67],[34,37,43]])[mat]
            col=np.where(mat[:,:,None]>0,tones*(1+light[:,:,None]),tones)
            plates.append(Image.fromarray(np.uint8(np.clip(col,0,255))))
summary["raised_factory_sight_screen_channel"]=m.raised_sight_clearance(OUT/art["glb"])
summary["nonfunctional_purpose"]="Graphic shadow, mask and silhouette audit of the game asset."
report=OUT/"geometry-check.json"
report.write_text(json.dumps(summary,indent=2)+"\n",encoding="utf8")
photo=Image.open(BASE/"R3/Reference/ForeReference.png").convert("RGB").rotate(ANGLE,Image.Resampling.BICUBIC,expand=True)
photo=photo.resize((photo.width*m.SCALE,photo.height*m.SCALE),Image.Resampling.LANCZOS)
photo=photo.crop((m.U0*m.SCALE,m.V0*m.SCALE,m.U0*m.SCALE+m.WW,m.V0*m.SCALE+m.HH))
board=Image.new("RGB",(m.WW,3*(m.HH+36)),(31,33,36))
pen=ImageDraw.Draw(board);font=ImageFont.truetype("C:/Windows/Fonts/msyh.ttc",21)
for i,(im,title) in enumerate(zip([photo,*plates],["参考近照","R3 · 同比例轮廓及表面","R4 · 同比例轮廓及表面"])):
    pos=i*(m.HH+36)
    pen.text((8,pos+3),title,fill=(235,237,238),font=font)
    board.paste(im,(0,pos+36))
board.save(OUT/"fore-geometry-study.jpg",quality=94)
for k,v in summary["window_rows"].items():
    for row,measure in v.items():
        print(k,row,[(i["liner_visibility"],i["median_setback"],i["wood_in_front"],i["reversed_front_pixels"]) for i in measure])
print(summary["raised_factory_sight_screen_channel"],summary.get("R4_upper_native_overlap_pixels"))
if "--ready" in sys.argv:
    for side in (-1,1):
        rows=summary["window_rows"][f"R4 side {side}"]
        assert all(len(rows[key])==n for key,n in (("main_windows",5),("lower_slits",5),("upper_dimples",4),("lower_dimples",5)))
        assert all(cell["liner_visibility"]>.88 and cell["wood_in_front"]==0 and cell["reversed_front_pixels"]==0
                   for row in rows.values() for cell in row)
    assert summary["R4_upper_native_overlap_pixels"]==0 and summary["liner_pixels_on_solid_upper_band"]==0
    assert summary["raised_factory_sight_screen_channel"]["channel_crossings"]==0
    for key in ("master","fbx","glb"):
        assert hashlib.sha256((OUT/art[key]).read_bytes()).hexdigest()==art["sha256"][key]
    art["geometry_check"]=str(report)
    art["source_study"]=[str(OUT/name) for name in ("fore-geometry-study.jpg","R4-profile.png","R4-three-quarter.png")]
    path=OUT/"mesh.json.tmp"
    path.write_text(json.dumps(art,indent=2)+"\n",encoding="utf8")
    path.replace(OUT/"mesh.json")
