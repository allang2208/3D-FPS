"""Render the approved V2 in the same studio at the same image scale for the redline comparison."""
from pathlib import Path
import bpy,os,sys
src=Path(__file__).resolve().with_name('studio.py')
text=src.read_text(encoding='utf-8')
text=text.replace("art/'DE50X_V2_1.blend'", "Path(os.environ.get('DE50X_V2_SOURCE','F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleArt20261216/V2/DE50X_V2.blend'))")
text=text.replace("(key+'.png')","('R1_'+key+'.png')")
exec(compile(text,str(src),'exec'),globals())
