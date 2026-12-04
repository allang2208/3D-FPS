# ForemanZombie (`AForemanZombie` 僵尸工头 & `AMineCave` 伴生矿洞) 制作源入口

本功能大体积可编辑制作源与审核图均存放在 F 盘，正式 UE 资产位于 `/Game/Monsters/ForemanZombie/`（物理位于 `F:/FPSGAMEData/Content/Monsters/ForemanZombie/`，已登记在 `Config/DefaultGame.ini` `DirectoriesToAlwaysCook`）。

- **大体积制作源（F 盘）**：`F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/ForemanZombie/`
  - `MeshyBody/` · `MeshyHead/` · `MeshyRig/`：Meshy Latest 多视图原始 GLB 与去密钥回执
  - `BlenderMaster/`：`SK_ForemanZombie_Master.blend`（R2 60 骨零串染权重 + 6 扭转骨 + 30 指骨重构母版，原 R1 备份保留于 `SK_ForemanZombie_Master_R1_Backup.blend`）与 2K PBR 源贴图
  - `Props/`：`SK_ForemanWhip_Master.blend`（R2 217.3 cm 防插地 14 骨连续牛皮长鞭）、安全帽/矿洞母版与 PBR 源贴图
  - `ColabMotion_R1/`：Colab T4 4-bit NF4 `HY-Motion 1.0 Lite` 7 组 × 4 变体（28 份 SMPL-H `.npz/.bvh` 候选与溯源 `provenance.json`）及 `foreman_retarget_manifest.json`
  - `Exports/`：重导用 `Character/{SK_ForemanZombie.fbx,foreman_grip_contract.json}`、`Props/{SK_ForemanWhip,SM_ForemanHelmet,SM_MineCave}.fbx`、`Animations/A_ForemanZombie_*.fbx`（12 条 60fps R2 动画，含 C1 PCHIP 握手式 `Whip`/`Whip_B`）
  - `Audio/Master/`：4 条 48kHz / 24-bit 单声道母带音效 `S_ForemanZombie_{Walk,Whip,Howl,Death}.wav`
- **批次发布回执（F 盘）**：`F:/FPSGAMEData/ArtProduction/ForemanZombie/V1_20261204/{import_receipt.json,r2_import_receipt.json,anim_import_receipt.json}`
- **视觉验收归档（F 盘）**：`F:/FPSGAMEData/ArtReviews/ForemanZombie/{MasterRebuild,PropsAndCave,ColabMotion_R1,FixR2,UE5_Verify,UE5_Anims}/`
- **制作与验收脚本（D 盘）**：`D:/FPS3D/FPSGAME/Tools/Monsters/ForemanZombie/`
