# 野外营地体系重构、统一世界时钟、炼金药水/手记 V2 与蒸汽机械工坊（R1→R3 + Batch 3 + 收尾加固）收尾发布记录（2026-12-22）

本批为 2026-12-20 至 2026-12-22 跨功能对话收尾发布记录，严格遵循 `FPSGAME/WORKFLOW.md §4.1 / §7 / §8` 完成同盘可逆归档（零穿越联接）、SKILL 与工程规范沉淀及干净隔离工作树增量推送，不包含其他并行会话的未发布改动，也不向公开 Git 仓库提交任何 UE 二进制 `.uasset`/`.umap`、Blender/FBX 模型、贴图或审片截图。

## 1. 本批核心交付

1. **野外营地升级体系重构 & 统一世界时钟 & 皮革 T1–T5 优化**：
   - 按 `野外营地.docx` 重构各营地轨道（去除原木芯 `+0%` 从铁木芯 `+2%` 起步；`leather_t1..t5` 廉价/次级/普通/优质/特级皮革全 5 阶建模+优 UV+共享母材 `M_WildlifeLoot_Master`+图标；Lv1–Lv5 普通/优秀/稀有/史诗/神话品阶池；`08:00` 统一结算与 `18:00–06:00` 跨图一致夜间；营地个人偏好档与每选 8/10 份；`PendingOutpostItems` 溢仓暂存防蒸发；冶炼 Lv4/Lv5 附赠每日银/金锭额度；背包+夹层+个人主仓联合扣料）。
   - 彻底剔除「祭品」玩法全部数据、资产引用与 C++ 调用链路，零残留编译通过。
   - 新增统一世界时钟子系统 `WorldClockSyncSubsystem.{h,cpp}`，并实现主神空间（`DayNight_Lighting`）关闭天气视听效果、恒定 `12:00` 正午且支持 F6 开发工具手动覆写时间。
   - 补齐缺失营地升级图标（`Tools/OutpostUpgrades/build_outpost_overhaul_icons_20261220.py`）。
2. **11 款炼金药水 V2 雕版腰封升级、女巫小屋研究站与《炼金手记》V2 便携阅读**：
   - 全 11 款药水统一调整配方、背包占格 `1×2`、最大堆叠 `5`；女巫小屋研究站 Track 8–10 按规则重调为初始自带 Lv1 并校准催化晶消耗。
   - 打造 5 阶 3-LOD V2 手工铜版/巴洛克雕版腰封与递进 3D 金属件/双色封蜡瓶模及 `512×1024` 背包图标（`Tools/AlchemyWorkbench/{author_potion_waistband_v2,import_potion_waistband_v2_ue5,render_potion_icons_v2_20261220}.py`、`PotionVisuals.{h,cpp}`、`potion_visuals.json`），全同步 1P/3P/世界掉落/空瓶抛掷。
   - 升级《炼金手记》V2（`/Game/Building/AlchemyManual20261221/` `62` `.uasset`：3K 雕版羊皮纸、17 张钢笔水彩插画、11 张药水彩绘、3D 硬皮装帧与 `2×2` 便携物品 `alchemy_manual` 随身翻阅），统一 `alchemy-recipes.json` 中 `赤脉花萃取液` → `赤脉根萃取物`。
