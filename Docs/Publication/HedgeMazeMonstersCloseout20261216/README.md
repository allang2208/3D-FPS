# 树篱迷宫构装体（提灯畸偶 / 持烛魔偶）、感染者（原胖子僵尸）动作升级与毒液僵尸退役收尾发布（`2026-12-16`）

## 1. 本次交付范围

1. **提灯畸偶（`ALanternHuskMonster` + `ALanternHuskArcaneOrb` + `ULanternHuskClothingAsset`）**：
   - 完整 C++ 类实现（`Source/FPSGAME/Monsters/LanternHuskMonster.{h,cpp}`、`LanternHuskArcaneOrb.{h,cpp}`、`LanternHuskClothingAsset.h`、`LanternHuskClothAuthoring.cpp`），接入 `IMonsterAIContract`、`UMonsterCombatComponent`、`UHumanoidRagdollBudget` 与树篱迷宫 Lv5 数值面板。
   - V3.7b 破布五瓣裙 + 方案 A 低抖动 Chaos Cloth、解剖铰链左斧挥砍（`step7d`）、右钩横劈、头部蓝球减速（`Unitless k=7.0` 紧缩衰减点光）与 18 刚体/17 关节 `PA_LanternHusk` 方案 C V2 衰减 SLERP 布娃娃。
   - 矿工标准攻距 + `AFPSIceWall` / `AVillageDefenseSection` 主动破障判定与联机 P0 加固（`SyncAttackCueFromRep` 幂等汇合、本地视点滞回 `2600/3200 cm`、专服零视觉加载、`13.3 Hz` 脏检查 MID/光源）。
2. **持烛魔偶（`ACandleHuskMonster`）**：
   - 继承 `ALanternHuskMonster`（`Source/FPSGAME/Monsters/CandleHuskMonster.{h,cpp}`），装配 180 cm 长柄 5 烛大烛台（`NS_CandleHusk_Flame` 克隆 `NS_TorchFlame` + `SetUsingAbsoluteRotation(true)` 零倒挂），支持旋转胸框清障、二连加速突刺（`1.75 s`）、全幅加速横扫（`1.15 s`）、5 段冲刺戳刺击退（`510 cm/s`）、奥术球与专属 60fps 死亡动画 + 掉落烛台（`bAffectDistanceFieldLighting=false`、`CullDistance=4800`）。
   - V3.5 全套 8 组动画采用母版 `.blend` 原生第 0 帧锚点（`idle0_native_anchor.json`）+ 评估网格逐脚解析 2-Bone IK 落地校准（`bothHeelAir_gt1cm = 0/465`），对齐 `MonsterCombatTuning::LongMeleeRange` 表面攻距与冰墙/城防破障，晚进死态火苗守卫与专服零尸体/武器加载。
3. **感染者（原胖子僵尸 `AFatZombie`）升级**：
   - 移速 `+20%`（`65 → 78 cm/s`）、更名为「感染者」、新增 3 款 Colab HY-Motion 1.0 笨重移动变体（`A_FatZombie_Walk / Walk_B / Walk_C`）权威复制随机轮播与全状态衔接贴地校准。
4. **毒液僵尸（`ASpitterZombie`）整怪退役删除**：
   - 按用户指令删除 `SpitterZombie.{h,cpp}`、`SpitterZombieNetwork.cpp`、`SpitterPhysics.cpp` 及注册/配置/数据表残留（`MonsterCoreStats`、`MonsterToughnessProfiles`、`MonsterTraits`、`MonsterCombatComponent`、`MonsterIdleBreathingMeshComponent`、`DevelopmentSpawnComponent`、3 个 HitVolume 命令列、`DefaultGame.ini`、`RequiredRuntimePackages.txt`、`monster-toughness.json`）。
5. **数值审计表同步**：
   - 同步 `F:/FPSGAMEData/ArtProduction/StorageLayout/HillsWildernessAudit20261213/矿洞怪物数值审计表_20261213.xlsx`（`08 树篱迷宫怪物全量总表` 10 怪 5N/2E/3L + `07 全游戏怪物数值总表` 47 怪，`0 #REF!`）。
