# QJB-201 / PKM / M249 轻机枪升级与 AKM 火长矛 V4 × 全 3 枪身 Direct R3 × 4 后握把抓握 × 仓库崩溃修复收尾发布记录（2026-12-24）

本批为 2026-12-21 至 2026-12-24 期间 **QJB-201 V3 全枪重制与 MW19 三供弹动画/大弹鼓全枪推广、PKM 方案 B 左上臂避镜与 MW19 开火/消音开火声替换、M249 弹箱消闪、三挺机枪 `-15%` 统一减速与 3 机枪+3 霰弹枪动态背包图标、AKM 火长矛 V4 烬火磁轨炮×高速自转红光核心、AKM 全 3 枪身 Direct R3 战术件与全 4 后握把右手精确抓握、UE 5.8 `UEditableTextBox::SetWidgetStyle` 悬空栈指针崩溃全仓修复及收尾 P0 联机/3P/专服加固** 的正式发布记录。严格遵循 `FPSGAME/WORKFLOW.md §4.1 / §7 / §8` 执行同盘可逆归档、SKILL 知识沉淀与基于 `origin/main`（`a012bdc27`）的干净隔离索引精准推送，不包含任何其他并行会话的未推送改动，也不向公开 Git 仓库提交任何 UE `.uasset`、Blender/FBX 模型、音频或审片媒体。

## 1. 本批 6 大核心交付

1. **QJB-201 轻机枪 V3–V7 4K PBR 全枪翻新与 Wave 1 枪口/导轨/Direct R3 升级（`/Game/Weapons/LMG201Upgrade_20261221/`、`/Game/Weapons/TacticalDevices20260913/DirectFit20261219/`）**：
   - 8 套 4K 全流程 PBR UV 集重制（原厂后托、圆边防滑后握把、三角洲护木/散热罩、高精度 ADS 机械瞄具、长弹 40 发弹匣、布弹药袋、双脚架与大弹鼓）；
   - 补齐 5 款 4K 通用枪口（`M7-3B` / `KRS-42` / `NT4-S` / `KESTREL-9K` / `VEX-30M`，准星与重枪管轴线 `Z=+46.50 mm` 对齐）及 V7 双侧 5 槽 CNC 皮轨 + Direct R3 战术件直锁。
2. **QJB-201 MW19 三供弹动作库（Wave 2 R5）与 75 发大弹鼓 `DrumV2_MW19` 跨 8 支长枪推广（`/Game/Weapons/LMG201_MW19_R5/`）**：
   - 完成软弹链布弹药袋、40 发弯匣、75 发大弹鼓三供弹 60 Hz 动作库，引入零扭腕 2-Bone IK 与右侧独立拉机柄分体联动，消除弹链/空仓换弹手臂拉伸，复用成熟战术冲刺；
   - 原位升级 QJB-201 大弹鼓为 `DrumV2_MW19`（剔除旧模型/贴图/材质），并将定稿非空仓/空仓大弹鼓抓握、敲落交接与物理掉落时序统一覆盖至其余 7 支大弹鼓长枪（AKM/A762/Saiga-12K/M4A1/HK416/QBZ-191/M16A2）。
3. **PKM / M249 专项精修、全三挺机枪 `-15%` 统一减速与 3 机枪+3 霰弹枪实时图标**：
   - **PKM 方案 B 上臂避镜**：新增 `PKMArmOpeningControls.inl` 接入 `FPSOutfitArmClearance`，绕固定左腕枢轴平滑微撤锁骨/上臂（裸臂与重袖双包络），在不改动任何左手抓握关键帧的前提下彻底消除初次装备/换弹时左上臂进入 1P 镜头；
   - **PKM 原包开火声替换**：接入 4 变体 MW19 开火声与 4 变体消音开火声（`/Game/Weapons/PKM_MW19_R2/Audio/`）；
   - **M249 弹箱消闪**：在 `PKMLowpolyWeaponAssets::EvaluateFeedSectionVisibility` 与 `M249MW19Assets.h` 对齐 1P/专服 3P 逻辑切换帧并消除共面 `__OldBox`/`__NewBox` 同框闪动；
   - **机枪统一减速 `-15%` & 实时背包图标**：`skills.json`、`gunsmith.json`、`ColdSteelStatusModel.h`、`ColdSteelSkillPageLayout.cpp`、`MachineGunMovementAuditCommandlet.cpp` 统一由 `0.67`（`-33%`）调至 `0.85`（`-15%`）；全部 3 挺机枪与 3 把霰弹枪纳入实时动态背包图标规则并统一 M249 棚拍曝光。
