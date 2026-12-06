# DemolisherMiner（`ADemolisherMinerZombie` 爆破专家）轻量源目录入口

遵循 [制作目录与功能索引](../../Docs/Production/README.md) 与 [工程存储规则第 4.1 节](../../WORKFLOW.md#41-存储分配与文件操作边界)，所有大体积可编辑制作源、设计图、贴图、Blend 工程、Colab 动作候选与 FBX 均存放在 F 盘，本目录仅保留轻量索引与跨盘映射。

## 1. D/F 双盘落盘映射

| 用途 | 路径 | 盘符归属 |
|---|---|---|
| 设计规范与技术方案 | `D:/FPS3D/FPSGAME/Docs/Monsters/DemolisherMinerZombie_Design_20261205.md` | D 盘（工程文档） |
| 轻量源索引 | `D:/FPS3D/FPSGAME/SourceAssets/DemolisherMiner/README.md` | D 盘（轻量入口） |
| 制作与导入脚本 | `D:/FPS3D/FPSGAME/Tools/Monsters/DemolisherMiner/` | D 盘（可复现工具） |
| 原生 C++ 实现 | `D:/FPS3D/FPSGAME/Source/FPSGAME/Monsters/DemolisherMinerZombie.{h,cpp}` · `DemolisherBombProjectile.{h,cpp}` | D 盘（源码真源） |
| 临时工作文件 | `D:/FPS3D/FPSGAME/Work/DemolisherMiner20261205/` | D 盘（一次性产物） |
| 概念设计图与参考原件 | `F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/DemolisherMiner/Concept/` | F 盘（大体积源） |
| 装备道具 Blender 母版与贴图 | `F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/DemolisherMiner/Props/` · `Textures/` | F 盘（大体积源） |
| Colab HY-Motion 候选与精修源 | `F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/DemolisherMiner/ColabMotion_R1/` | F 盘（大体积源） |
| 重导入 FBX 输出 | `F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/DemolisherMiner/Exports/` | F 盘（大体积源） |
| 批次制作宿主与发布回执 | `F:/FPSGAMEData/ArtProduction/DemolisherMiner/V1_20261205/` | F 盘（发布回执） |
| 设计拼图与视觉审查图 | `F:/FPSGAMEData/ArtReviews/DemolisherMiner/V1_20261205/` | F 盘（审查归档） |
| 正式 UE 资产包 | `/Game/Monsters/MineZombies/Demolisher/`（物理位置：`F:/FPSGAMEData/Content/Monsters/MineZombies/Demolisher/`，已被 `DefaultGame.ini` `/Game/Monsters/MineZombies` 常驻 Cook 覆盖） | F 盘（活动生产 Content） |

## 2. 复用的现有矿工族母版（只读引用，不复制冗余副本）

- **共用素体母版**：`F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/MineZombies/BlenderMaster/MinerZombie_Master_V2.blend`（55 骨、30 指骨、178.07 cm）
- **共用 UE 骨骼网格**：`/Game/Monsters/MineZombies/Meshes/SK_MinerZombie_Base` 与 `SK_MinerZombie_Base_Skeleton` / `SK_MinerZombie_Base_PhysicsAsset`
- **共用矿工头盔**：`/Game/Monsters/MineZombies/Props/SM_MinerHelmet`（与其余矿工僵尸同款原版安全帽，不改色不换模，完整保留免疫一次头部伤害被动与物理掉落效果）
- **正式 UE 资产清点（35 份 `.uasset`）**：
  - 贴图（15 份）：`Textures/T_DemolisherMiner_{Body,Head,Hand}_{BC,N,ORM}` + `T_Demolisher_{Dynamite,FuseRope}_{BC,N,ORM}`
  - 材质（7 份）：`Materials/M_DemolisherMiner_{Body,Head,Hand}` + `M_Demolisher_{Dynamite,FuseRope,FuseEmber}` + `M_ExplosiveWarningZone`（V2 冷钢半透战术地面警示域，零采样器 Custom HLSL + CustomPrimitiveData 驱动；其余复用 `/Game/Monsters/MineZombies/Materials/M_MineProp_{Leather,Iron,Brass}`）
  - 静态道具（4 份，3-LOD，水密 `open_edges=0`）：`Props/SM_Demolisher{Dynamite,Dynamite_Projectile,ChestHarness,WaistRig}`
  - 动作（9 份，60fps / `ForceRootLock=true` / `EnableRootMotion=false`）：`Animations/A_Demolisher_{Idle,Idle_B,Walk,Walk_B,Throw,Throw_B,Shove,Shove_B,DeathDetonate}`
  - 回执：`F:/FPSGAMEData/ArtProduction/DemolisherMiner/V1_20261205/{assets_import_receipt.json,motion_import_receipt.json,warning_mat_receipt.json}`
- **历史参考原件（E 盘只读）**：`E:/无尽轮回/长期备份/2026-7-13-1/game-dev/src/entities/enemy-types/bomb-zombie.js`、`data/enemy-config.json`（`bombZombie`）、`tools/ai-gen/_bomb_zombie_20260829/`
