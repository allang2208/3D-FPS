# 枪械/瞄具/止鸣消音器与霰弹枪方案 B 升级收尾发布记录（2026-12-23）

本批为 2026-12-22 至 2026-12-23 期间 M870 方案 B 升级与全 19 系垂直握把法线修复、Super90 MW22 Expedite 12 移植与阻手器全系统一、6 款瞄具（`PX-20` 2× / `HX-10` 全息 / `PSO-1` / `TX-800R` 热成像 / `EOTech 552` / `VX-16` 1-6× LPVO）、止鸣狙击消音器 `ZM-762S` 精雕重构及全景收尾 P0 加固的正式发布记录。严格遵循 `FPSGAME/WORKFLOW.md §4.1 / §7 / §8` 执行同盘可逆清退归档、SKILL 沉淀与隔离索引精准增量推送，不包含其他并行会话的未发布改动，也不向公开 Git 仓库提交任何 UE `.uasset`、Blender/FBX 模型、音频或审片媒体。

## 1. 本批 8 项核心交付

1. **M870 MW19 方案 B 战术冲刺、4K Hero 快装器物理掉落与垂直握把拇指修复（`/Game/Weapons/M870_MW19_20261222/`）**：
   - 重制 `super_sprint_{in,loop,out}` 为与步枪/机枪一致的单手高位战术冲刺 + 左手 $C^2$ 离握摆臂（退出直回当前前握把，零裸护木绕道与手腕拉伸）；精修垂直握把包覆拇指姿态。
   - 重制 4K PBR `SK_M870_Speedloader_Hero` + `SM_M870_LoaderGuide_Hero` + 物理抛飞空管 `SM_M870_Speedloader_Dropped`，升级 COD 节奏加速推进与 `f=74` 腕甩交接客户端本地物理掉落（含 `!IsRunningDedicatedServer() && GetNetMode()!=NM_DedicatedServer && IsLocallyControlled()` 守卫）。
2. **垂直握把破面/法线修复全 19 枪族覆盖（`/Game/Weapons/VerticalGrips_20261220/`）**：
   - 修复 `vg_high_low.py` / `vg_master.py` 及全 19 枪族（含 `ue_lmg201`、`ue_pkm_lowpoly` 等全部适配体）垂直握把法线与缺面并批量重导 UE 5.8。
3. **Super90 MW22 Expedite 12 移植、战术夹爪与阻手器握姿全枪统一（`/Game/Weapons/Super90_MW22_20261222/`）**：
   - 沿用 103 骨 `M4` Manny 整臂嫁接 `SK_Super90_MW19_Manny`（`modular_outfits.json` 双角色 `jason`/`kaitlin` 登记 `rig_profile="M4"`），退役旧 `FSuper90SupportArmNode` 切入 `FGripPoseLayer` Manny 模式 + 方案 B 单手高位战术冲刺 + 48 kHz 现代金属 Foley。
   - 激活枪身 `MatchSaverZ` 实现侧挂红弹拨入抛壳窗 + 拍击闭锁空仓换弹（`SetMatchSaverShellVisible` + `ColdSteelSuper90Authority.cpp` 权威时序同步）；零额外贴图复用 M870 4K Hero 快装器与物理掉落管；将验收版阻手器握姿统一推广至全武器阻手器改造。
4. **`PX-20` 2× 棱镜瞄具与 `HX-10` 全息瞄准镜全枪升级（`/Game/Weapons/PrismScope2X_20261223/`、`/Game/Weapons/Holographic_20261223/`）**：
   - 弧线包边外壳与窄边大视野窗口（`HX-10` 纯净外框无内构遮挡、`PX-20` 扩口径 `R=1.80 cm` + 日光高亮 CQB-BDC 红宝石分划）、4K PBR 与全枪上导轨直锁适配。
