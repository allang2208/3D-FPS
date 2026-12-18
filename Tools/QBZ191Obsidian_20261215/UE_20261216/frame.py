"""Make grayscale modification cards with the project's framed firearm renderer."""
from pathlib import Path
import json,importlib.util
from PIL import Image, ImageOps
t=Path(__file__).resolve().parent;root=t.parents[2]
w=root/'Work/QBZ191ObsidianUE_20261216'
frame=root/'Tools/HK416HeavyHydraulic_20261214/step4_render_gunsmith_icon.py'
spec=importlib.util.spec_from_file_location('obs_frame',frame)
plate=importlib.util.module_from_spec(spec);spec.loader.exec_module(plate)
plate.REV=w/'Plates';plate.REV.mkdir(exist_ok=True)
plate.ICON_BASE=w/'AttachmentIcons20260913'
plate.ICON_FRAMED=plate.ICON_BASE/'FramedFirearms'
plate.ICON_FRAMED.mkdir(exist_ok=True,parents=True)
for name in json.loads((w/'icons_source.json').read_text()):
 plate.RAW_OUT=w/'Raw'/(name+'.png')
 plate.ICON_NAME=plate.RAW_OUT.name
 plate.compose_medallion()
 for path in (plate.ICON_FRAMED/plate.ICON_NAME,plate.ICON_BASE/plate.ICON_NAME):
  with Image.open(path) as raw:
   neutral=ImageOps.grayscale(raw).convert('RGBA')
   neutral.putalpha(raw.getchannel('A'))
  neutral.save(path)
name='ue_qbz191_qbz191_obsidian_system.png'
(w/'Icons').mkdir(exist_ok=True)
with Image.open(w/'Raw'/name) as raw:
 icon=raw.crop(raw.getchannel('A').getbbox());icon.thumbnail((1002,486),Image.Resampling.LANCZOS)
 art=Image.new('RGBA',(1024,512))
 art.alpha_composite(icon,((1024-icon.width)//2,(512-icon.height)//2))
 art.save(w/'Icons'/name)
