# 千唇聆渊者（`ASteleCantorLord`）× 低语界碑四象限 3D 体积雾 × Powered Ragdoll V3 全推广 × 森林狼/锁链观者精修收尾发布记录（2026-12-24）

本批为 2026-12-22 至 2026-12-24 期间 **千唇聆渊者（`ASteleCantorLord`）原创领主全流程制作与接入、低语界碑花园（T5）四象限可攻击石柱与方案 A 纯 3D 贴地体积雾联动、Powered Ragdoll V3 衰减肌张力布娃娃全游推广与五层防沉地加固、溺亡修女客机衣料/布娃娃修复、森林狼 60 fps 战斗/飞扑精修、锁链观者激光右脚接地校准及收尾 3 批 P0 联机/专服/性能加固** 的正式发布记录。严格遵循 `FPSGAME/WORKFLOW.md §4.1 / §7 / §8` 执行同盘可逆归档、SKILL 知识沉淀与基于 `origin/main`（`6652b622c`）的干净隔离索引精准推送，不夹带任何并行会话未推送改动，也不向公开 Git 仓库提交任何 UE `.uasset`、Blender/FBX 模型、二进制缓存、音频或审片媒体。

## 1. 本批 6 大核心交付

1. **千唇聆渊者（`ASteleCantorLord`，`/Game/Monsters/SteleCantor/`，26 `.uasset`）**：
   - 真中轴裂颅 64 骨 3-LOD Non-Nanite 模型（`243,461 / 128,999 / 64,499` tris + 4K PBR `M_SteleCantor` + 19 体/18 约束 `SK_SteleCantor_PhysicsAsset`）；
   - 16 条 60 fps 零跳变动作（默认 `0%` 闭合人脸、非人体扭曲起身、左右二连横扫、V4 零跳变投技飞扑/压制/后撤步、V2 零跳变广域裂颅喷射、精修死亡 V2）；
   - 原生 60 Hz 恒定拓扑 `DA_SC_AbyssFlow`（`43.29 MB`，`UDNWaterSurface::CustomSampleRateHz=60`，`frozen_A_eq_B=0`，真实速度拉丝与比尔-朗伯红黑光学吸收 `M_SC_AbyssFluid`，1P 压制 `36 cm` C1 镜头安全球）；
   - 完整接入 `IMonsterAIContract`、`UEntityContactSubsystem` 2 珠不可移动包络 + 客户端独占 `HeadCamShield/TorsoCamShield`、`MonsterCoreStats / MonsterTraits / MonsterToughnessProfiles / ColdSteelSkillCombat / DevelopmentSpawnComponent`。
2. **T5 低语界碑花园四象限可攻击石柱与纯 3D 贴地体积雾（`AHedgeWhisperStele`、`M_WhisperQuadrantVolumeFog`）**：
   - 将 T5（`2560×2560 cm`）严格等分为 4 块 `1280×1280 cm` 象限，四座石柱默认缓慢旋转并独立随机出绿/猩红/紫渊雾色（防全同色，Boss 击破后仍保持全效互动与下沉回血随机变色重出）；
   - `M_WhisperQuadrantVolumeFog`（`MD_Volume`，复用丘陵既有 3D Perlin-Worley + CurlNoise 贴图 **`+0 MB VRAM`**）采用局部坐标抗远距畸变、内侧衔接边 `+220 cm` 单位分解互侵（零空隙无亮脊，外沿收在花坛内侧）、起伏云顶（`-20..+170 cm`）与密度锁定自发光；
   - `ShaftCollision` 采用 `ECC_Pawn` 胶囊并同步打通 `MeleeSmallTargetQuery / RuneSwordHitQuery / WarhammerShockwave / OffhandShieldSlam / MagicOcclusion / ColdSteelHUDNavigation / ColdSteelDamageNumberSubsystem / FPSGAMECharacterCombatFeedback` 非 `APawn` 近战/武技受击与顶条显示。
3. **Powered Ragdoll V3 全游推广与五层死亡防沉地加固（`UMonsterCorpseRagdollComponent` / `MonsterRagdollPhysics` / `HedgeMazeDungeonGenerator`）**：
   - 全游关节骨骼体统一升级为 Powered Ragdoll V3（活体死亡动画 44% SLERP 接管 + 受击区创伤 + 触地 2.4× 加速松弛，保留无骨/软体怪 XPBD）；
   - 修复 `ADrownedNunLord` 客机死亡布料尖刺与 `OnRep_Motion` 220 ms 剥离碰撞问题；
   - 补齐 `MonsterRagdollPhysics::TraceBlockingFloor()`（过滤地牢全局 `QueryOnly` 后处理体积）、花坛下隐形 `BlockAll` 40 cm 底板 `HISM_GardenSoilSubSlab` 与 `EnforceFloorAntiTunnelGuard`。
4. **森林狼（`AForestWolfMonster` / `AWolfMonster` / `QuadrupedAnimationTemplate`）60 fps 战斗与飞扑精修**：
   - 撕咬/连击实步防滑步、大张颌骨、攻击间隔拉长（频率 `-40%`）、移速 `+25%` 配套 Run V9 与 1P 预判张嘴飞扑 V4、全 60 fps 丝滑化及 `M14SoftBodyDeath` 初始防穿地兜底。
5. **锁链观者（`AChainWatcherMonster` / `MonsterSurfaceGroundingNode`）激光右脚精准接地**：
   - 重校准 `A_ChainWatcher_AttackEyeBeam` 及 `MonsterSurfaceGroundingNode` 足底脚跟/前掌精确锚点，消除右脚悬空。
