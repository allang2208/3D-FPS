"""Pull the native size/HP/loot results from the level, without starting play."""
import unreal as u,json,os
from pathlib import Path
if '-run=pythonscript' not in u.SystemLibrary.get_command_line().lower():raise RuntimeError('Commandlet only')
world=u.EditorLoadingAndSavingUtils.load_map('/Game/GameMaps/L_ForestPathVillage')
if not world:raise RuntimeError('Cannot open village for the sheet')
data=json.loads(u.ProductionHarvestSubsystem.export_surface_harvest_table(world))
if 'error' in data:raise RuntimeError(data['error'])
dst=Path(os.environ['RIVER_RAW'])
(dst/'balance.json').write_text(json.dumps(data,indent=2,ensure_ascii=False),encoding='utf8')
u.log("RIVERHARVEST exported "+str(len(data['points']))+" surface sites")