5. **`PSO-1` 4K PBR 翻新、72 段正圆薄框目镜与跨镜串模根治（`/Game/Weapons/PSO1Refined_20261223/`、`/Game/Weapons/PSO1Russian20260923/`）**：
   - 保留经典外观并升级 4K 壳体 + 2K 目镜 PBR，重塑 72 段正圆光滑橡皮眼罩薄边与水密后镜盘（`PhysicalScopeScene.inl` & `FPSHelmetVisorWidget.cpp` `PSORadialScale` / `ApertureFrac=0.58`）；修复 SVD / 2× 跨镜污染并确保全 5 宿主网格恢复 4-LOD（`[1.0, 0.35, 0.14, 0.05]`）。
6. **`TX-800R` 热成像瞄具 R3 精雕重构与手枪/左轮全面禁装（`/Game/Weapons/ThermalScope_20261223/`）**：
   - 重做 `31.2k` 真加权法线矩形硬朗精雕壳体 + 双 4K `TC_BC7`（消除白点与糊面）+ 镂空双拱 1913-QD 夹具 + `3.8 mm` 浅框宽屏 OLED（视野 `+115%`、`ApertureFrac=0.62`）；在 `ThermalScopeAssets.h` / `GunsmithSystem.cpp` / `ThermalScopeVisual.cpp` 禁用全 6 款手枪与左轮。
7. **`EOTech 552`（`eoth_holographic`）3-LOD 瘦身（`-92.7%`）与全枪直锁去衔接件（`/Game/Weapons/EOTech552_20261223/`）**：
   - 181k→22.8k 3-LOD 减面 + 4K/2K `TC_BC7` PBR，彻底拆除 `M870` / `Saiga-12K` / `M249` / `RSH-12` 4 处冗余外挂衔接件并修复 `Super90` 悬空；禁用 4 款无顶轨手枪/左轮（保留原生顶轨 `ue_rsh12` 合体件）。
8. **`VX-16` 1-6×24 哑光银灰 LPVO 与 `ZM-762S` 止鸣狙击消音器精雕重构（`/Game/Weapons/LPVO1to6X_20261223/`、`/Game/Weapons/SniperZhiming_20261223/`）**：
   - `VX-16` 哑光喷砂银灰镜体 + 暗枪钢镂空悬臂 1913-QD 镜座 + `1.85 mm` 正圆窄边大视野（`Ø39.4 mm`）+ SFP CQB-BDC 分划 + 120° 拨杆，禁用 `ue_rsh12` 等全手枪/左轮并改由 `prism_scope_2x` 承接 RSH-12 KV 宿主。
   - `ZM-762S` `267 × Ø48 mm` CNC 沉雕双相干涉声纹 + 32 切面紫晶菱标（4K 本体 + 2K 珠宝 `TC_BC7`）、`1.20 mm` 阶梯 6 爪防 Z-Fighting 涡流枪口冠；M24 `-16.2 mm` 完整包覆原厂阶梯凸台、SVD 套用 `SVCHWeaponAssets::SightUp` 归零 `5.00°` 滚转、SVCh `7.0 mm` 过管咬合、全 15 个新建干材质原生接入 `WeaponWetness` 雨天光泽；翻新铆钉金属背包图标并补齐 SVD 专服 3P `FactoryMuzzle` 隐藏兜底。

## 2. 验证状态与收尾加固