6. **收尾 3 批 P0 联机/专服/性能加固**：
   - `FSteleCantorMotion::FlightSeconds` 复制同步远端飞扑弧长、晚进 `Age >= Length` 已死尸态直落终帧、三重专服（含 PIE DS）短路、`SK_SteleCantor` URO；
   - `AHedgeWhisperStele` 晚进零时间戳/静音防抖、专服稳态 `0.00 ms` 休眠 `UpdateServerTickPolicy()`、客户端 RenderThread 脏缓存（省约 480 次/秒冗余刷脏）、`MistBeaconLight` 零体积散射与 `5200 cm` 剔除；
   - `DevelopmentSpawnComponent::OnRegister` 补旧档 F6 `SteleCantor` 迁移。

## 2. 验证状态

- **已验证（离线编译与 UE 5.8 无头实测）**：
  - `FPSGAMEEditor Win64 Development` 编链通过：**`BUILD_EXIT=0 / OUR_STALE=0`**（`Binaries/Win64/UnrealEditor-FPSGAME.dll` `2026-12-24 20:53:16`，`93,403,648 B`）。
  - `-NullRHI -run=MineMonsterDeathAudit -SteleCantorOnly` 通过：**`AUDIT_EXIT=0`（6/6 PASS，`0 error(s)`）**（覆盖石板爆头、花坛隐形底板、客机 220 ms `OnRep_Motion` 洪峰、280 cm 空中飞扑击杀与真 T5 树篱迷宫石板/花坛边缘）。
  - UE 5.8 `-NullRHI` 资产冷启回读与 `check_monster_core_stats.py`（涉及类 0 问题）通过；前期 D3D12 离屏实拍（千唇聆渊者、四象限 3D 体积雾、死亡防沉、锁链观者激光接地）均 `errors=0`。
- **未验证范围**：`runtime_tested=false`（本轮收尾与发布未启动交互式 UE Editor、PIE、真实双人联机或实机 GPU 采样）。

## 3. SKILL 知识沉淀

- 新增 [Powered Ragdoll V3 防沉地体系、60 Hz DNW2 流体招式与四象限 3D 体积雾规范](../../../skills/ue5-monster-workflow/references/powered-ragdoll-v3-and-stelecantor-patterns.md)
- 更新 `skills/ue5-monster-workflow/SKILL.md`、`skills/ue5-fluid-vfx-workflow/SKILL.md`、`skills/ue5-multiplayer-netcode/SKILL.md`（新增第 50 条铁律）
- 更新 `skills/_shared/fpsgame-task-closeout-audit/references/closeout-audit-checklist.md`

## 4. 同盘可逆清退归档（`SteleCantorAndHedgeMazeMonstersCloseout_20261224`）

- 仅将本对话产生的 4 组 `Work/` 过程帧缓存、15 组 `ArtReviews/` 审片截图/GIF/概念验证图、19 份已取代早期原型迭代（`SteleCantor` V1–V3 绑骨、20 Hz 流体前体、8 条原型 FBX）、5 份 `.blend1` 自动备份、5 份一次性导入/审计日志、22 份一次性探针/QA/GIF 打包/已取代中间脚本及 23 份 `__pycache__` 同盘移入 `trash/`（**同盘移入不释放磁盘空间，`space_released_bytes=0`**）：
  - **D 盘** `D:/FPS3D/FPSGAME/trash/SteleCantorAndHedgeMazeMonstersCloseout_20261224/`：`988` 文件（`80.55 MiB`）
  - **F 盘** `F:/FPSGAMEData/trash/SteleCantorAndHedgeMazeMonstersCloseout_20261224/`：`227` 文件（`380.12 MiB`）
  - **合计**：`1,215` 文件（`483,052,670 B` / `460.67 MiB`），`skipped_count=0`，逐文件移动前后 SHA-256 100% 一致。
- 全部终稿母本（`SK_SteleCantor_Rig_V4_Fissure.blend`、`SK_SteleCantor_Anims_V1.blend`、`SK_SteleCantor.fbx`、16 条正式动画 FBX、60 Hz `SC_AbyssFlow_DNW2.bin` + `.ush`、4K PBR 原图、MotionBricks 源 BVH/NPZ、最终 JSON 回执与 `ChainWatcher/Backup_BeforeFix/`）均原位保留。
- 仓库侧摘要：[retired-summary.json](retired-summary.json)；完整逐文件 SHA-256 恢复清单（位于 `trash/` 外）：`F:/FPSGAMEData/ArtProduction/SteleCantorAndHedgeMazeMonstersCloseout_20261224/retired.json`。

## 5. 本机留存二进制与并行会话隔离边界

- UE 正式资产包（`/Game/Monsters/SteleCantor/` 26 `.uasset`、`/Game/Dungeons/HedgeMaze/WhisperGardenR3/M_WhisperQuadrantVolumeFog`、更新后的 `/Game/Monsters/{ForestWolf,ChainWatcher}/Animations/`）与 F 盘可编辑母本均仅留存本机 D/F 盘（NAS 待备份），不提交至公开 Git 仓库。
- 本次推送基于 `origin/main`（`6652b622c`）的干净隔离索引，精确提交本批 4 份纯新增 C++ 源码、35 份自包含源码与说明改动、19 份外科合并后的共享源码/配置/文档/SKILL、1 份新增 SKILL 契约、27 份精简 `Tools/` 生产脚本与本发布包（3 文件）；凡依赖尚未合入 `origin/main` 的并行会话拆档/符号的本地钩子均严格隔离不外泄，完整登记于 [Integration/order.json](Integration/order.json)。
