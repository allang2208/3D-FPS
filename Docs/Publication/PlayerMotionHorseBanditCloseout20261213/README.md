# 玩家动作与滑铲、全枪械换弹/击倒、盗贼套装精修与战马步态/上下马/骑射防抖收尾发布归档（`PlayerMotionHorseBanditCloseout20261213`）

本批公开 2026-12-09 至 2026-12-13 期间完成的玩家 1P/3P 动作与移动系统、盗贼射手套装腰部与手套精修、战马步态/上下马/骑乘 1P ADS 视弹同源防抖以及全对话收尾联机/性能/资产审计成果（仅限本轮范围，已剥离本地工作区中其他并行会话的未推送改动）：

1. **高地双手剑突刺与双手剑普攻三连击第三段突刺 3P 动作复用（`GreatswordThrust3P20261209`）**
   - 复用侵蚀骑士「重击裁决」突刺姿态，为 Jason & Kaitlin × Standard & LongGrip 制作 8 条 120 fps 3P 突刺动画，接入 `player_body.json`（12 键）与 `FPSBodyHighlandMotion::SelectGrip` / `FPSPlayerBodyComponent` 长握柄保真。
2. **滑铲最低坡度门禁与最高速度锁（`SlideSlopeAndSpeedCap20261209`）**
   - 在 `FPSGAMECharacter.h` / `FPSPlayerSlide.cpp` / `FPSGAMECharacter.cpp` / `FPSDodgeNetwork.cpp` 实现 `12°` 进入 / `9°` 维持迟滞坡度门禁、双探针宏坡面/多级楼梯确认、坡度线性目标速与绝对硬顶 `SlideMaxSpeed = 1100 cm/s`（`EffectiveSlideMaxSpeed()` 同步约束客户端入铲、服务端滑铲跳与 `FSavedMove_FPSCharacter` 回放），消除随机地牢高度图起伏无限加速漏洞并完整保留野外/设施长下坡滑行手感。
3. **3P 跳跃 / 奔跑跃 / 下落循环 / 着陆全链路重制（`PlayerJump3P20261209`）**
   - 重制男女 8 条 3P 跳跃动画（`JumpV2_20261209`，`A_Jump3P_{Jason,Kaitlin}_{Start,RunStart,FallLoop,Land}`），在 `FPSPlayerBodyAnimInstance.{h,cpp}` 实现独立三态混合图（`AirJump / AirFall / AirLand` + `JumpRun` + 着陆期间 `LandSuppress` 抑制脚部 IK 冲突）。
4. **16 把双手步枪/机枪/散弹枪 × 41 种弹匣变体 3P 换弹手部穿模与指骨扭曲修复（`RifleReloadHandFix3P20261209`）**
   - 升级 `FPSPlayerBodyGrip.{h,cpp}` 为全 3 轴解剖指骨对齐 + 指节轴向扭转/反折限幅；新增 `FPSBodyRifleMagazineFit.h`（多弹匣 SDF 接触贴合与掌心防穿模外推）、`FPSBodyRifleArmSolver.inl`（肩肘 1-DOF 铰链与胸前避让）、`FPSPlayerBodyMotionApply.cpp` / `FPSPlayerBodyEquipment.cpp` 接入及 `RifleReload3PAudit.cpp` 离线审计。
5. **1P/3P 全武器击倒系统修复与女性角色 Kaitlin 3P 击倒补齐（`PlayerKnockdown1P20261209` / `PlayerKnockdown3P20261209`）**
   - 在 `PlayerKnockdownComponent.{h,cpp}` 新增统一参考系 `ViewmodelFrame()` / `MutableViewmodelFrame()` 与 `SyncViewmodelDrop()`，彻底根治法杖/法书/空手/副手狗腿与盾牌/服装袖口避让在击倒期的悬空手或拉长；在 `PlayerKnockdownMotion.h` 对齐双手剑 7 阶段 10 键单调三次样条；在 `FPSGAMECharacterActionPriority.cpp` 补齐法书专注与空手攻击打断；在 `FPSPlayerBody{Camera,Motion,Bow,Spellbook}.cpp` 与 `FPSPlayerBodyEquipment.cpp` 清理 3P 腕位透传与本人下身误隐藏；新增 `PlayerKnockdown1PAuditCommandlet.{h,cpp}` 与 Kaitlin 重定向/零滞后眼位脚本 `author_kaitlin_knockdown_ue5.py`（写入 `player_body.json`）。
