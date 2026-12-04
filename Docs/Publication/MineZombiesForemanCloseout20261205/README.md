# MineZombiesForemanCloseout20261205 收尾发布说明（2026-12-05）

## 1. 发布范围（仅源码、可复现 Python 制作/导入/验收脚本与技能/索引文档，零二进制资产）

- **矿工僵尸族三角色原生实现（`AMinerZombie`、`ALanternMinerZombie`、`AForemanZombie`）**：
  - `Source/FPSGAME/Monsters/MinerZombie.{h,cpp}`、`MinerZombiePhysics.cpp`、`LanternMinerZombie.{h,cpp}`、`LanternMinerProjectile.{h,cpp}`：矿工（Lv4，头盔一次性防爆头掉帽、十字镐/大锤近战）、提灯矿工（Lv6，火灯抛射与地面燃烧区 `ALanternBurnZone`）、反定格低速 Idle 过渡（`0.18 s`）、破土爬出联机时钟复制（`EmergeStartServerTime` + `bCombatClock=true` 晚加入精准定位中段帧）、`NM_DedicatedServer` 跳过尸体武器 Chaos 掉落与懒缓存 `USoundAttenuation`。
  - `Source/FPSGAME/Monsters/ForemanZombie.{h,cpp}`、`ForemanZombiePhysics.cpp`、`ForemanWhipAnimInstance.{h,cpp}`：僵尸工头（Lv8 领主，230 cm，彻底剔除旧矿洞绑定机制）、`2×` 挥鞭射程（`WhipEffectiveReachCM=760 cm`）、每 `45 s` 召唤小队（`1` 提灯矿工 + `4` 矿工从地底攀爬破土）、激励咆哮（`UCombatStatusFormula::GetOrAdd` 彻底修复未预挂组件静默失效）、R9 联机加固（`OnRep_ActionCue` 覆盖父类 `OnRep_State` 乱序竞态 + 跳过 `Serial==0` 回绕、`t=0.25 s` 同步锁定 `StrikeTarget`、移除废弃 `MulticastWhipCrackFX`、`BeginPlay` 晚加入死态盘落软鞭、移除废弃 `SK_ForemanWhip` 构造同步加载）。
- **7.6 m 程序化 Bishop 零扭曲拖地软鞭 + McMillen-Goriely 连续滚环物理（`R7 + R8 + R9`）**：
  - `Source/FPSGAME/Monsters/ForemanProceduralWhipComponent.{h,cpp}`：基于零插件依赖 `UDynamicMeshComponent` 的 64 质点世界空间 XPBD 软绳 + 144 环 × 12 边 Catmull-Rom 管状网格（Bishop 0° 零扭转平行传输标架，`R=2.15→0.32 cm`，旋转车削皮革/黄铜握柄，总长 `761.04 cm` 匹配 `760 cm` 攻击距离）；R8 等弧长 $C^1$ 连续滚环 + 临界阻尼 PD 弹簧加速度 + `55 ms` 相位超前（区分 `Whip` 过顶竖劈与 `Whip_B` 宽幅侧扫双平面，精准在 `t=0.45 s` 命中目标中心 `826.1 / 828.9 cm`）；行走各向异性库仑摩擦拖地（`66.1%` 触地）与死亡解除钉扎零拧结盘落；R9 分级距离 LOD（`>58 m` 或 `>12 m` 非攻离屏休眠、`26–58 m` `30 Hz / 3 子步`、待机静止 `>0.35 s` 停传 GPU、`SetCullDistance(6500)`、关光追）。
- **激励红白扩散波、全员脚底光环、HUD 状态栏与破土黑烟 VFX（`R5 + R7 + R9`）**：
  - `Source/FPSGAME/Monsters/ForemanSkillVFX.{h,cpp}`：工头水平扩散红白半透明圆环（`AForemanRallyWaveVFX`）、受激励怪物脚底持续向外扩散红白圆环（`UForemanInspireAuraComponent`，`ECC_Visibility` 接地兜底、`OpacityScale=0.68`）与破土涌动黑烟（`AForemanSummonSmokeVFX`，`30 Hz` 节流 + `>52 m` 停更，全 VFX 关闭 DF 与光追并设 `SetCullDistance`）。
  - `Source/FPSGAME/Combat/CombatStatusFormula.{h,cpp}` & `Source/FPSGAME/UI/ColdSteelHUDNavigation.cpp`：`AddInspire()` 写入 `"inspire"` 状态栏并当帧挂载 `UForemanInspireAuraComponent` + `ForceNetUpdate()`；`"inspire"` 置顶怪物顶部状态栏第 1 优先级；`TickComponent` 新增 `GActiveInspireAuraOwners` 非激励零扫描快路径。
