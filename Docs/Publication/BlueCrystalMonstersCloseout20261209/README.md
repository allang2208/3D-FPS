# 蓝晶系怪物扩展（矿石蜘蛛 / 蓝晶研究员 / 首领级 Boss 侵蚀骑士·Анна 与断手）、玩家苍穹重铠 V26 精简布料与全游防卡死 AI 收尾发布归档（`BlueCrystalMonstersCloseout20261209`）

本批公开 2026-12-07 至 2026-12-09 完成的蓝晶系三款怪物全链路制作、联机/性能收尾加固、玩家苍穹重铠 V26 精简裙摆升级、通用怪物防卡死与死亡防崩 AI 升级（仅限本轮范围，已剥离仓内并行未发布功能）：

1. **矿洞蓝晶矿石蜘蛛（`ABlueCrystalOreSpider` / `ABlueCrystalShardProjectile`）**
   - 投掷命中音效升级为沉重撞击 + 水晶爆裂分层音效，叠加复用研究员碎片与粒子特效；
   - V12 真蜘蛛 8 肢 3-DOF 关节与蒙皮权重全修复（`fix_ore_spider_limbs_v12.py`），交替步态足端平贴地面零翻转/侧倾，全 3 级 LOD 与提前量判定接入。
2. **蓝晶受控研究员（`ABlueCrystalResearcher` / `ABlueCrystalResearcherAttacks`）**
   - V11–V12 移动与全状态机平滑衔接重构：修复 `retarget_researcher_colab_anims.py` 先周期平滑后去趋势导致的 `97.8 cm` 步态倒弹锯齿并重导 `1.500s` 原地 `A_CrystalResearcher_Walk`（PIE 实测前向摆幅 `5.93 cm`、最大单帧步进 `0.65 cm`）；
   - C++ 标定 `AnimationWalkSpeed=119 cm/s`、改用真实水平位移 `Min(Vel2D, Disp2D*1.15)` 驱动、独立 `ResearcherLowSpeedSec`（防基类 `AMinerZombie::Tick` 每帧清零）、静止 Chase 切 `IdleClip`、`540°/s` 转向 + `640°/s` 急转校准及 `Attack/Stagger→Recovery→Idle/Walk` 无缝过渡，叠加 3 级 LOD 道具、提前量与专用服裁剪。
3. **首领级 Boss「侵蚀骑士·Анна（`ABlueCrystalKnight`）」与二阶段召唤体「被侵蚀的左手（`ABlueCrystalSeveredHand`）」+ 怪物护盾条 UI + 无上限魔力易伤**
   - 基于女性苍穹秘典重铠（`ArcaneTemplarSet20261202 / Kaitlin`）与 6 改高地双手剑 1:1 构建，1.40× 体型缩放同步碰撞/攻击距离与移速；
   - 6 技能闭环：单段普攻、Colab V2 `#1` 60fps 裁决重击（步行蓄力 + 1.5× 长距突刺 + 裁决金色特效）、头顶皇冠魔晶锥齐射（含自定义施法音效）、840 魔晶护盾（新增怪物目标栏青蓝过量护盾条 UI，破盾 360° 魔法爆发 + 5s 减速）、455 cm 双层金色大旋风（2s 1P/3P 击倒击退）、50% 血二阶段插剑入地→整条左臂连根剥离→拔臂抛向空中→拔剑起身（全程 90% 减伤 + 全状态免疫）并召唤浮空「被侵蚀的左手」挥拳叠加无上限 5s 魔力易伤（`AddMagicVulnerabilityUncapped`）；
   - V6–V7 专项精修：整条左臂从肩窝完整分离零残留；修复左臂遮罩误切 `2,541` 面左裙摆缺陷并绑定 `578p` V8Final 精简 Chaos Cloth（允许穿水晶、零大腿穿模、专用服含 PIE 多进程全跳过、`1800/2200 cm` 滞回、死后即时归零并释放 `ForcedLOD=0`）；断手导航胶囊缩至 `20×20 cm` 忽略 `ECC_Visibility` 并烘焙 `7` 体贴合解剖 PhysicsAsset（`CTF_UseSimpleAsComplex` + `CreatePhysicsMeshes()`，PIE 8 射线实测 `3/3` 本体命中 + `5/5` 空气未命中，死后三路径同步关网格碰撞）；仅接 F6 与图鉴，不入地牢随机池。