6. **盗贼射手套装腰部穿模修复与手背全覆皮革精修（`BanditMarksmanSet20261209`）**
   - 更新 `Tools/BanditMarksmanSet20261209/{author_bm_tunic,author_bm_pants,author_bm_gloves,bm_geom,refit_belts_bm,import_bm_set_ue}.py` 及 `SourceAssets/BanditMarksmanSet20261209/README.md`，消除腰部上下衣裤衔接穿模并将手套背面改建为柱面极角全背覆盖分层护皮（1P 英雄 LOD0 无损、3P 控面与表皮锁定蒙皮）。
7. **战马起步奔跑过渡与疾驰前肢精修（`HorseStartRunR55`）**
   - 新增 `Tools/WorldGeneration/VillageStable/Horses/{author,install}_horse_start_run_r55.py`，生成 60 fps `A_Warhorse_RunStart`（0.80 s，C1 接缝 `0.317 cm` 衔接 `A_Warhorse_Canter @ 0.65`）并修复疾驰前肢直抬，在 `StableRidingHorse.{h,cpp}` 与 `StableHorseAnimInstance.cpp` 接入差异化融合。
8. **战马上下马 8 条 60 fps 精修（R56–R58）与马鞍收束/骑兵脚蹬（R57）**
   - 收束 `build_horse_tack_r52.py` 马鞍侧翼/腰宽与骑兵战斗蹬位，补齐 `import_horse_tack_r52.py` 资产保存；新增 `author_horse_transfer_r56.py`、`import_horse_transfer_r56_ue.py`、`save_horse_interaction_r56_blend.py`（R58 修正盆骨反号倾斜与骨盆平行传输零扭转膝极向量，消除过鞍胯/大腿扭曲）；在 `StableRidingHorse.cpp` / `HorseRiderComponent.cpp` / `HorseRiderPose.cpp` / `FixedHorseTransferNode.h` 实现双档马鞍自适应、1-DOF 肘铰链、坐姿外展低跟与 `±155°` 多椎体瞄准分摊。
9. **第一人称骑马弓/枪械 ADS 零延迟防抖与视弹同源锁相（`MountedFirstPersonADS20261213`）**
   - 新增 `AFPSGAMECharacter::GetMountedFirstPersonADSAimWeight()` 与 `UHorseRiderComponent::{Restore,Apply}FirstPersonCameraOffset()`，在 `UpdateCamera` 跳过指数平滑直接稳定 `FirstPersonCamera` 并移除 `CalcCamera` 1P 重复叠加；补齐 `Horse -> Ride -> Pawn` 同帧 Tick 依赖；`-MountedADSAudit` 实测 `CalcVsFPC=0.0000 cm`、`ShotAng=0.0000°`、`ImpactDesync=0.0000 cm`。
10. **战马步行动画恢复与 `HorseWalkR60` 前后肢/马蹄触地角全帧精修（`HorseWalkRestore20261213` + `HorseWalkR60`）**
    - 在 `StableRidingHorse.{h,cpp}` / `StableHorseFollowing.cpp` / `StableHorseVisit.cpp` / `StableHorseAnimInstance.cpp` / `HorseRiderComponent.{h,cpp}` / `FPSGAMECharacter.cpp` 解耦骑乘步行与疾驰判定并动态缩放减速阈值与步速；新增 `author_horse_walk_r60.py` / `install_horse_walk_r60.py` 精修 180 cm/s 零滑步与世界空间马蹄底平面角（`-WalkGaitAudit` 25/25 PASS、平地/30°坡 `mesh_min ≥ +0.376 cm`）。