4. **AKM 火长矛 V4 烬火磁轨炮 × 独立 360° 高速自转红光核心（`/Game/Weapons/AKMIronSturgeon/{R6,R19,R25}/`）**：
   - 精简宿主骨架 `SK_AKM_FireLance_Base`（保留 100 骨与 6 槽精确材质名，仅在 `M_AKM_Soviet_PBR` 留 1 占位面杜绝旧铁壳穿入中空炉窗）+ 4-LOD 外壳 `SM_AKM_RedRidge_Exterior`（`52,455→4,196`）与零显存共享贴图折瞄变体 `SM_AKM_RedRidge_OpticClear`（`51,195→4,095`）+ 独立 4-LOD 涡轮转子 `SM_AKM_FireLance_Rotor`（`6,528→522`）+ 3 套含原生 `WeaponWetness`/`CoreHeat` 材质与 12 张流式贴图（8×4K + 4×2K，`never_stream=False`）；
   - 新增 `UAKMFireLanceRotorComponent`（待机 `320°/s` + 呼吸红光，1P/3P 开火 `NotifyShot()` 飙至 `2160°/s` + `CoreHeat→1.0`，改枪台 3D 实时自转，3P `3000 cm` 剔除/遮挡降频/脏检查，三重专服短路）。
5. **AKM 全 3 枪身 Direct R3 战术件 × 全 4 款后握把右手精确抓握与 1P/3P 补齐**：
   - Body 0 原厂 AKM 右侧 8 字双管 CNC 夹具单槽 + Body 1 火长矛 V4 永久 5 槽前置 CNC 底轨单槽 + Body 2 魔晶护盾下/右双槽（9 件 4-LOD Non-Nanite `SM_Direct_AKM_*` 0 碰撞，兼容全 5 款前握把零干涉）；
   - `modular_outfits.json`（男女双表）与 `FPSBodyRifleStockContacts.h` 补登 `SK_AKM_FireLance_Base`，`PhantomRearGripVisual.cpp` 同步 1P/OwnerSee 标志；经 GeometryScript UE-cm `.bin` 重建 3-LOD `SM_AKM_StableAntiSlipRearGrip`（`8,892→2,222`）与 `SM_PhantomRearGrip`（`109,306→10,931`）；全 34 条 `/Game/Weapons/AKM_MW19_R1/AKM/` 动画落盘 `R2_SnugNatural`。
6. **UE 5.8 `UEditableTextBox::SetWidgetStyle` 崩溃全仓根治 & 收尾审计 3 项 P0 联机/3P/专服加固**：
   - 根除 `UEditableTextBox::SetWidgetStyle` 传栈局部 `FEditableTextBoxStyle` 导致的 `SlateRHIRenderer` `0x00000000005744e4` 访问违例（`ColdSteelShopWidget` / `ColdSteelInventoryPopup` / `ColdSteelWarehouseWidget` 升级为 `UPROPERTY(Transient)` 持久成员）；
   - `FPSPlayerBodyEquipment.cpp` 将 `ue_akm` 与 `ue_lmg201` 纳入 `bFittedRail` 并将 AKM 3P `M_AKM_FactoryStock`/`M_AKM_FactoryRearGrip` 隐藏段匹配放宽至 `AKMSoviet::Matches(Source)`（消除原厂 AKM 3P 木件重影）；`AKMRedRidge.cpp` 补齐 PIE DS `W->GetNetMode()==NM_DedicatedServer` 与 `Rotor->bUseAttachParentBound=false`；`AKMFireLanceRotorComponent.cpp` 补齐 `GI->IsDedicatedServerInstance()` 与 `IsLocalController()` 本地相机遍历。

## 2. 验证状态

- **已验证（离线编译、静态校验与 UE 5.8 无头实测）**：
  - `FPSGAMEEditor Win64 Development` 编链通过：**`BUILD_EXIT=0 / OUR_STALE=0`**（`Binaries/Win64/UnrealEditor-FPSGAME.dll` `2026-12-24 01:33:25`）。
  - 改造件与附魔文案门禁 `validate_modification_copy_standard.py` 通过：**`COPY_STD_EXIT=0`**（`19` 目录 `937` 项 + `18` 卷轴，`violations=0`）。
  - 独立 `-NullRHI` 冷启资产审计通过：**`AUDIT_EXIT=0`**（`CLOSEOUT_ASSET_AUDIT_OK errors=0`，实测 `14` 静态网格 + `1` 骨骼网格 + `3` 材质 + `12` 贴图 + `34` 动画全绿，回执留存于 `F:/FPSGAMEData/ArtProduction/LMG201AndAKMFireLanceCloseout_20261224/closeout_asset_audit_20261224.json`）。
  - UE 5.8 D3D12 离屏实拍 16 视图（12 帧着色器预热零灰马赛克）及 `ColdSteelWeaponIconCatalog -Only=ue_akm`（`failures=0`）全通。