3. **蒸汽机械工坊（`SteamWorkshop-R1 → R3 + Batch 3 + 收尾 P0 加固`）**：
   - **R1**：在 `(X=+83 m, Y=-174 m, Yaw=+82°)` 整平 `28.4×19.2 m` 工坊台地并修筑 `120.84 m` 连通赤岭铁矿场土路（`8/8` 邻区 `0 cm` 零漂移），西扩 R48 道路域至 `Y ∈ [-240..+960] m`（`+0.00 MB` 显存），导入 3 件 Meshy 英雄设备 + v3.2 锁相浮雕建筑/石板地 + Direct3D 摆件并装配双态流送子关卡 `L_ForestSteamWorkshop`（默认废弃态，`fps.SteamWorkshop.PreviewRestored 0/1` 可切换修复态 V5）。
   - **R2**：修复倾斜木构世界 UV 锯齿、升级 2K `TC_BC7` + 2K 锐利木纤法线，重构 `SM_SW_LoadingPorch[_Ruined]`、`SM_SW_YardStructuresKit[_Ruined]`（非 Nanite 3-LOD 防辐条坍塌）与 `SM_SW_MainWorkshopHall[_Ruined]` 重型山墙桁架。
   - **R3 + 墙脚接地 R4 + Colab L4 Batch 3**：旧 5 件 Direct3D 道具升至 4K PBR + 各向同性颗粒微细节（替换方向性木纹消除鬼影），剔除废弃态低模草盆；铺设 `14` 处纯原生 SM6 `DeferredDecal` + `30` 簇 `Landscape_0` 逐点接地碎石 `HISM`（根治 `Rotator` 位置参数浮空）；经 Colab L4（`1024 / 90k tris`，`12.6–13.7 GiB` 峰值显存零 OOM）产出 Batch 3 四件装饰（铁砧木桩、油桶托盘、蒸汽管阀堆、露天工具箱）4K 分区精修并双态各落位 `6` 处。
   - **收尾 6 项 P0 加固**：补齐 `DefaultGame.ini` AlwaysCook；Batch 3 12 组件双挂 `SteamWorkshop.Solid + SteamWorkshop.SmallProp`（+ 7 件院落小件挂 `SmallProp`），`RefreshSteamWorkshopState()` 专服隐藏永久贴花与无碰撞碎石 HISM 并关闭小件 HWRT/MeshDF；2 套母材改接真实 `/Game/Weather/Materials/MPC_FPS_Weather.WeatherWetness`、全 6 套不透明母材开启 `used_with_static_lighting=True`；8 件高面 Nanite 摆件由 `438,447` 复杂三角面收敛为 4-hull 紧凑简单凸包 + `CTF_USE_DEFAULT`，`790`-tri 压力表关 Nanite；`FPSWeatherManager.cpp:675` 增加 `if (SurfaceEffects)` 判空。

## 2. 验证状态与测试边界

- **已验证（本机离线编译、原子发布与无头冷启回读）**：
  - `SteamWorkshop-R3` 正式原子发布：`changed=51, added=37`（`F:/FPSGAMEData/ArtProduction/HillsForestPath/SteamWorkshop-R3/published.json` 与 `rollback_steam_workshop_r3.ps1`）。
  - `FPSGAMEEditor Win64 Development`：`BUILD_EXIT=0`、`OUR_STALE=0`（`Binaries/Win64/UnrealEditor-FPSGAME.dll` 时间戳 `2026-12-22 21:28:23`）。
  - UE 5.8 `-NullRHI` 正式工程冷启回读：`FORMAL_COLD_VERIFY_EXIT=0`（`fallback_rain=False` `8/8`、`used_with_static_lighting=True` `6/6`、全部 12 件 Nanite 摆件 `simple_col=1 / CTF_USE_DEFAULT`、`SM_SW_MeshyPressureGauge nanite=False`、`batch3_solid_smallprop_ok=12/12`、`small_rt_leak=0`、`failures=0`）。
  - 前序分项验证：`AlchemyManualFlowAudit` `113/113 PASS`、`PotionTiersV2` UE 5.8 D3D12 五视角验收通过、`SteamWorkshop-R1/R2/R3/Batch3` 全视角 D3D12 离屏目检通过。
- **未验证范围**：`runtime_tested=false`（本次未启动交互式 UE Editor、PIE、实机联机或打包游戏 EXE；实机游玩与多人联机验证交由用户执行）。

## 3. 工程规则与 SKILL 知识沉淀

