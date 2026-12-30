from pathlib import Path
import os
tool=Path(__file__).resolve().parent
root=tool.parents[3]
WORK=root/'Work'/tool.parent.name/tool.name
library=Path(os.getenv('FPS_ART_ROOT','F:/FPSGAMEData/ArtProduction/SourceAssets'))/'Weapons'/tool.parent.name
DEST=library/tool.name
donor=library/'Game_R1'
model=library/'Model_R5'
def out(folder):
    p=DEST/folder;p.mkdir(parents=True,exist_ok=True);return p