- **已验证（本机离线编译、无头回读与 D3D12 离屏实拍）**：
  - **收尾 P0 加固**：恢复 `SM_PSO1_{AKM,PKM}` / `SM_AKM_RedRidge_PSO1` / `SM_RSH12_PSO1` 全部 4-LOD（同步修复 `import_pso1_ocular_r3_ue.py`）；将 10 份零引用退役 R2 `ThermalScope` `.uasset` 先 SHA-256 备份至 `Y:\备份\FPSGAME_AssetClean_20261223\ThermalScope_R2_Retired\` 再移出 `AlwaysCook`（实释 **`17.51 MiB`**）；全部 13 个新建干材质原生接入 `WeaponWetness`（`+0 MB VRAM`）；全 11 包经冷启回读确认 Non-Nanite 3–4 LOD / 无碰撞 / RT&DF 关闭。
  - `FPSGAMEEditor Win64 Development` 编链通过：**`BUILD_EXIT=0 / OUR_STALE=0`**（`Binaries/Win64/UnrealEditor-FPSGAME.dll` `2026-12-23 21:30:57`，`92,966,400 B`）。
  - UE 5.8 `-NullRHI` 独立冷启回读 **`CLOSEOUT_ALL_3_OK`**，`validate_modification_copy_standard.py` **`violations=0`**，全部新增包已登记 `DefaultGame.ini` `AlwaysCook`。
- **未验证范围**：`runtime_tested=false`（本次收尾未启动交互式 UE Editor、PIE、实机联机或打包 EXE；前期瞄具/消音器已完成 UE 5.8 D3D12 离屏实拍验收）。

## 3. SKILL 知识沉淀

- 新增 [瞄具直锁导轨、止鸣消音器与霰弹枪方案 B 升级工程契约](../../../skills/ue5-weapon-workflow/references/optics-zhiming-and-shotgun-upgrade-contracts.md)
- 更新 `skills/ue5-weapon-workflow/SKILL.md`、`skills/ue5-gmod-workflow/SKILL.md`
- 更新 `skills/_shared/fpsgame-task-closeout-audit/references/closeout-audit-checklist.md`（新增多宿主配件重导 1-LOD 防退化、禁装退役残件 SHA-256 备份清退与原生 `WeaponWetness` 湿态门禁）

## 4. 同盘可逆清退归档（`WeaponOpticsShotgunsCloseout_20261223`）

- 仅移入本轮产生的 12 份阶段 `Work/` 目录、55 份一次性概念/R2/QA/探测脚本、11 份 `__pycache__`、171 份 `ArtReviews/Weapons/` 审片 PNG/GIF、78 份已淘汰 `Concept_*`/`Model_R2` `.blend` 与草稿贴图及 5 份 `.blend1` 自动备份；**全部终稿可编辑 `.blend` 母本、终稿 FBX、终稿 4K/2K PBR 贴图、导入回执、`Backup_*` 备份与可复用 `Tools/` 生产脚本均原位保留**。
- **同盘移入 `trash/` 不释放磁盘空间（`space_released_bytes=0`）**（注：早先收尾审计阶段另行 SHA-256 备份至 `Y:\备份\FPSGAME_AssetClean_20261223\ThermalScope_R2_Retired\` 后删除的 10 份退役 R2 `.uasset` 已单独释放 `17.51 MiB`）：
  - **D 盘** `D:/FPS3D/FPSGAME/trash/WeaponOpticsShotgunsCloseout_20261223/`：`1,240` 文件（`815.01 MiB`）
  - **F 盘** `F:/FPSGAMEData/trash/WeaponOpticsShotgunsCloseout_20261223/`：`254` 文件（`645.08 MiB`）
  - **合计**：`1,494` 文件（`1,460.09 MiB`），`skipped_count=0`，逐文件移动前后 SHA-256 100% 一致。
- 仓库侧摘要：[retired-summary.json](retired-summary.json)；完整逐文件 SHA-256 恢复清单（位于 `trash/` 外）：`F:/FPSGAMEData/ArtProduction/WeaponOpticsShotgunsCloseout_20261223/retired.json`。

## 5. 本机留存二进制与并行会话隔离边界

- UE 正式包（`/Game/Weapons/{M870_MW19_20261222,VerticalGrips_20261220,Super90_MW22_20261222,PrismScope2X_20261223,Holographic_20261223,PSO1Refined_20261223,PSO1Russian20260923,ThermalScope_20261223,EOTech552_20261223,LPVO1to6X_20261223,SniperZhiming_20261223}/`）、铆钉图标 PNG 及 F 盘可编辑母本仅留存本机 F/D 盘（NAS 待备份），不提交至公开 Git 仓库。
- 本次推送基于干净隔离索引（`origin/main` 基线 `a076429b6`）精确提交本轮 6 份纯新增源码、39 份自包含源码改动、15 份精确外科补丁后的共享源码/着色器/配置/SKILL/索引、13 组精简 `Tools/` 生产脚本（62 文件）与本发布包；对尚未推送至 `origin/main` 的并行会话拆档或符号依赖，按 `WORKFLOW.md §7 / §8` 不覆盖 `origin/main`，清单登记于 [Integration/order.json](Integration/order.json)。
