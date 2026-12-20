"""Copy the actual T5 paving inputs and T7 scans into a private UE content root."""
import json,os,re,shutil
from pathlib import Path
stage=Path(os.environ['BW_STAGE'])
project=Path.cwd()
(stage/'Config').mkdir(exist_ok=True,parents=True)
(stage/'TB.uproject').write_text(json.dumps(dict(FileVersion=3,EngineAssociation='5.8',Plugins=[dict(Name=p,Enabled=True) for p in ('PythonScriptPlugin','EditorScriptingUtilities')])))
(stage/'Config/DefaultEngine.ini').write_text('[ConsoleVariables]\nInterchange.FeatureFlags.Import.FBX=False\n')
template='Dungeons/HedgeMaze/WhisperSocketV32/M_WG_RadialFlags'
deps={template,'Weather/Materials/MPC_FPS_Weather'}
deps.update(item.decode() for item in re.findall(rb'/Game/([A-Za-z_0-9/]+)',(project/'Content'/(template+'.uasset')).read_bytes()))
for prefix,suffixes in [('UnrealNormandy/Textures/T_StoneSurface_00A_',('BaseColor','Normal','RHAOM')),
    ('UnrealNormandy/Textures/T_LC_RockBasaltLichen_00A_',('Albedo','Normal','RHAOM')),
    ('Dungeons/HedgeMaze/Textures/T_HMV3_branch_mossy_3d_',('BC','N')),
    ('Dungeons/HedgeMaze/ThornBellCourtR2/T_TB_Trim',('','_N'))]:
    deps.update(prefix+i for i in suffixes)
for dep in sorted(deps):
    target=Path('Content')/(dep+'.uasset')
    (stage/target).parent.mkdir(exist_ok=True,parents=True)
    shutil.copy2(project/target,stage/target)
(stage/'stone-dependencies.json').write_text(json.dumps(sorted(deps),indent=2))
print('Staged',len(deps),'read-only dependencies')
