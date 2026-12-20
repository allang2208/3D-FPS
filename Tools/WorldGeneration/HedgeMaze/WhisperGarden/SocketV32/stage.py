"""Stage only the local base stone graph, its published scan maps and the cast bronze trim."""
from pathlib import Path
import re,shutil,os
stage=Path(os.environ['WG_STAGE'])/'Content'
master="Fluids/GardenWeather/M_GW_HM_V6_FlagstoneRelief"
names={master,'Dungeons/HedgeMaze/ThornBellCourtR2/T_TB_Trim','Dungeons/HedgeMaze/ThornBellCourtR2/T_TB_Trim_N'}
names.update(x.decode() for x in re.findall(rb'/Game/([A-Za-z_0-9/]+)',(Path('Content')/(master+'.uasset')).read_bytes()))
for name in sorted(names):
    path=Path(name+'.uasset')
    (stage/path).parent.mkdir(exist_ok=True,parents=True)
    shutil.copy2(Path('Content')/path,stage/path)
print('Staged',len(names),'dependencies')
