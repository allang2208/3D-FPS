"""PULSE-18 / art files, project-relative recipes and local work products."""
import os
from pathlib import Path
TOOL=Path(__file__).resolve().parent
ROOT=TOOL.parents[2]
WORK=ROOT/'Work'/TOOL.name
LIB=Path(os.environ.get('FPS_ART_ROOT','F:/FPSGAMEData/ArtProduction/SourceAssets'))/'Weapons'
DEST=LIB/TOOL.name/'Model_R1'
def out(sub=''):
    d=DEST/sub
    d.mkdir(parents=True,exist_ok=True)
    return d
