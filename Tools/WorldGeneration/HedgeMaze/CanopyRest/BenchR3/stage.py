"""Private game-material authoring, project texture dependencies read-only."""
from pathlib import Path
import os,json,shutil
host=Path(os.environ['CR_HOST'])
(host/'Config').mkdir(exist_ok=True,parents=True)
(host/'TB.uproject').write_text(json.dumps(dict(FileVersion=3,EngineAssociation='5.8',Plugins=[dict(Name=p,Enabled=True) for p in ('PythonScriptPlugin','EditorScriptingUtilities')])))
(host/'Config/DefaultEngine.ini').write_text('[ConsoleVariables]\nInterchange.FeatureFlags.Import.FBX=False\n')
for item in ['Weather/Materials/MPC_FPS_Weather','Dungeons/HedgeMaze/Textures/T_HMV3_branch_mossy_3d_BC']+['UnrealNormandy/Textures/T_StoneSurface_00A_'+k for k in ('BaseColor','Normal','RHAOM')]:
    path=Path('Content')/(item+'.uasset')
    (host/path).parent.mkdir(parents=True,exist_ok=True)
    shutil.copy2(path,host/path)
