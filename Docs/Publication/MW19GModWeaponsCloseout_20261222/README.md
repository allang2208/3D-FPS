# MW19 GMod 五武器体系、混合换弹与 M870 103 骨 Manny 换臂收尾发布记录（2026-12-22）

本批为 2026-12-20 至 2026-12-22 五套 MW19 GMod 武器动作/模型管线对话收尾发布记录，严格遵循 `FPSGAME/WORKFLOW.md §4.1 / §7 / §8` 执行同盘可逆归档、SKILL 沉淀与干净隔离工作树增量推送，不包含其他并行会话的未发布改动，也不向公开 Git 仓库提交任何 UE 二进制 `.uasset`、Blender/FBX 模型、音频或审片媒体。

## 1. 本批核心交付（5 套武器体系 + 收尾 P0 联机/性能加固）

1. **四非左轮手枪 MW19 双持（`DualAkimboMW19_20261220`）**：
   - 覆盖 `ue_m1911` / `ue_pit_viper2011` / `ue_desert_eagle` / `ue_g18`（含加长匣与 50 发弹鼓）全部 `4×4 = 16` 混搭双持，正式包 `/Game/Weapons/DualAkimboMW19_20261220/` 共 `372` 个 `.uasset`（8 副 4-LOD Non-Nanite V9 裸手双持骨骼网格 + 8 骨架 + 336 条 60 Hz 动作含 6 态高位战术冲刺与 `MW19FirstEquippedInstances` 双枪交叉首装 + 20 条 48 kHz 机械 Foley）。
   - 工具链：`Tools/Dual1911_MW19_20261220/`、`Tools/DualAkimboMW19_20261220/`；新增头文件：`DualAkimboMW19Assets.h`、`DualAkimboMW19Recoil.inl`。
2. **双持左轮 MW19（`DualRevolversMW19_20261220`）**：
   - 覆盖 `ue_dan_wesson715`（6 发）与 `ue_rsh12`（5 发）及全 `6×6` 混搭双持，正式包 `/Game/Weapons/DualRevolversMW19_20261220/` 共 `174` 个 `.uasset`（152 条 60 Hz 动作含方案 A 逐发换弹矩阵与快装器 + 22 条机械 Foley）；修复奔跑→战术冲刺跳变与过占镜头、RSh-12 弹仓错位与 DW715 转轮外壳消失。
   - 工具链：`Tools/DualDW715_MW19_20261220/`、`Tools/DualRevolversMW19_20261220/`；新增曲线：`DualRevolversMW19Recoil.inl`。
3. **PKM 机枪 MW19 R2 与混合推拉拉机柄换弹（`PKM_MW19_Game_20261220`）**：
   - 正式包 `/Game/Weapons/PKM_MW19_R2/` 共 `49` 个 `.uasset`（23 条 60 Hz 动作 + 4 套前握把姿态 + 22 条 48 kHz 机械 Foley）；首装/拔收枪实握活动提把 `PKM_CarryHandle`，换弹保留原有开盖/换箱/铺链主体并仅在首尾拼接 MW19 推拉机柄（同步 `+1.0 s` 偏移全下游弹链动力学/抛箱/换弹阶段），修复检视多握把回握跳变及待机/步行轨道颠倒。
   - 工具链：`Tools/PKM_MW19_GMod_20261220/`、`Tools/PKM_MW19_Game_20261220/`；新增头文件：`PKMMW19Assets.h`、`PKMMW19Camera.inl`。
4. **M249 机枪 MW19 R2 + 原生接口直连侧匣 + ADS 零散步/切态防跳变（`M249_MW19_Game_20261221`）**：
   - 正式包 `/Game/Weapons/M249_MW19_R2/` 共 `85` 个 `.uasset`（31 条 60 Hz 动作含 5 握把 + 54 条 48 kHz 音效含 MW19 开火音）；拆除多余 `SM_M249_SidePort` 衔接件并在原厂 STANAG 接口实测对齐重导 `SM_m249_side_mag_{30,45}`，修复待机/步行颠倒、连发切腰射/ADS 闪动跳变与 ADS 随机散步。
   - 工具链：`Tools/M249_MW19_GMod_20261221/`、`Tools/M249_MW19_Game_20261221/`；新增头文件：`M249MW19Assets.h`、`M249MW19Camera.inl`。
