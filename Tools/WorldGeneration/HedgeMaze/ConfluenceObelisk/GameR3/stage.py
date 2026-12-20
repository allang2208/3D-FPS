"""Only read the referenced T7 stone and T4 bronze materials, never publish dependencies."""
from pathlib import Path
import os,json,shutil,re
root=Path(os.environ['HC_STAGE'])
(root/'Config').mkdir(parents=True,exist_ok=True)
(root/'TB.uproject').write_text(json.dumps(dict(FileVersion=3,EngineAssociation='5.8',Plugins=[dict(Name=p,Enabled=True) for p in ('PythonScriptPlugin','EditorScriptingUtilities')])))
(root/'Config/DefaultEngine.ini').write_text('[ConsoleVariables]\nInterchange.FeatureFlags.Import.FBX=False\n')
deps={'Weather/Materials/MPC_FPS_Weather'}
for name in ['Dungeons/HedgeMaze/BrokenWingCourtR2/M_BW2_CourtStone','Dungeons/HedgeMaze/ThornBellCourtR2/M_TB_AgedBronze']:
    deps.add(name)
    deps.update(i.decode() for i in re.findall(rb'/Game/([_a-zA-Z0-9/]+)',(Path('Content')/(name+'.uasset')).read_bytes()))
for d in sorted(deps):
    rel=Path('Content')/(d+'.uasset')
    (root/rel).parent.mkdir(parents=True,exist_ok=True)
    shutil.copy2(rel,root/rel)
(root/'dependencies.json').write_text(json.dumps(sorted(deps),indent=2))