- **未验证范围**：`runtime_tested=false`（本轮收尾未启动交互式 UE Editor、PIE、实机联机或打包 EXE）。

## 3. SKILL 知识沉淀

- 新增 [AKM 火长矛 V4、全 3 枪身 Direct R3 战术件、4 后握把抓握与三挺机枪动画/音效工程契约](../../../skills/ue5-weapon-workflow/references/firelance-tactical-lmg201-and-grip-contracts.md)
- 更新 `skills/ue5-weapon-workflow/SKILL.md`、`skills/ue5-gmod-workflow/SKILL.md`
- 更新 `skills/ue5-ui-umg-slate/SKILL.md`（新增 UE 5.8 `UEditableTextBox::SetWidgetStyle` 悬空栈指针崩溃强制红线）
- 更新 `skills/_shared/fpsgame-task-closeout-audit/references/closeout-audit-checklist.md`（补充精简传说宿主骨架双表登记、Direct R3 3P 排序与原厂隐槽、三重专服/本地相机及 `UEditableTextBox` 生命周期审计要点）

## 4. 同盘可逆清退归档（`LMG201AndAKMFireLanceCloseout_20261224`）

- 仅移入本对话产生的 8 份阶段 `Work/` 缓存日志目录、4 份已淘汰 R25 概念排版脚本、56 份一次性诊断/QA/早期废案脚本、20 份 `__pycache__`、233 份 `ArtReviews/` 审片图/视频、264 份被 V4/R5/GeometryScript `.bin` 取代的中间阶段源文件（含 `R25_VamplateLance` V5/V6/Direct3D_R3 废案、`LMG201 R1..R4`、Meshy V1–V2/Raw4K、AKM 后握中间 FBX）及 5 份 `.blend1` 自动备份；**全部终稿可编辑 `.blend` 母本、终稿 FBX/GeometryScript `.bin`、终稿 4K/2K PBR 贴图、不可变 `Backup_*` / `Before*` 回退包、导入与审计回执及可复用 `Tools/` 生产脚本均原位保留**。
- **同盘移入 `trash/` 不释放磁盘空间（`space_released_bytes=0`）**：
  - **D 盘** `D:/FPS3D/FPSGAME/trash/LMG201AndAKMFireLanceCloseout_20261224/`：`1,150` 文件（`531.20 MiB`）
  - **F 盘** `F:/FPSGAMEData/trash/LMG201AndAKMFireLanceCloseout_20261224/`：`502` 文件（`5,629.16 MiB`）
  - **合计**：`1,652` 文件（`6,459,609,563 B` / `6,160.36 MiB`），`skipped_count=0`，逐文件移动前后 SHA-256 100% 一致。
- 仓库侧摘要：[retired-summary.json](retired-summary.json)；完整逐文件 SHA-256 恢复清单（位于 `trash/` 外）：`F:/FPSGAMEData/ArtProduction/LMG201AndAKMFireLanceCloseout_20261224/retired.json`。

## 5. 本机留存二进制与并行会话隔离边界

- UE 正式资产包（`/Game/Weapons/{LMG201Upgrade_20261221,LMG201_MW19_R5,PKM_MW19_R2,M249_MW19_R2,AKMIronSturgeon/{R6,R19,R25},TacticalDevices20260913/DirectFit20261219,StableRearGripV2_20261214/AKM,RearGripFinish20260913/AKM/phantom,AKM_MW19_R1/AKM}/`）、背包图标 PNG 与 F 盘可编辑母本均仅留存本机 D/F 盘（NAS 待备份），不提交至公开 Git 仓库。
- 本次推送基于 `origin/main`（`a012bdc27`）的干净隔离索引，精确提交本批 5 份纯新增 C++ 源码、32 份自包含源码改动、27 份外科合并后的共享源码/配置/数据/文档、5 份 SKILL 文档、7 组精简 `Tools/` 生产脚本（72 文件）与本发布包（3 文件，合计 `144` 文件）；凡依赖尚未合入 `origin/main` 的并行会话拆档/功能的本地钩子均严格隔离不外泄，完整登记于 [Integration/order.json](Integration/order.json)。
