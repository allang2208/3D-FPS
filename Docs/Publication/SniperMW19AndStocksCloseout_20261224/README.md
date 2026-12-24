# 狙击步枪（SVD / SVCh / M24）MW19 动作与音频库 × SVCh 枪口拆分 × 全 14 枪传说战术枪托升级 × RSh-12 前握把切枪收尾发布记录（2026-12-24）

本批为 2026-12-22 至 2026-12-24 期间 **RSh-12 前握把低位 COD 切枪、全 14 枪传说战术枪托升级（含 M870 / Super90 / Saiga-12K / SVCh 统一对齐最新 V5 4-LOD 模型）、SVD / SVCh / M24 COD MW19 全套 60 Hz 动作与 48 kHz 音频库（含 SVCh 原厂消焰器非破坏拆分、SVD 匹配双招式全屏空挥与全 6 款改装后托 3D `BVHTree` 逐款精准抓握位、SVCh 方案 A / M24 选项 2 两档冲刺双臂 IK 重构）及 5 项 P0 联机/专用服/性能收尾加固** 的正式发布记录。严格遵循 `FPSGAME/WORKFLOW.md §4.1 / §7 / §8` 执行同盘可逆归档、SKILL 知识沉淀与基于 `origin/main`（`809ef6967`）的干净隔离索引精准推送，不夹带任何其他并行会话的未推送改动，也不向公开 Git 仓库提交任何 UE `.uasset`、Blender/FBX 模型、音频或审片媒体。

## 1. 本批 5 大核心交付

1. **RSh-12 单持前握把低位 COD 切枪（`/Game/Weapons/RSH12/ForegripDraw20261222/`）**：
   - 新增 180 Hz 非线性低位掏枪 `A_RSH12_foregrip_draw`（`0.6667 s`）与 `S_RSH12_ForegripDraw_{Lift,Catch}`（48 kHz 立体声 `FORCE_INLINE`），经 `FRevolverBasiliskFit::ETake::ForegripDraw` 适配全 5 款前握把，并在 `WeaponActionCameraComponent` 新增 `EM4CameraAction::RSH12ForegripDraw` 13.5 Hz 阻尼抓握回震镜头轨。
2. **全 14 枪传说战术枪托升级（`/Game/Weapons/LegendaryStock20261006/Fitted/SM_TacticalStock_*`）**：
   - 将 M870 / Super90 / Saiga-12K / SVCh 升级统一至最新 4-LOD Non-Nanite 传说战术枪托（全 14 枪均具备 `100%/35%/12%/4%` 四级 LOD，`ScreenSize=[1.0, 0.30, 0.12, 0.04]`，0 碰撞，6 张 `1024×1024` PBR `NeverStream=False`，原生 `WeaponWetness`），补齐 `LegendaryTacticalStock.h`、`M870FurnitureAssets.cpp` 与 `Super90StockAssets.cpp` 路由及 HWRT/DF/Lumen 动态间接光隔离。
3. **SVD Dragunov（`ue_svd`）COD MW19 动作与音频库 × 匹配空挥近战 × 全 6 款改装后托 3D `BVHTree` 抓握落位（`/Game/Weapons/SVD_MW19_20261223/`）**：
   - 共 `112` `.uasset`（`60` 条 60 Hz 动作 + `4` 系前握把姿态 + `48` 条 48 kHz PCM `FORCE_INLINE` COD 4+4 枪声与 40 条机械/近战 Foley）；
   - 补齐 `#1 ↔ #2` 全屏空挥与命中定格 `f0..f14` 全 101 骨 `0.000000 cm` 逐位对齐，并在保持原厂已确认手势与 19 根指骨 `0.00°` 零变形前提下，直读 UE 5.8 实时 LOD0 几何体为全部 6 款改装后托（`skel/core/qr/tele/modstock/sniperskel`）生成 24 条独立近战 clip（`seam=0.0000 / body&PSO-1>=+0.315 cm`），严格隔离 `ue_svch`。
4. **SVCh（`ue_svch`）COD MW19 FN SCAR 17 动作与音频库 × 原厂消焰器非破坏拆分 × 方案 A 两档冲刺重构（`/Game/Weapons/SVCH_MW19_20261223/`、`SK_SVCH_RealFoldingSights`）**：
   - 共 `84` `.uasset`（`41` 条 60 Hz 动作 + `4` 握把姿态 + `39` 条 COD 机械/近战 Foley，1P/3P 响枪与消音保留工程现用音源）；
   - 非破坏拆分 `SK_SVCH_RealFoldingSights` 槽位 `9: SVCH_FactoryMuzzle`（保留原 0..8 槽顺序与 18 组 BareSkinV9 MorphTarget），分离 `MuzzleMount` 与 `MuzzlePoint`，全 8 款改装枪口无缝衔接；方案 A 后收右肩 + 连续 2-Bone IK 重构两档冲刺消除右肘扭曲入镜。
