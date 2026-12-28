from pathlib import Path
from PIL import Image, ImageFilter
import sys,os,shutil
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parents[1]/'PistolGripSurfaces_20261226'))
import step4b_compose_icons as comp
out=Path(os.getenv('FPS_ART_DATA','F:/FPSGAMEData'))/'ArtProduction/SourceAssets/Weapons'/here.parent.name/here.name
ICONS_OUT=out/'IconsOut'
(ICONS_OUT/'FramedFirearms').mkdir(exist_ok=True,parents=True)
CONTENT_ICONS=here.parents[3]/'Content/ColdSteelData/AttachmentIcons20260913'
raw_im=Image.open(Path(os.getenv('FPS_ART_DATA','F:/FPSGAMEData'))/'ArtReviews/Weapons'/here.parent.name/here.name/'GripIcon.png').convert('RGBA')
raw_1024 = comp.crop_and_fit(raw_im, 1024, 0.84)

med_base, MW, MH = comp.load_medallion_base()
fit_med = comp.crop_and_fit(raw_im, MW, 0.72)
alpha = fit_med.split()[3]
shadow = Image.new("RGBA", (MW, MH), (0, 0, 0, 0))
shadow.paste((0, 0, 0, 195), (12, 16), alpha)
shadow = shadow.filter(ImageFilter.GaussianBlur(14))
framed = Image.alpha_composite(med_base, shadow)
framed = Image.alpha_composite(framed, fit_med)

ICON_STEM = "ue_desert_eagle_reargrip_de50_red_spine"
raw_1024.save(ICONS_OUT / f"{ICON_STEM}.png")
framed.save(ICONS_OUT / "FramedFirearms" / f"{ICON_STEM}.png")

# Deploy PNGs into Content/ColdSteelData/AttachmentIcons20260913/{,FramedFirearms/}
shutil.copy2(ICONS_OUT / f"{ICON_STEM}.png", CONTENT_ICONS / f"{ICON_STEM}.png")
shutil.copy2(ICONS_OUT / "FramedFirearms" / f"{ICON_STEM}.png", CONTENT_ICONS / "FramedFirearms" / f"{ICON_STEM}.png")
