"""Keep the catalog fallback on the same framing as the live unmodified weapon."""
from paths import *
import os,shutil
path=PROJECT/'Content/ColdSteelData/Icons/ue_725.png'
previous=WORK/'ue_725.before.png'
if not previous.exists():shutil.copy2(path,previous)
if path.read_bytes() not in [previous.read_bytes(),(REVIEW/'factory.png').read_bytes()]:
    raise RuntimeError('Concurrent change to the 725 catalog png')
tmp=path.with_name('ue_725.game_r2.tmp')
shutil.copyfile(REVIEW/'factory.png',tmp)
os.replace(tmp,path)
print('Catalog PNG saved',path)