11. **全对话收尾联机/性能/资产体检 P0 加固、4 项领域 SKILL 沉淀与 SHA-256 退役清理**
    - 修复 4 项 P0：`HorseRiderComponent.cpp` 失焦清空 `Axes`、`DefaultGame.ini` 增补 2 条常驻 Cook 目录（`Knockdown20261114/Animations` 与 `HorseTackR52`）、`StableHorseIdentity.cpp` 为 `TackVisuals` 关闭 `bAffectDistanceFieldLighting` / `bReceivesDecals` 并同步 `SetVisibleInRayTracing(bHorseRTVisible)`、清理 `Work/BanditMarksmanSet20261209/`；
    - 沉淀 4 份领域 SKILL 参考文档：`skills/ue5-cpp-gameplay/references/mounted-view-and-resident-gaze.md`、`skills/ue5-cpp-gameplay/references/player-world-body.md`、`skills/_shared/ue5-cpp-gameplay/references/player-dodge.md`、`skills/ue5-fps-arms-animation/references/plate-gauntlet-articulation-and-skinning.md`；
    - `cleanup-summary.json` 记录本轮同盘移入 `trash/PlayerMotionHorseBanditCloseout20261213/` 的 **1,168 份文件（`420.12 MB`，`sha256_mismatches=0`）**。

> **构建与验证状态（本机完整宿主）**：最新 `FPSGAMEEditor Win64 Development` 编链落盘 `UnrealEditor-FPSGAME.dll`（`2026-12-13 16:03:40`，`BUILD_EXIT=0`，`STALE=0`，日志 `Saved/BuildEditor/closeout-audit-20261213.log`）；`-NullRHI` 136 项 `.uasset` 实测零报错、`-WalkGaitAudit` `25/25 PASS`、`-MountedADSAudit` `0.0000 cm / 0.0000°`；交互式 UE/PIE 为 `runtime_tested=false`，待实机复验。

---

## 本机二进制资产与恢复边界（不随公开 Git 推送）

- **正式 UE 5.8 二进制资产（保留于本机 F 盘 `Content`，由 `DefaultGame.ini` 覆盖 Cook）**：
  - `/Game/Weapons/HighlandClaymore20260922/ThirdPerson20261209V2/A_{Sword,Highland}3P_{Jason,Kaitlin}_{Standard,LongGrip}_{ComboThrust,RidgeThrust}`（8 条 120 fps 突刺动画）
  - `/Game/Characters/JasonPlayer20261003/Animations/JumpV2_20261209/A_Jump3P_Jason_{Start,RunStart,FallLoop,Land}` 与 `/Game/Characters/KaitlinPlayer20261023/Motion/JumpV2_20261209/A_Jump3P_Kaitlin_{Start,RunStart,FallLoop,Land}`（8 条 3P 跳跃动画）
  - `/Game/Characters/KaitlinPlayer20261023/Motion/Animations/K_Knockdown_Standing`
  - `/Game/Characters/ModularOutfit20260924/BanditMarksman20261209/`（盗贼射手套装腰部与全背皮革手套更新资产）
  - `/Game/WorldGeneration/TemperateHills/VillageStable/HorseTackR52/SK_Tack_Saddle_Mounted`
  - `/Game/WorldGeneration/TemperateHills/VillageStable/Horses/RiderTransferR18/A_{Jason,Kaitlin}_{Mount,Dismount}_{L,R}`（8 条 R58 60 fps 上下马动画）
  - `/Game/WorldGeneration/TemperateHills/VillageStable/Horses/Animations/A_Warhorse_{RunStart,Canter,Walk}`（R55 起步/疾驰与 R60 步行动画）
- **保留的可编辑源件与改前备份（位于本机 F 盘 `ArtProduction`）**：
  - `F:/FPSGAMEData/ArtProduction/HillsVillageStable/HorseInteractionR56/{HorseInteractionR56_Master.blend,Before/,published.json,ue_import_receipt.json}`
  - `F:/FPSGAMEData/ArtProduction/HillsVillageStable/HorseStartRunR55-20261209/{Before/,Warhorse_*_R55.glb,published.json,ue_install_receipt.json}`
  - `F:/FPSGAMEData/ArtProduction/HillsVillageStable/HorseWalkR59-20261213/Before/A_Warhorse_Walk.uasset` & `HorseWalkR60-20261213/{Warhorse_Walk_R60.glb,ue_install_receipt.json}`
  - `F:/FPSGAMEData/ArtProduction/BanditMarksmanSet20261209/{Masters/,WaistFix20261209/,GloveBackFix20261209/}`
  - `F:/FPSGAMEData/ArtReviews/BanditMarksmanSet20261209/Sheet0..Sheet4`（既有参考板保留）