- **三怪零卡顿三层防卡寻路与战斗接入**：
  - `Source/FPSGAME/Monsters/MonsterAIController.{h,cpp}`、`MonsterPursuitNavigation.cpp`、`MonsterBTNodes.cpp`、`MonsterWander.cpp`：新增 `NavigateMinerTo` 三层递进防卡寻路（完整 NavMesh → 部分/环形落点 → 可行走地面切向滑行直驱）、`0.55 s` 视线滞回与近身 360° 锁敌防丢靶；巡逻失败同步关闭 Walk 态防原地卡顿定格。
  - `Source/FPSGAME/Monsters/{MonsterCombatComponent,MonsterCoreStats,MonsterToughnessProfiles,MonsterSurfaceGroundingNode,HumanoidKnockdownComponent,SecurityHatComponent}.{h,cpp}`、`Source/FPSGAME/Skills/ColdSteelSkillCombat.cpp`、`Source/FPSGAME/Development/DevelopmentSpawnComponent.cpp`、`Config/DefaultGame.ini`：完整接入名称/生命/属性/韧性/接地 IK/头盔防爆头/击倒布娃娃/F6 刷怪与常驻 Cook（`/Game/Monsters/MineZombies`、`/Game/Monsters/ForemanZombie`）。
- **可复现 Python 制作/导入/验收脚本与源索引（零密钥、零二进制）**：
  - `Tools/Monsters/ForemanZombie/`（**15 份**现用脚本，含 R6 紧握左拳与无缝衔接 `author_foreman_r6_polish.py`、技能 VFX `author_foreman_skill_vfx_ue.py`、D3D12 R7/R8 回归验收脚本）
  - `Tools/Monsters/MineZombies/`（**13 份**现用脚本，含玩家 3P GASP 攀爬破土重定向 `retarget_emerge_from_player_climb.py`、V2 主模型/动作/导入与 V7 验收脚本）
  - `SourceAssets/ForemanZombie/README.md`、`SourceAssets/MineZombies/README.md`
- **技能与工程规范沉淀（SKILL）**：
  - `skills/ue5-monster-workflow/references/procedural-whip-and-mine-zombie-patterns.md` & `skills/ue5-monster-workflow/SKILL.md`（程序化长软鞭 Bishop 0° 扫掠与 McMillen-Goriely 滚环波、三怪三层防卡寻路、群体激励 `UCombatStatusFormula::GetOrAdd` 与状态栏接入）
  - `skills/_shared/ue5-motion-workflow/references/ue5-motion-polish-and-import.md`（§6：玩家 3P GASP 攀爬重定向、统一战斗起止姿消除衔接跳变、雕刻张开手型 MCP/PIP Z 轴收指握拳校准、禁止用 FBX 重导 Rest Pose 做姿态验收）
  - `skills/ue5-multiplayer-netcode/SKILL.md`（规则 26：怪物子类 `OnRep_ActionCue` 与父类 `OnRep_State` 乱序覆盖、锁靶写入复制结构体、破土晚加入 `EmergeStartServerTime` + `bCombatClock=true`、死态晚加入落盘与专服跳物理）
  - `skills/ue5-performance-packaging/references/fpsgame-performance-development.md`（第 13 条：程序化 `UDynamicMeshComponent` 分级距离/离屏/待机休眠 LOD、`USoundAttenuation` 懒缓存、`GActiveInspireAuraOwners` 零扫描快路径与 30 Hz 实例化烟雾节流）

## 2. 清理归档、内容依赖与并行隔离（不入公开 Git）