- 新增并同步「场景装饰物准入与路缘/小件全清单门禁（2026-12-22）」至 `AGENTS.md`、`WORKFLOW.md`、`skills/asset-model-workflow/SKILL.md`、`skills/ue5-landscape-authoring/SKILL.md` 与 `skills/ue5-pcg-building/references/scene-development-standard.md`。
- 更新 `skills/ue5-landscape-authoring/references/hills-road-verge-and-village-division-standard.md`：沉淀 UE 5.8 Python 纯原生 `DeferredDecal` 同步 SM6 编译（`get_statistics + flush_all_shader_compilation()`）、权威 `/Game/Weather/Materials/MPC_FPS_Weather` 路径，以及墙脚碎石逐点 `Landscape_0` Z 追踪与 `Rotator(pitch=, yaw=, roll=)` 关键字强约束。
- 更新 `skills/_shared/fpsgame-task-closeout-audit/references/closeout-audit-checklist.md`：沉淀野外双态据点 `*.Solid + *.SmallProp` 标签契约与专服贴花/碎石隔离、Direct3D 30k–90k 高模 4-hull 简单凸包收敛、各向同性微细节防跨材质木纹鬼影及 `used_with_static_lighting=True` 门禁。
- 更新 `skills/_shared/asset-model-workflow/references/direct3d-colab-r3.md`：沉淀 Colab L4（`22.5 GiB`）实测 `1024 / 90k tris / 15 steps` 零 OOM 基线（`12.6–13.7 GiB` 峰值显存）、429 冷却重试 + `1024→512` 兜底及单壳复合材质去旋分层 4K PBR 规范。

## 4. 同盘可逆清退归档（`OutpostAlchemySteamWorkshopCloseout_20261222`）

- 仅移入本轮产生的 R1/R2/R3 独立 Stage 宿主副本（先经 `cmd /c rmdir` 安全解链 `398` 处 NTFS 联接，零穿越正式目录）、Stage 私有 `DerivedDataCache`、Blender `.blend1` 自动备份、全部过程审片截图/QA 拼板/临时渲染、`__pycache__`、一次性日志及已被替代的 V1 预览脚本；**全部终稿 `.blend`/FBX/4K 贴图母本、改前无损回退备份（`SteamWorkshop-R{1,2,3}/Before/`、`rollback_steam_workshop_r{1,2,3}.ps1`、`PotionIcons20261220/Backup/`）及全部导入/发布回执均 100% 原位保留**。
- **同盘移入 `trash/` 不释放磁盘空间（`space_released_bytes=0`）**：
  - **D 盘** `D:/FPS3D/FPSGAME/trash/OutpostAlchemySteamWorkshopCloseout_20261222/`：`17` 文件（`1.11 MiB`）
  - **F 盘** `F:/FPSGAMEData/trash/OutpostAlchemySteamWorkshopCloseout_20261222/`：`68,029` 文件（`11,556.04 MiB`）
  - **合计**：`68,046` 文件（`11,557.15 MiB`），`skipped=0`，逐文件移动前后 SHA-256 100% 一致，`398` 处 Stage 联接安全解链。
- 仓库侧摘要：[retired-summary.json](retired-summary.json)；完整逐文件 SHA-256 恢复清单（位于 `trash/` 外）：`F:/FPSGAMEData/ArtProduction/OutpostAlchemySteamWorkshopCloseout_20261222/retired.json`。

## 5. 本机留存二进制与并行会话隔离边界

- UE 正式资产包（`/Game/ForestPathStudy/VillageRegion/SteamWorkshop/`、`/Game/Building/AlchemyManual20261221/`、`/Game/Items/Consumables/PotionTiersV1/`、`/Game/Items/WildlifeLoot20261207/`、`/Game/UI/Icons/{Items,OutpostUpgrades}/` 及更新后的丘陵主图/道路 PCG）与 F 盘源工程仅留存本机 F 盘（NAS 待备份），不提交至公开 Git 仓库。
- 本次推送基于干净隔离工作树（`origin/main` 基线 `fe8cb3fc9`）精确提交本轮 100% 纯净自包含工具链（39 文件）、自闭合 `PotionVisuals.{h,cpp}`、精确 `potion_visuals.json` / `DefaultGame.ini` 增量、8 处工程规则/SKILL 沉淀及本发布说明；对混有其他并行会话未发布拆分或依赖链（如 `OutpostWorkers`、`VillageDivisionDressing`、`HillsBackgroundStreaming` 等）的共享 C++/JSON 宿主文件，按 `WORKFLOW.md §7 / §8` 不直接覆盖 `origin/main`，其完整清单见 [Integration/order.json](Integration/order.json)（均已在本机 `D:/FPS3D/FPSGAME` 编链通过 `BUILD_EXIT=0 / OUR_STALE=0`）。