5. **M24（`ue_m24`）COD MW19 SP-R 208 动作与音频库 × 选项 2 两档冲刺重构 × 收尾 5 项 P0 联机/专服/性能加固（`/Game/Weapons/M24_MW19_20261223/`）**：
   - 共 `139` `.uasset`（`50` 条 60 Hz 动作 + `89` 条 COD 消音/机械/拉栓/换弹/近战 Foley，保留裸枪现用 `S_M24_Fire`）；彻底打通 Blender↔UE 5.8 1:1 零篡改导出（`0.000° / 0.000 cm`），完成 ADS 零漂移锁死、未缩指尖 V9 × 实时 LOD0 3D `BVHTree` 拉栓/检视/原厂与碳脊托近战求解、近战防闪回与选项 2 两档冲刺重构；
   - 收尾审计 5 项 P0 实修：`FPSPlayerBodyGunEffects.cpp`（专服 3P `ue_svch`/`ue_m24` 枪声与 RSh-12 切枪音规范化白名单）、`FPSPlayerBodyEquipment.cpp`（专服 `-NullRHI` SVCh/M24/SVD/Saiga-12K 原厂槽隐槽兜底、M24 `m24_cheekrest` 贴腮板豁免防误隐原托、SVD 纳入 3P 确定性排序）、`ColdSteelQuickCombatAuthority.cpp` & `FPSGAMECharacterActionPriority.cpp`（服务端快近战拒单同步中止步枪 `EAKMWeaponState::QuickCombat` 并清 `bMW19MeleeHitSwitched`）、`WeaponOwnershipPreloadSubsystem.cpp`（专服跳过 RSh-12 切枪音频）及 `M870FurnitureAssets.cpp`（关闭 Lumen 动态间接光）。

## 2. 验证状态

- **已验证（离线编译与 UE 5.8 无头实测）**：
  - `FPSGAMEEditor Win64 Development` 增量编链通过：**`BUILD_EXIT=0 / OUR_STALE=0`**（`Binaries/Win64/UnrealEditor-FPSGAME.dll` `2026-12-24 13:02:59`，`93,252,096 B`）。
  - 独立 UE 5.8 `-NullRHI` 资产审计通过：**`AUDIT_EXIT=0 / 0 error(s)`**（14 枪传说后托 4-LOD / 0 碰撞 / 原生 `WeaponWetness`、`SK_SVCH_RealFoldingSights` 10 槽 + 18 MorphTarget、SVD `112` / SVCh `84` / M24 `139` / RSh-12 `3` 全量音画零异常）。
  - 各项单武器 D3D12 离屏实拍与 `AFPSGAMECharacter` 冒烟均已于各自交付轮次通过。
- **未验证范围**：`runtime_tested=false`（本轮收尾与发布未启动交互式 UE Editor、PIE、实机联机或打包 EXE）。

## 3. SKILL 知识沉淀

- 新增 [MW19 狙击枪 GMod 移植、Blender↔UE 1:1 蒙皮红线、多后托 BVH 落位与专服 3P 契约](../../../skills/ue5-weapon-workflow/references/sniper-mw19-gmod-contacts-and-ds-contracts.md)
- 更新 `skills/ue5-weapon-workflow/SKILL.md`、`skills/ue5-gmod-workflow/SKILL.md`
- 更新 `skills/_shared/fpsgame-task-closeout-audit/references/closeout-audit-checklist.md`

## 4. 同盘可逆清退归档（`SniperMW19AndStocksCloseout_20261224`）

- 移前已先将 `SVCH_Body_Master.blend`、`M24_Body_Master.blend`、三狙终稿接触/校准配方 JSON 与最新 2026-12-24 `ue_import_receipt.json` / `tracks_manifest.json` 共 **22 份**核心母本留底至 `F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/`（全部 SHA-256 校验通过）。
- 随后仅将本对话产生的 9 个 `Work/` 过程缓存目录、6 个 `ArtReviews/` 审片图/视频/HTML 目录、`RSH12ForegripDraw_20261222/R1/Stage` 临时宿主、已取代的 `SVD_MW19_GMod_20261222/{R1,R2}` 早期迭代，以及 9 个 `Tools/` 目录内 38 份一次性诊断/QA/审片/旧求解脚本与 32 份 `__pycache__` 同盘移入 `trash/`（**同盘移入不释放磁盘空间，`space_released_bytes=0`**）：
  - **D 盘** `D:/FPS3D/FPSGAME/trash/SniperMW19AndStocksCloseout_20261224/`：`1,493` 文件（`760.71 MiB`）
  - **F 盘** `F:/FPSGAMEData/trash/SniperMW19AndStocksCloseout_20261224/`：`263` 文件（`1,117.58 MiB`）
  - **合计**：`1,756` 文件（`1,969,524,884 B` / `1,878.29 MiB`），`skipped_count=0`，逐文件移动前后 SHA-256 100% 一致。
- 仓库侧摘要：[retired-summary.json](retired-summary.json)；完整逐文件 SHA-256 恢复清单（位于 `trash/` 外）：`F:/FPSGAMEData/ArtProduction/SniperMW19AndStocksCloseout_20261224/retired.json`。

## 5. 本机留存二进制与并行会话隔离边界

- UE 正式资产包（`/Game/Weapons/{RSH12/ForegripDraw20261222,LegendaryStock20261006/Fitted,SVD_MW19_20261223,SVCH_MW19_20261223,SVCH/Replacement20261018/RealSights20261019,M24_MW19_20261223}/`）与 F 盘可编辑 `.blend` / FBX / WAV 母本均仅留存本机 D/F 盘（NAS 待备份），不提交至公开 Git 仓库。
- 本次推送基于 `origin/main`（`809ef6967`）的干净隔离索引，精确提交本批 6 份纯新增 C++ 头文件、14 份自包含源码改动、11 份外科合并后的共享源码/配置/文档/SKILL、1 份新增 SKILL 契约、9 组精简 `Tools/` 生产脚本（80 文件）与本发布包（3 文件）；凡依赖尚未合入 `origin/main` 的并行会话拆档/符号的本地钩子均严格隔离不外泄，完整登记于 [Integration/order.json](Integration/order.json)。