6. **工程 SKILL 沉淀**：
   - [树篱迷宫构装体、长柄动力学与方案 C 布娃娃规范](../../../skills/ue5-monster-workflow/references/husk-constructs-polearm-ragdoll-and-icewall.md)（索引自 [ue5-monster-workflow](../../../skills/ue5-monster-workflow/SKILL.md)）
   - [Blender 5.1 FBX 首帧绑定姿陷阱、解剖铰链臂 IK、评估网格逐脚接地与重击曲线](../../../skills/_shared/ue5-motion-workflow/references/ue5-motion-polish-and-import.md)（新增第 9 节）
   - [怪物父子类同包 OnRep 幂等汇合、晚进死态视觉守卫、本地视点相机回退与专服尸体零加载铁律](../../../skills/ue5-multiplayer-netcode/SKILL.md)（新增第 43 条）

## 2. 本机已验证但暂留宿主延迟合入的跨会话文件

以下 2 处本机已接入并随 `FPSGAMEEditor Win64 Development` 编译通过的挂钩文件依赖其他尚未发布至 `origin/main` 的并行会话怪物类（如 `MimicSpriteBoss`、`ChestSerpentElite`、`RootseerLordMonster`），本次发布不随 `origin/main` 推送，保留在本地工作树待对应并行会话合并后统一同步：

- `Source/FPSGAME/Monsters/MonsterPreloadRegistry.cpp`（本地已登记 `ALanternHuskMonster`、`ACandleHuskMonster`、`AFatZombie` 异步预载路径）
- `Source/FPSGAME/Monsters/MineMonsterDeathAuditCommandlet.cpp`（本地死亡布娃娃审计命令列包含 `LanternHusk`、`CandleHusk`）

## 3. 冗余 / QA / 废案归档与 SHA-256 核验

- 归档汇总：[cleanup-summary.json](cleanup-summary.json)
- 全量逐文件 SHA-256 清单（置于回收站外部）：`F:/FPSGAMEData/ArtProduction/StorageLayout/HedgeMazeMonstersCloseout20261216/cleanup-manifest.json`
- 共迁移 **562 项 / 864.63 MB**（D 盘 `38 项 / 0.91 MB` → `D:/FPS3D/FPSGAME/trash/HedgeMazeMonstersCloseout20261216/`；F 盘 `524 项 / 863.71 MB` → `F:/FPSGAMEData/trash/HedgeMazeMonstersCloseout20261216/`），包含 QA 审查图/GIF（235 项）、FBX `.fbm` 自动解包缓存（159 项）、未选中动作候选（48 项）、过期中间产物与旧备份（46 项）、一次性诊断/旧版脚本（35 项）、UE 日志（20 项）、`.blend1` 自动保存（8 项）、已撤回的 `WitchRebuilt\Rebuild20261214` 废案（8 项）与 `__pycache__`（3 项）；**`sha256_mismatches = 0`**，同步清理 48 个空目录。
- 全部活跃母版 `.blend`、活跃 `.fbx`、选中原始 `.npz`/`.bvh`、活跃贴图（含 `V1_WitchRobeBase/Textures` 与 `SM_LanternHusk_PruningHook.fbx`）、`candle_sockets.json`、`idle0_native_anchor.json`、活跃 Excel 审计表、`BrambleEldritch` 概念参考图及 26 份可复用制作/导入脚本均完整保留。

## 4. 验证状态

- `FPSGAMEEditor Win64 Development` 增量编译与链接：通过（`BUILD_EXIT=0`，`UnrealEditor-FPSGAME.dll` 最新时间戳 `2026-12-16 13:14:35`）
- UE 5.8 `-NullRHI` 资产体检（`closeout_asset_audit_20261216.json`）：通过（`spitter_leftovers=[]`、29 张新建贴图 100% Streamable & 正确压缩、Nanite/LOD 达标）
- 实机运行验证：`runtime_tested = false`（按工程规范未在后台自动启动编辑器/PIE）
