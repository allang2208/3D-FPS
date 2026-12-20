from pathlib import Path
import os,shutil,json
stage=Path(os.environ['BC_STAGE'])
(stage/'Config').mkdir(parents=True,exist_ok=True)
(stage/'TB.uproject').write_text(json.dumps(dict(FileVersion=3,EngineAssociation='5.8',Plugins=[dict(Name=name,Enabled=True) for name in ('PythonScriptPlugin','EditorScriptingUtilities')])))
(stage/'Config/DefaultEngine.ini').write_text('[ConsoleVariables]\nInterchange.FeatureFlags.Import.FBX=False\n')
dependencies=['Dungeons/HedgeMaze/BriarFontR3/M_BC3_Font','Weather/Materials/MPC_FPS_Weather']
dependencies+=['UnrealNormandy/Textures/T_StoneSurface_00A_'+i for i in ['BaseColor','Normal','RHAOM']]
dependencies+=['Dungeons/HedgeMaze/Textures/T_HMV3_branch_mossy_3d_'+i for i in ['BC','N']]
dependencies+=['Dungeons/HedgeMaze/ThornBellCourtR2/T_TB_Trim'+i for i in ('','_N')]
for name in dependencies:
 rel=Path('Content')/(name+'.uasset')
 (stage/rel).parent.mkdir(parents=True,exist_ok=True)
 shutil.copy2(rel,stage/rel)
