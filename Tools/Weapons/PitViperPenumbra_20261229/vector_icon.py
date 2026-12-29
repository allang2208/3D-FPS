"""Use the game's existing neutral gunsmith medallion compositor and the saved R4 hero pass."""
from pathlib import Path
import shutil,sys
from PIL import Image,ImageOps,ImageFilter
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parent/'PistolGripSurfaces_20261226'))
import step4b_compose_icons as comp
base=Path(sys.argv[1])
icon='ue_pit_viper2011_receiver_pit_viper_vector_calibration.png'
dst=base/'Icons'
(dst/'FramedFirearms').mkdir(parents=True,exist_ok=True)
im=Image.open(Path(sys.argv[2])/'Passes/LOD0_Hero.png').convert('RGBA')
gray=ImageOps.grayscale(im).point(lambda c:min(255,round(c*1.36+9)))
im=Image.merge('RGBA',(gray,gray,gray,im.getchannel('A')))
comp.crop_and_fit(im,1024,.86).save(dst/icon)
med,w,h=comp.load_medallion_base()
fg=comp.crop_and_fit(im,w,.66)
shadow=Image.new('RGBA',(w,h))
shadow.paste((0,0,0,193),(9,13),fg.getchannel('A'))
Image.alpha_composite(Image.alpha_composite(med,shadow.filter(ImageFilter.GaussianBlur(13))),fg).save(dst/'FramedFirearms'/icon)
for rel in (Path(icon),Path('FramedFirearms')/icon):
    shutil.copy2(dst/rel,here.parents[2]/'Content/ColdSteelData/AttachmentIcons20260913'/rel)
print('VC04',icon)
