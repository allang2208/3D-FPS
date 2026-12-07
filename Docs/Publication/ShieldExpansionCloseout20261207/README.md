# ShieldExpansionCloseout20261207 收尾发布说明（2026-12-07）

## 1. 发布范围（仅源码、玩法 JSON、可复现 Python 制作/导入脚本、技能与发布文档，零二进制资产）

- **木质小圆盾 4 槽模块化改造与铁匠台 3D 预览（`boss / rim / grip_strap / wood_material`）**：
  - 核心系统与视觉：`Source/FPSGAME/Weapons/Shield/{ModularShieldVisual.h,ModularShieldVisual.cpp,ShieldGunsmith.cpp}`、`Source/FPSGAME/UI/M4ShieldGunsmith.cpp`、`Content/ColdSteelData/{shield-gunsmith.json,wooden-buckler-modules.json}`。
  - 全量改造件与玩法接入：3 款盾芯（尖刺铁盾芯 `spiked_iron_boss`、轻量化平面盾芯 `lightweight_flat_boss`、镂空网格盾芯 `openwork_lattice_boss`）、3 款木面材质（铁木镶板 `ironwood_inlay`、鞣革包覆 `tanned_leather_wrap`、导魔银纹胡桃木 `conductive_silver_walnut`）、2 款握把（轻型缠皮铁杆握把 `lightweight_wrapped_grip`、锻钢包革护手握把 `forged_steel_leather_grip`）、2 款特殊包边（凹槽轻量包边 `notched_lightweight_rim`、锯刃旋锋包边 `serrated_bladed_rim`），覆盖格挡/弹反/物魔远减伤/格挡反伤/流血/击退/持枪后坐与换弹协同全链路；修复改造台左侧槽位默认图标回退（`category_<slot>`）及改造后主手手枪扭曲。
- **盾系列装备浮窗缩略显示标准（`ShieldTooltipSummaryStandard20261206`）**：
  - 规范文档：`Docs/UI/shield-tooltip-summary-standard-20261206.md`、`Docs/UI/{ui-cold-steel-design-system.md,README.md}`。
  - UI 全链路：`EKind::Shield` 独立 2×3 中性核心实值网格、上限 6 行 `SummaryPreview`（正向在上、代价绝不截断、枪械协同与旋刃流血合并）、固定详情 `EGroup::Defense` + `防御公式` 抽屉 + `shield_opt:` 零基线对比及图鉴/铁匠台同源术语。
- **盾系武技平衡重调与冲撞裹挟机制（`ShieldSkillsRebalanceCarry20261207`）**：
  - 复仇飞盾：`escalatingImpact` 调整为 `+5/+10/+15%` 上限 4 层（最高 `+60%`）、同目标每复击 2 次涨 1 层、复击易伤减半、回程穿透不吃递进；核心 B 同目标复击按 `55%/40%/30%` 伤害与 `120/90/70` 削韧逐次衰减、接盾减剩余 CD 调至 `20%`；`cycloneReflux` 同目标复击按 `0.5` 折算。
  - 盾牌冲撞核心 A「撼地终结」融合推进裹挟：沿途持续硬直裹挟 `≤5` 名普通或已破韧可位移目标至终点强制击倒（`1.4 / 1.7 s`），撞击首领/Boss 或不可位移目标遵循阻停规则，震地波与急停增伤同步重平衡（`3.4 m / 85%`、急停 `3.8 m / 115%` 每裹挟 1 敌 `+8%` 限 3 层），双端权威同步（`OffhandShieldCharge.cpp`、`ColdSteelShieldChargeAuthority.cpp`、`MonsterMeleeKnockback.cpp`）。
- **木工工作台接入木质小圆盾（`WoodworkingWoodenBuckler20261207`）**：
  - `Content/ColdSteelData/{woodworking.json,woodworking-recipes.json}`：`woodwork_wooden_buckler` 配方 + `wooden_buckler_disc` 1:1 比例正十六边形圆盾木坯切割样板（`2:1` 面板分轴归一化 + `requiredClearance=0.94` 防四刀方切）。
  - `Source/FPSGAME/Building/WoodworkingQuality.{h,cpp}` 与 `ShieldStats.{h,cpp}`：新增 `EChannel::Defense`（木芯 + 手艺最高 `+25%` 同步放大物防与魔防）。
- **收尾全链路联机/专服/渲染性能加固（`ShieldCloseoutAudit20261207`）**：
  - 修复 3P `OffhandShield` 子件隐藏标签同步、飞盾 `COND_InitialOnly` 外观复制/专用服 `BaseDiscQuat` 旋转/监听服 `bPlayLocalFX` 音效去重/宿主死亡 `CancelSilently`、盾冲通道竞态重试与 `EndMode` 收尾区分、`EndPlay/RefreshEquipment/PrepareForDisconnect` 裹挟与飞盾清理、盾技回体统一走 `RefundOathStamina` + 跨技能 CD 即时回执、专用服掉落物视觉隔离、1P/3P/飞盾 RT/DF/GI/Decal/Cull 渲染隔离与 1P 属性缓存。
  - *并行拆分边界注记*：快速盾击 `F` 专服精通增伤与锯刃包边联机结算补丁已在本机拆分文件 `ColdSteelPlayerHitValidation.cpp` / `ColdSteelPlayerHitSettlement.cpp` 生效并编入本机 DLL；因该两份拆出文件尚未入库 `origin/main`，本提交不夹带其外围未推送拆分结构，留待后续命中拆分批次一并合入。