5. **单持左轮 DW715 / RSh-12 COD 混合换弹（`DW715_BasiliskFull_20261221`）**：
   - 正式包 `/Game/Weapons/DanWesson715/BasiliskFullR1/`（63 个 `.uasset`）与 `BasiliskR2/`（17 个 `.uasset`）：嫁接 V5 COD 快装器推入 + 疾速下甩归位 + 同步镜头扯动、抬高待机机位 `(-2.2, 4.6, -1.8)`、21 组 V2 COD 混合流体单发装填 + 物理弹壳掉落（`RevolverCaseSubsystem`），并通过 `FRevolverBasiliskFit` 沿 `BoreAxisRSH` 同轴输运无缝复用至 5 发 RSh-12 且对齐 DW715 镜头基线。
   - 工具链：`Tools/DW715_BasiliskFull_20261221/`；新增头文件：`RevolverReloadKinetic.h`。
6. **M870 泵动霰弹枪 MW19 Model 680 + 快装器 R5 + 圆弧底前握把 + 103 骨 `M4` Manny 换臂（`M870_MW19_Game_20261222`）**：
   - 正式包 `/Game/Weapons/M870_MW19_20261222/` 共 `64` 个 `.uasset`：新建 4-LOD Non-Nanite 103 骨 `SK_M870_MW19_Manny`（91 根 `M4` 核准 Manny 臂骨误差 `≤0.00026 cm` + 12 根 `WPN_*` 骨误差 `≤0.00001 cm`），在 `Content/ColdSteelData/modular_outfits.json` 为 `jason`/`kaitlin` 登记 `rig_profile: "M4"`（26/26 套衣袖与手套零偏移复用）；全 27 条 60 Hz 动作 + 4 套锚定 `WPN_bolt` 动泵前握把 + 31 条 48 kHz 音效，全 5 款前握把重制圆弧内凹护木衔接件，前移 `SM_FL01_M870_1` 避开泵筒干涉，快速装填器 R5 融合 R27 干脆推入节奏与 `max_XZ_err=0.0020 cm` 同轴锁轨。
   - 工具链：`Tools/M870_MW19_GMod_20261221/`、`Tools/M870_MW19_Game_20261222/`；新增头文件：`M870MW19Assets.h`、`M870MW19Camera.inl`。
7. **收尾全景联机/性能/资产 P0 加固（10 处 C++ + 28 项 UE 资产修复）**：
   - 补齐左轮 3P 专服机械音白名单与预载、M870 专服 `-NullRHI` 原厂护木/弹仓 3P 逻辑隐槽防重影、专服短路纯本地 WAV 加载、1P 骨挂配件关闭 HWRT/MeshDF 与 `SetBoundsScale(5.f)` 防视锥剔除；运行 `Tools/DW715_BasiliskFull_20261221/fix_closeout_assets_ue.py` 将 27 条左轮音效切为 `FORCE_INLINE`、为 `M_M249MagazineSurface29` 启用 `used_with_static_lighting=True`。

## 2. 验证状态与测试边界

- **已验证（本机离线编译与无头校验）**：
  - `FPSGAMEEditor Win64 Development`：`BUILD_EXIT=0`、`STALE=0`（`Binaries/Win64/UnrealEditor-FPSGAME.dll` 时间戳 `2026-12-22 16:59:48`）。
  - UE 5.8 `-NullRHI` 冷启回读：`COLD_VERIFY_EXIT=0`（全 5 包 `142/142` 动画 `bad=0, nobc=0`、`134/134` 音效 `bad=0, non_inline=0`，全部导入/重建网格确认 Non-Nanite 3–4 级 LOD）。
  - M870 `SK_M870_MW19_Manny` UE 5.8 D3D12 SM6 30 帧离线实拍目检通过（裸枪/四前握把奔跑、待机、R5 快装同轴锁轨、`M4` 衣袖手套换装零穿模）。
