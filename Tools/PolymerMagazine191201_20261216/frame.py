from pathlib import Path
import json,importlib.util
from PIL import Image,ImageOps
t=Path(__file__).resolve().parent;root=t.parents[1];w=root/'Work'/t.name/'ContourFinal_20261217'
frame=root/'Tools/HK416HeavyHydraulic_20261214/step4_render_gunsmith_icon.py'
spec=importlib.util.spec_from_file_location('magazine_plate',frame)
plate=importlib.util.module_from_spec(spec);spec.loader.exec_module(plate)
plate.REV=w/'Plates';plate.REV.mkdir(exist_ok=True)
plate.ICON_BASE=w/'AttachmentIcons20260913';plate.ICON_FRAMED=plate.ICON_BASE/'FramedFirearms'
plate.ICON_FRAMED.mkdir(exist_ok=True,parents=True)
for name in ('magazine_qbz191_obsidian_magazine','magazine_polymer_extended_magazine'):
 plate.RAW_OUT=w/'Raw'/(name+'.png')
 plate.ICON_NAME=plate.RAW_OUT.name
 plate.compose_medallion()
 for folder in (plate.ICON_BASE,plate.ICON_FRAMED):
  with Image.open(folder/plate.ICON_NAME) as raw:
   neutral=ImageOps.grayscale(raw).convert('RGBA')
   neutral.putalpha(raw.getchannel('A'))
  neutral.save(folder/plate.ICON_NAME)