- **主手手枪 + 副手盾牌换弹后甩与切盾非机械动作优化（`PistolShieldReloadEquipMotion20261207`）**：
  - 1P 绕左肩三段式有力后甩（`SampleReloadSlingLower`，旁路指数拖影并支持中途取消零跳变回位）、换弹空左手左后甩衔接（`FPSCastingMeshComponent.cpp`）、换弹回手与常规切盾宽弧扫入过冲阻尼定格（`SampleReloadSlingRaise` / `EquipClipFraction` / `SampleEquipAccent`）、主手 `PistolRightWeight` 进度锁步与枪柄零端点微偏（`FPSGAMECharacter.cpp`）、镜头随动与既有 `Whoosh/GuardBrace` 节拍音效，以及 3P/远端 `FPSBodyShieldPose.inl` 零额外网络带宽同步。
- **可复现 Python 制作/图标/导入脚本与元数据（零二进制、零密钥）**：
  - `SourceAssets/Weapons/Shields/WoodenBuckler/`（30 份现用 `.py` 建模/贴图/图标/导入脚本 + `Modules/buckler_*_meta.json` 9 份几何元数据）。
- **技能沉淀（SKILL）**：
  - `skills/ue5-weapon-workflow/references/offhand-shield-and-universal-guard.md`（§6 模块化盾牌改造、单面剔除、盾技平衡/裹挟、木工圆盾与手枪+盾非机械换弹/切盾规范）。
  - `skills/ue5-fps-arms-animation/SKILL.md`（1P/3P 副手盾换弹后甩与切盾非线性动作索引）。
  - `skills/ue5-ui-umg-slate/SKILL.md`（盾系列浮窗缩略标准 `EKind::Shield` 与槽位默认图标回退）。
  - `skills/ue5-multiplayer-netcode/SKILL.md`（规则 34：模块化副手盾/飞盾投射物/冲撞裹挟/回体账本联机与专服铁律）。

## 2. 清理归档、模型 LOD 决策与内容依赖（不入公开 Git）

- **已归档冗余/一次性/检测截图/自动备份文件**：**187 个文件（`147.69 MB`）** 已同盘迁移至 `trash/ShieldExpansionCloseout20261207/`，逐文件 SHA-256 校验零误差（`sha256_mismatches=0`）；完整逐文件恢复清单位于隔离目录外 `F:/FPSGAMEData/ArtProduction/ShieldExpansionCloseout20261207/cleanup-manifest.json`，摘要见同目录 [cleanup-summary.json](./cleanup-summary.json)：
  - `D:/FPS3D/FPSGAME/trash/ShieldExpansionCloseout20261207/`：26 文件（`34.18 MB`），含 8 份 Blender `.blend1` 自动备份（`30.03 MB`）、15 份中间轮次构建日志（`3.92 MB`）及 3 份 `__pycache__/*.pyc`（`0.23 MB`）。
  - `F:/FPSGAMEData/trash/ShieldExpansionCloseout20261207/`：161 文件（`113.51 MB`），含本轮全部 11 组 `ArtReviews/WoodenBuckler*` & `WoodworkingWoodenBuckler20261207` QA 审图/拼图/原始图标中间帧（154 文件，`103.92 MB`）、4 份已替代木盘清洁前 `Before/` 备份（`8.77 MB`）及 3 份一次性 UE 导入日志（`0.83 MB`）。
  - **完整保留**：全部正式 UE `.uasset`（`/Game/Weapons/Shields/WoodenBuckler20261128/` 16 个圆盾/模块网格均具 3 级自动 LOD `100%/55%/25%` 并按高频 `Movable` 与 POM 规范保持 Non-Nanite）、全部正式冷钢图标（`Content/ColdSteelData/AttachmentIcons20260913/ue_wooden_buckler_*`）、全部可编辑 `.blend`/`.fbx`/PBR 原图、全部 30 份 `.py` 脚本及全部 10 份 `F:/FPSGAMEData/ArtProduction/WoodenBuckler*20261206/import_receipt.json`。
- **本地二进制资产依赖（不入公开仓库）**：
  - `/Game/Weapons/Shields/WoodenBuckler20261128/`（模块网格、材质、2K/4K PBR 贴图与特效）
  - `Content/ColdSteelData/AttachmentIcons20260913/ue_wooden_buckler_*.{png,uasset}`

## 3. 构建与校验状态

- **UE 5.8 无头资产与 LOD 审计**：`UE_AUDIT_EXIT=0`（78 资产零缺失引用）、`LOD_PROBE_EXIT=0`（16/16 盾与模块 3 级 LOD + 3 透明 FX 1 级 LOD，贴图 `NeverStream=False` 压缩合规）。
- **编链核验（本机完整宿主）**：`FPSGAMEEditor Win64 Development` 编链零错（`BUILD_EXIT=0`，`UnrealEditor-FPSGAME.dll` `2026-12-07 15:14:37`，`70,720,512 B`，最新改动 `STALE=0/8`，`DLL_MARKERS=2/2`）。
- **运行验收**：`runtime_tested=false`（未主动启动交互式 UE/PIE；用户已反馈满意，单机与联机实机表现交由用户日常体验）。