4. **全游怪物 P0 死亡防闪退与防卡墙 AI 升级**
   - `AMonsterAIController` 新增 `BTExecutionDepth` + `RequestStopLogicSafe` 与 `FScopedMonsterBTExecution` RAII 守卫，彻底根治死亡在 BT 执行栈内重入 `StopLogic` 引发 `UBTCompositeNode::OnNodeRestart` `0/0` 越界闪退（保护全游 25+ 怪物）；
   - 引入共享 `MonsterContextSteering`（2D/3D 多向避障记忆）与 `MonsterSpellAim` 目标提前量预测。
5. **玩家「苍穹秘典重铠（`ArcaneTemplarSet20261202`）」V26 精简 Chaos Cloth 裙摆同步升级**
   - 4 件胸铠 `SK_AT_Cuirass_{Jason,Kaitlin}_{world,owner}` 同步升级至 `578p / Subdiv=2 / Iter=6 / SelfColl=OFF`（`flipNrm=0`、性能 ~6× 提升、`0.000 cm` 钢甲零改动）与双股椭圆内切大腿/跨膝碰撞胶囊，D3D12 6 联实拍零大腿/膝/臀穿模。
6. **SKILL 沉淀与 SHA-256 退役清理**
   - 沉淀高价值经验至 `skills/_shared/ue5-monster-workflow/references/{monster-ai.md,model-hit-volumes.md}`、`skills/_shared/ue5-motion-workflow/references/ue5-motion-polish-and-import.md` 与 `skills/ue5-clothing-workflow/references/heavy-armor-cloth-visor-and-icons.md`；
   - `cleanup-summary.json` 记录本轮同盘移入 `trash/BlueCrystalMonstersCloseout20261209/`（D 盘 `86` 份 / `13.40 MB`）与 `F:/FPSGAMEData/trash/BlueCrystalMonstersCloseout20261209/`（F 盘 `1,362` 份 / `736.51 MB`）共 **1,448 份 / 749.91 MB** 冗余日志、QA 截图、GIF、预览页与退役脚本（`sha256_mismatches=0`，已清 `89` 个空目录）。

> **构建与验证状态**：`FPSGAMEEditor Win64 Development` 编链落盘 `UnrealEditor-FPSGAME.dll`（`2026-12-09 22:11:49`，`74,541,056 B`，`STALE=0`）；全套无头资产审计、D3D12 实拍验收与用户实机测试均已通过。

---

## 本机资产与恢复边界（不随公开源码推送）

- 正式 UE 二进制资产遵循 `Docs/AssetSetup.md` 与 `WORKFLOW.md §5` 保留于本机 F 盘 `Content`：
  - `/Game/Monsters/MineZombies/BlueCrystalKnight/`（含 `SK_BlueCrystalKnight`、`PA_BlueCrystalKnight`、动作、材质、音效、`SeveredHand/`）
  - `/Game/Monsters/MineZombies/BlueCrystalResearcher/`（含 `SK_BlueCrystalResearcher`、42 体 PA、V12 `A_CrystalResearcher_Walk` 等动作与音效）
  - `/Game/Monsters/MineZombies/BlueCrystalOreSpider/`（含 V12 `SK_BlueCrystalOreSpider`、PA、动作与音效）
  - `/Game/Characters/ModularOutfit20260924/ArcaneTemplarSet20261202/Cuirass/Wear/{Jason,Kaitlin}/SK_AT_Cuirass_*`（V26 578p Chaos Cloth）
- 全量 Blender 母版、贴图、48kHz 母带 WAV、Colab 选定 BVH/NPZ/60fps JSON、碰撞配方 JSON 与导入回执完整保留于本机 `F:/FPSGAMEData/ArtProduction/` 与 `D:/FPS3D/FPSGAME/SourceAssets/`。
- 逐文件 SHA-256 退役归档清单与审计回执保留于本机 `F:/FPSGAMEData/ArtProduction/StorageLayout/BlueCrystalMonstersCloseout20261209/`；NAS 版本待备份。
