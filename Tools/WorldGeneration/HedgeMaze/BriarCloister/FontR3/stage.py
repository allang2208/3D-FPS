"""Work on copies of the dependencies of the T3 limestone, garden detail and T4 cast bronze."""
from pathlib import Path
import os,shutil
root=Path(os.environ['BC_STAGE'])
assets=['UnrealNormandy/Textures/T_StoneSurface_00A_'+x for x in ('BaseColor','Normal','RHAOM')]
assets+=['Dungeons/HedgeMaze/Textures/T_HMV3_branch_mossy_3d_'+x for x in ('BC','N')]
assets+=['Dungeons/HedgeMaze/ThornBellCourtR2/T_TB_Trim'+x for x in ('','_N')]
assets+=['Weather/Materials/MPC_FPS_Weather']
for file in assets:
    src=Path('Content')/(file+'.uasset')
    (root/src).parent.mkdir(parents=True,exist_ok=True)
    shutil.copy2(src,root/src)
# T2 water lineage is read from the production mesh and two linked materials, never resaved.
assets=['Dungeons/HedgeMaze/BriarCloisterR1/SM_BC1_StillWater','Dungeons/HedgeMaze/PlanA32/Materials/MI_HM_A32_ClearwaterFont','Dungeons/HedgeMaze/PlanA32/Materials/M_HM_A32_ClearwaterFont','Fluids/ClearwaterV2Rain/MI_CWR_Basin','Fluids/ClearwaterV2Rain/M_CWR_Basin','Fluids/ClearwaterV2Rain/MPC_CWR_Weather','WaterMaterials/Textures/T_Cubemap','WaterMaterials/Textures/T_Noises','Clearwater/T_ClearwaterCausticsAtlas']
for file in assets:
    src=Path('Content')/(file+'.uasset')
    (root/src).parent.mkdir(parents=True,exist_ok=True)
    shutil.copy2(src,root/src)
