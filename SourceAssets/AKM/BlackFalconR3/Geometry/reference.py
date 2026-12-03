"""Trace visible artwork landmarks on the supplied image; positions are image pixels."""
import json
import os
from pathlib import Path
from PIL import Image, ImageDraw

PROJECT=Path(__file__).resolve().parents[4]
BASE=(PROJECT/"Content").resolve().parent/"ArtProduction/SourceAssets/Weapons/AKMBlackFalcon"
OUT=Path(os.environ.get("BF_GEOMETRY_OUT",BASE/"R3/Body"))
ANGLE=-19.15
HEEL, END=80.,400.
# Coordinates in the de-rolled close photograph. The first window contains a
# bright reflection. Its exterior contour is still visible around this patch.
WINDOWS=[(135,166.5,175.5,176.1),(185.2,166.6,225.5,176.2),
         (235.0,166.8,275.65,176.4),(285.0,167.1,325.25,176.65),
         (334.5,167.3,375.3,176.85)]
SLITS=[(133.1,191.5,173.9,196.75),(182.5,191.6,223.1,197.0),
       (232.2,191.9,272.6,197.05),(281.5,192.0,322.3,197.2),
       (331.2,192.2,371.8,197.4)]
UPPER_DOTS=[(154.9,157.0,2.9),(204.8,157.45,3.12),
            (254.55,158.0,2.95),(304.5,158.1,3.05)]
LOWER_DOTS=[(154.75,184.2,3.16),(204.65,184.4,3.07),(254.35,184.45,3.05),
            (304.2,184.75,3.15),(354.0,184.9,3.12)]


def measure():
    OUT.mkdir(parents=True,exist_ok=True)
    source=BASE/"R3/Reference/ForeReference.png"
    image=Image.open(source).convert("RGB").rotate(ANGLE,resample=Image.Resampling.BICUBIC,expand=True)
    view=image.resize((image.width*3,image.height*3),Image.Resampling.LANCZOS)
    pen=ImageDraw.Draw(view)
    for rect in WINDOWS:
        pen.rounded_rectangle(tuple(round(3*n) for n in rect),radius=5,outline=(255,191,62),width=2)
    for rect in SLITS:
        pen.rounded_rectangle(tuple(round(3*n) for n in rect),radius=4,outline=(92,217,208),width=2)
    for x,y,r in UPPER_DOTS+LOWER_DOTS:
        pen.ellipse(tuple(round(n*3) for n in (x-r,y-r,x+r,y+r)),outline=(251,130,104),width=2)
    view.crop((65*3,109*3,409*3,214*3)).save(OUT/"fore-photo-landmarks.png")
    report={"reference":str(source),"rotation_degrees":ANGLE,"frame_pixels":list(image.size),
            "visual_fore_limits_x":[HEEL,END],"main_windows":WINDOWS,"lower_slits":SLITS,
            "upper_dimples":UPPER_DOTS,"lower_dimples":LOWER_DOTS,
            "full_photo_deskewed_picks_x":{"receiver_back":381,"fore_heel":710,"fore_end":1028},
            "estimated_pixel_uncertainty":2,
            "observed":"Five wide filleted rectangles, five flatter bottom recesses, four small upper marks and five lower marks, a rear triangular descending tip, an upper front bevel flowing into a short blunt cap. A separate large upper front trim and a rear lower trim are not members of the small-dot rows.",
            "occluded":"The top accessory hides the intermediate forward crest rhythm, the grip hides part of the underside, and the opposite flank is unseen. The upright upper rear receiver ornament belongs to the factory game sights."}
    (OUT/"reference-landmarks.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf8")

if __name__=="__main__":measure()