- **已归档冗余/一次性/检测截图/GIF/废案/自动备份文件**：**651 个文件（`1,314.95 MB`）** 已同盘迁移至 `trash/MineZombiesForemanCloseout20261205/`，逐文件 SHA-256 读回校验零误差（`sha256_mismatches=0`）；完整逐文件恢复清单保存在隔离目录外 `F:/FPSGAMEData/ArtProduction/Monsters/Closeout20261205/cleanup-manifest.json`，仓库摘要见同目录 [cleanup-summary.json](./cleanup-summary.json)：
  - `D:/FPS3D/FPSGAME/trash/MineZombiesForemanCloseout20261205/`：84 文件（`12.33 MB`），含 `Work/{ForemanFixR2,ForemanZombie20261204}` 一次性构建/导入/临时脚本与日志、19 份已退役旧轮次脚本（7 份 ForemanZombie + 12 份 MineZombies）及 `__pycache__`。
  - `F:/FPSGAMEData/trash/MineZombiesForemanCloseout20261205/`：567 文件（`1,302.63 MB`），含 `ArtReviews/{ForemanZombie,MineZombies}` 全量 406 份历史 D3D12 审核截图/8 帧轨迹图/验收日志、已退役的 `MeshyAnims`（`859 MB`）与 `ColabEmerge_20261204` 废案、旧版 `MinerZombie_Master.blend` / `SK_ForemanWhip_Master.blend` / 刚体鞭导出 FBX、全量 `.blend1` 自动备份、颈部融合前备份贴图 `*_preneckblend.png`、`Meshy*/Views/`、Colab 候选 `PREVIEW_*.gif`/`*_sheet.png`/`*_preview.html` 与历史中间重定向报告。
  - **完整保留边界**：`F:/FPSGAMEData/Content/Monsters/{MineZombies,ForemanZombie}/` 全量正式 `.uasset`、现用 Blender 母版（`SK_ForemanZombie_Master[_R2].blend`、`MinerZombie_Master_V2.blend`、`ForemanPropsAndCave_Master.blend`、`MineProps_Master.blend`）、最终 `Exports/`、音频 `Raw`/`Master*`/`provenance.json`、Colab `.npz`/`.bvh`/`provenance.json`、`PlayerClimbRef/` 及 28 份现用 Python 生产脚本完好保留。
- **本地二进制资产依赖（不入公开仓库）**：
  - `/Game/Monsters/MineZombies/`（`F:/FPSGAMEData/Content/Monsters/MineZombies/`）
  - `/Game/Monsters/ForemanZombie/`（`F:/FPSGAMEData/Content/Monsters/ForemanZombie/`）
- **与本地并行未推送会话的严格隔离**：
  - 本次发布通过基于 `origin/main` 的独立临时工作树精确重放矿工僵尸与僵尸工头全部自包含源码、脚本、SKILL 与索引；本地宿主工作区中由其他并行未推送会话引入的 `HillsNightRaid` 攻城接口（`VillageDefenseCombat::IsRaidTarget` / `LostRaidStructure`、`UHillsNightRaidSubsystem::AvailableSpawnSlots` / `TrackLordSummon`、`MonsterAIController::IsNightRaidAttackTarget` / `UVillageSiegeRoutes`）、`ShieldThrow` 复仇飞盾、`ProductionTool` 采集工具增强、`MineCavernDungeonGenerator` 与 `NewPlayerTutorial` 等改动均完整保留在本地宿主工作区且不夹带进本次 `origin/main` 提交，确保 `origin/main` 独立编译自洽。

## 3. 构建与测试状态

- **终版编链核验（本机完整宿主）**：`FPSGAMEEditor Win64 Development` 编链零错（`BUILD_EXIT=0`，`UnrealEditor-FPSGAME.dll` `2026-12-05 00:31:46`，`67,499,008 B`）。
- **UE 5.8 D3D12 无头回归**：R7 全量回归（`UE5_R7_REGRESSION_EXIT=0`，`buffed=3`、`has_inspire_hud_pill=true`、`has_foot_ring_aura=true`、`761.04 cm`、`66.1%` 拖地、`100%` 零压扁落盘）与 R8 双轨 8 帧轨迹回归（`UE5_R8_REGRESSION_EXIT=0`，`t=0.45 s` 命中 `826.1 / 828.9 cm`、`0 error(s)`）全部通过。
- **运行验收**：`runtime_tested=false`（遵循后台开发规则未主动启动交互式 UE/PIE；交由用户后续实机验收单机与联机表现）。