- **退役清理记录（`trash/` 本身不入公开 Git）**：
  - D 盘隔离目录：`D:/FPS3D/FPSGAME/trash/PlayerMotionHorseBanditCloseout20261213/`（`36` 文件 / `2.86 MB`，一次性 QA/诊断脚本、已替代 R59 脚本与中间日志）
  - F 盘隔离目录：`F:/FPSGAMEData/trash/PlayerMotionHorseBanditCloseout20261213/`（`1,132` 文件 / `417.26 MB`，本轮 QA 审片板/原始帧/单轮报告与 R59 中间件）
  - 隔离外逐文件 SHA-256 恢复清单：`F:/FPSGAMEData/ArtProduction/StorageLayout/PlayerMotionHorseBanditCloseout20261213/cleanup-manifest.json`（摘要见同目录 [cleanup-summary.json](./cleanup-summary.json)）

---

## 与 `origin/main` 并行拆分边界说明

本提交基于隔离临时索引直接构建于 `origin/main` 之上，严禁夹带本地工作区中尚未入库的并行会话结构（如 `FPSGAMECharacter{Camera,Input,Viewmodel}.cpp` 拆分、`FPSPlayerBodyWeaponAssembly.cpp` 拆分、单手枪/火把/战锤/裁缝/拟态精灵压制/法书新版装帧等）。以下 4 处依赖未入库本地基座的微钩子已在本机完整宿主生效并编入 `UnrealEditor-FPSGAME.dll`，本公开提交按 `origin/main` 结构保持自洽，待对应基座批次推送时自然合入：

1. **骑马 `MoveForward`/`MoveRight` 失焦物理键护栏与 `ViewmodelMirror` 镜像单手枪挂点**：本机已落于拆分文件 `FPSGAMECharacterInput.cpp` 与 `FPSGAMECharacterViewmodel.cpp`（`origin/main` 当前单体 `FPSGAMECharacter.cpp` 尚未接入马匹轴输入路由与 `ViewmodelMirror` 容器）；`FPSGAMECharacter.cpp` 已合入 `UpdateCamera` 骑射防抖、`StartSlide`/`TryBufferedJump` 滑铲硬顶与 `Tick`/`SprintReleased` 失焦清 `bCanter`，`PlayerKnockdownComponent.{h,cpp}` 已公开 `ViewmodelFrame`/`MutableViewmodelFrame`/`SyncViewmodelDrop`。
2. **3P `FPSPlayerBodyAnimInstance.cpp` 中的 `RifleArmSolver` / `HighlandDash` / `FKnockdownGripLayer` / `HorseLayer` 节点对接**：`origin/main` 版本的 `FPSPlayerBodyAnimInstance.cpp` 尚未合入前序 `RifleArms` / `bHighlandDashTake` / `KnockdownWeight` / `HorseLayer` 节点；本提交在 `origin/main` 的 `FPSPlayerBodyAnimInstance.{h,cpp}` 中完整合入 Jump V2 三态状态机与 `HeldWeaponHands` 字段，并完整公开新文件 `FPSBodyRifleArmSolver.inl`、`FPSBodyRifleMagazineFit.h`（已接入 `FPSPlayerBodyEquipment.cpp` 与 `FPSPlayerBodyMotionApply.cpp`）及 `FixedHorseTransferNode.h` 改动，待前序全身动画图基座合入 `origin/main` 后直接挂载。
3. **`FPSPlayerBodyComponent.cpp` 异步 `EFPSBodyClipGroup::Melee` 回调的 `bLongSwordGrip` 保真**：`origin/main` 仍为同步加载全部动作表，本提交已在同步加载段补齐 `bLongSwordGrip` 判定；异步分组加载批次入库时沿用同一判定即可。
4. **`FPSGAMECharacterActionPriority.cpp` 中火把双挥打断**：`origin/main` 尚未入库火把组件，本提交仅合入法书 `CancelFocus()` 与空手 `CancelAttack()`，保持对 `origin/main` 既有 `Staff->IsEquipped()` 零破坏。
