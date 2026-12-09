# VillageChefNPC20261207（村庄酒馆主厨 · 主厨巴纳比）

按 `WORKFLOW.md §4.1` 双盘存储规范，本目录在 D 盘保留轻索引与头部三视图，重源文件、贴图与质检图统一落盘 F 盘：

- **Meshy 头部源资产（F 盘）**：`F:\FPSGAMEData\ArtProduction\SourceAssets\NPC\VillageChefNPC20261207\MeshySource\Meshy_ChefHead_20261207.glb`
- **PBR 贴图与双耳去发污修补输出（F 盘）**：`F:\FPSGAMEData\ArtProduction\SourceAssets\NPC\VillageChefNPC20261207\Textures\`
- **可编辑装配源 / FBX / GeometryScript 载荷（F 盘）**：`F:\FPSGAMEData\ArtProduction\SourceAssets\NPC\VillageChefNPC20261207\AssemblyR1\`（`VillageChef_R1.blend`、`SK_VillageChef_R1.fbx`、`geometry.json.gz`）
- **UE 5.8 导入与动作回执（F 盘）**：`F:\FPSGAMEData\ArtProduction\VillageChefNPC20261207\import_receipt.json`、`MotionsR1\chef_animations_receipt.json`
- **Blender Cycles 8 视图 & UE 5.8 D3D12 实机模型/动作质检图（F 盘）**：`F:\FPSGAMEData\ArtReviews\VillageChefNPC20261207\`、`MotionsR1\QA_{ArmsCrossedLook,ApproveNod,KitchenStroll}_Strip.png`
- **UE 5.8 正式包路径**：`/Game/Characters/VillageChefNPC20261207/SK_VillageChef_R1`（`DA_ChefLOD` 4 级 LOD、`ABP_Chef_R4_Correctives`、全部贴图 `NeverStream=False`、`Config/DefaultGame.ini` AlwaysCook）及 3 套 60fps 动作 `/Game/Characters/VillageChefNPC20261207/Animations/A_Chef_{ArmsCrossedLook,ApproveNod,KitchenStroll}`
- **制作与导入脚本（D 盘）**：`Tools/VillageChef/{chef_textures.py, author_chef.py, chef_blend_export.py, import_chef_ue.py, verify_chef_d3d12_qa.py, author_chef_animations.py}`
- **C++ 接入（D 盘）**：`Source/FPSGAME/NPC/{TavernChefAnimInstance,VillageTavernChef}.{h,cpp}`、`WorldGeneration/HillsTavernSite.{h,cpp}`、`UI/ColdSteelNpcDialogue{Types.h,Catalog.cpp,Actions.cpp}`、`NPC/{ChapelDialogueComponent,ResidentConversation}`、`FPSGAMEPlayerController.{h,cpp}`、`UI/ColdSteelCookingController.cpp`
