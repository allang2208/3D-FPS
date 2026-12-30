from pathlib import Path
import os
TOOL=Path(__file__).resolve().parent
ROOT=TOOL.parents[3]
WORK=ROOT/'Work'/TOOL.parent.name/'R5'
LIB=Path(os.getenv('FPS_ART_ROOT','F:/FPSGAMEData/ArtProduction/SourceAssets'))/'Weapons'
DEST=LIB/TOOL.parent.name/'Model_R5'
REVIEW=Path(os.getenv('FPS_ART_REVIEWS','F:/FPSGAMEData/ArtReviews'))/'Weapons'/TOOL.parent.name/'Model_R5'
REF=DEST.parent/'Model_R1/Reference/Pulse18_user.png'
def out(sub=''):
    p=DEST/sub;p.mkdir(exist_ok=True,parents=True);return p
