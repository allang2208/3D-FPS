import os,sys,shutil
from pathlib import Path
HERE=Path(__file__).resolve().parent
PARENT=HERE.parent
PROJECT=PARENT.parents[2]
WORK=PROJECT/'Work'/PARENT.name/'R4'
MASTER=WORK/'Master'
SOURCE=MASTER/'01_Images'
HEIGHT=MASTER/'02_Relief'
REVIEW=WORK/'Review'
OLD=WORK.parent/'R3'
for p in [SOURCE,HEIGHT,REVIEW,MASTER/'Textures']:p.mkdir(exist_ok=True,parents=True)
sys.path.append(str(PARENT))
sys.dont_write_bytecode=True