- **未验证范围**：`runtime_tested=false`（本次未启动交互式 UE Editor、PIE、实机联机或打包游戏 EXE；实机体验与多人联机交由用户验收）。

## 3. SKILL 知识沉淀

- 新增 [MW19 GMod 多武器移植、混合换弹、Manny 103 骨换臂与 UE 5.8 D3D12 工程契约](../../../skills/ue5-weapon-workflow/references/mw19-gmod-port-and-manny-arm-contracts.md)
- 更新 `skills/ue5-gmod-workflow/SKILL.md`、`skills/ue5-weapon-workflow/SKILL.md`、`skills/ue5-fps-arms-animation/SKILL.md`（均保留强制第一条规则并登记新契约入口）
- 更新 `skills/_shared/fpsgame-task-closeout-audit/references/closeout-audit-checklist.md`（补充新武器 `FORCE_INLINE`、左轮 3P 白名单、专服 `-NullRHI` 原厂件隐槽与 1P 骨挂 HWRT/DF 隔离门禁）

## 4. 同盘可逆清退归档（`MW19GModWeaponsCloseout_20261222`）

- 仅移入本轮产生的中间工作缓存、原始拆帧、审片截图/GIF/MP4/HTML、历史被替代 `R1` 阶段、停用宿主重复包（零穿越联接）、`__pycache__` 与一次性诊断/渲染脚本；**全部终稿 `.blend`/FBX 母本、改前无损回退备份（`Backup_PreFix6_20261222/`、`M249/Game_R1/Before/`、`DW715/GameR2/Before/`、`BeforeOutfits/`、`modular_outfits.before_manny.json`）及导入回执均原位保留**。
- **同盘移入 `trash/` 不释放磁盘空间（`space_released_bytes=0`）**：
  - **D 盘** `D:/FPS3D/FPSGAME/trash/MW19GModWeaponsCloseout_20261222/`：`8,156` 文件（`6,768.71 MiB`）
  - **F 盘** `F:/FPSGAMEData/trash/MW19GModWeaponsCloseout_20261222/`：`968` 文件（`1,673.54 MiB`）
  - **合计**：`9,124` 文件（`8,442.25 MiB`），`skipped=0`，逐文件移动前后 SHA-256 100% 一致。
- 仓库侧摘要：[retired-summary.json](retired-summary.json)；完整逐文件 SHA-256 恢复清单（位于 `trash/` 外）：`F:/FPSGAMEData/ArtProduction/MW19GModWeaponsCloseout_20261222/retired.json`。

## 5. 本机留存二进制与并行会话隔离边界

- UE 正式包（`/Game/Weapons/DualAkimboMW19_20261220/`、`/Game/Weapons/DualRevolversMW19_20261220/`、`/Game/Weapons/PKM_MW19_R2/`、`/Game/Weapons/M249_MW19_R2/`、`/Game/Weapons/DanWesson715/Basilisk{R2,FullR1}/`、`/Game/Weapons/M870_MW19_20261222/`）及 `F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/` 终稿可编辑母本仅留存本机 F 盘（NAS 待备份），不提交至公开 Git 仓库。
- 本次推送基于干净隔离工作树（`origin/main` 基线 `b3d925e7a`）精确提交本轮 100% 纯净自有源码、11 套精简工具链、5 处 SKILL、精确 `DefaultGame.ini` AlwaysCook 与 `modular_outfits.json` 条目；对混有其他并行会话未发布重构/拆分（如本地 `FPSGAMECharacter*.cpp` 拆档、`LongGunAudio.{h,cpp}`、`VEX-30M`、`Alchemy`、`WalkSpeed` 调整等）的共享宿主文件，按 `WORKFLOW.md §7 / §8` 不直接覆盖 `origin/main`，其完整清单见 [Integration/order.json](Integration/order.json)（均已在本机 `D:/FPS3D/FPSGAME` 编链验证 `BUILD_EXIT=0 / STALE=0`）。
