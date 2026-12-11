# 首领「侵蚀魔法师·Павел」、通用金色事件「诡异之镜 / 镜像幻影首领」、龙息 R8.5 防黑屏与收尾归档（`ScorchedFireMageAndMirrorCloseout20261211`）

本批公开 2026-12-10 至 2026-12-11 完成的四大核心交付、联机/性能/Nanite 收尾审计、3 处领域 SKILL 沉淀与 59 份 / 21.17 MB SHA-256 退役清理（严格遵循 `WORKFLOW.md §8`，仅包含本段工作范围，完全隔离并行会话未发布改动）：

1. **首领「侵蚀魔法师·Павел（`AScorchedFireMage` / `SK_ScorchedFireMage_Head`）」完整交付与收尾加固**
   - **头模 V5 减面 + 3D 空间掩码幽蓝微光**：LOD0 由 `110,206 → 65,340` 面（`-40.7%`，4 级 LOD `65k/31k/14k/6.5k`，品红背光 `holes=0`）；基于 3D 顶点坐标掩码提取 2K 流式 `T_ScorchedFireMage_Head_Emissive`（`never_stream=False`），在 `M_ScorchedFireMage_Head` 内仅照亮左脸焦黑裂隙与左瞳（`EyeAdaptationInverse ∈ [0.32, 2.15]`）。
   - **外观与魔晶护盾**：`1.25×` Jason 男体 + 观星秘学者 4 件套 + 5 槽火焰学徒法杖（`magma_core / heat_crown / crit_rune / flame_pendant / chain_mana`）+ 侵蚀骑士同款 `840` 魔晶护盾（HUD 护盾条、脱伤回盾、破盾 360° 爆发与 3D 音频衰减）。
   - **全 6 技能提前量 + 魔晶锥音效全复用**：禁用龙息，保留火球（`3s`）/ 陨星（`12s`）/ 火龙卷（`15s`，含 `AFPSFireTornado` 怪物敌我识别）/ 烈焰护甲 / 魔晶锥领域（`45s`，`MulticastCrystalDomainCue` 复用 `S_Anna_CrystalVolleyCast` + `ATT_Anna_CrystalSpell_3D` + `S_CrystalResearcher_ResonancePulse`，并在 `AConstructGlacialDomainAttack` 叠播预载 `S_IceImpact`）/ 近身左手重拳（`6.5s`，50/50 随机抽播 Colab `#1` 与 `#4`，物理伤 + `5 m` 击退 + `1.5 s` 眩晕）。
   - **V3 零反折肘 + 19 骨拳击握拳 + 76 丝 1 Draw Call 蓝线 VFX**：移除与躯干扭转冲突的世界空间极向量钳位，改用 Colab 原生肘极向量 + 纯 1-DOF 单轴肘铰链（全帧 `min_elbow_hinge_z = +0.219 / +0.218`，0 反折）+ 右乘本地 `upperarm_twist_01(-66%)/02(-33%)` 与 V9 `lowerarm_twist_01(100%)/02(50%)`；左手 19 骨按 `A_Jason_SwordGrip` 原生 `-Z` 屈曲收拳、掌骨收杯并锁扣拇指；左拳汇聚蓝线 V2 为 76 条视角圆柱菲涅尔细丝（1 Draw Call `ISM`，`SM_Pavel_EnergyLine` 64t Non-Nanite，`Cull=5500 / BoundsScale=3.5`，客机补 `Motion.Started` 丢包/晚进自动续播兜底，专用服零开销）。
   - **Lv.8 Boss 阶级与收尾联机/性能加固**：`EMonsterRank::Boss`、`BossLevel=8`、`Toughness=1000`、`MonsterCoreStats` 显式 CDO 分支、`MonsterAIController` 360° `OmniSight`、多人地面/视线射线改为 `ECC_WorldStatic` 防队友截断、控制台刷怪补 `HasAuthority()` 守卫、头模/法杖/客机主体全补 RT/DF/Decal/Cull/URO 隔离。
2. **通用金色事件「诡异之镜（`eerieMirror`）」+「镜像幻影首领（`AMirrorPhantomBoss`）」+ 零重复事件路由**
   - 独立 `UEerieMirrorReflectionComponent` 160×256 RT 分级降频实时剪影反射（12 Hz / 2.8 Hz / 1.3 Hz + 15 s 空闲释放 RT + `IsLocalController()` + 专用服零创建）；雕花镜框 `SM_DungeonEvent_EerieMirror_Frame`（`80,908` 面）无损 Nanite ON（`used_with_nanite=True`、`CTF_USE_DEFAULT`），镜面玻璃（`270 / 504` 面）保持 Non-Nanite 并全关 RT/DF/阴影。
   - `AMirrorPhantomBoss` 1:1 复刻触发玩家体型/脸部/套装/双武器栏/已学技能（`3×` 生命 + Boss 韧性，独立调试兜底改为 `GetPlayerControllerIterator()` 兼容专服）；`DungeonEventPoolRouter` 升级绑定优先 Kuhn 最大匹配 + 全局 `UsedEventIds` 零重复。
3. **龙息 R8.5 敌方防黑屏修复**
   - `Tools/Skills/fix_dragon_breath_camera_blackout_r85.py` 对 `/Game/Skills/DragonBreath20261013/VolumeV8/M_DragonVolumeFlame_R2` 施加四道防护（`EyeAdaptationInverse ∈ [0.22, 2.80]` + 近镜头 `35–185 cm` 自发光渐隐 + HDR 软肩 `14.0` + `30–145 cm` 消光衰减）。
4. **SKILL 沉淀与 SHA-256 退役清理**
   - 沉淀 3 处领域 SKILL：`skills/_shared/ue5-motion-workflow/references/ue5-motion-polish-and-import.md`（§8 MetaHuman 零反折肘与 `-Z` 拳击握拳）、`skills/_shared/ue5-monster-workflow/references/monster-ai.md`（3D 掩码微光/龙息 R8.5/1-DC ISM VFX 丢包兜底/多人 `ECC_WorldStatic`）、`skills/ue5-world-interaction/references/dungeon-random-event-pipeline.md`（§7 Kuhn 零重复事件路由/实景剪影镜面/矿洞 R12 多首领池）。
   - `cleanup-summary.json` 记录本轮同盘移入 `trash/ScorchedFireMageAndMirrorCloseout20261211/`（D 盘 `13` 份，F 盘 `46` 份，共 **59 份 / 21.17 MB**，`sha256_mismatches=0`，清理 `4` 个空目录）。

> **集成与发布边界说明（遵循 `WORKFLOW.md §8`）**：本批独立核心源码（`ScorchedFireMage`、`MirrorPhantomBoss`、`EerieMirrorReflection`、`MagicCrystalConstructAttacks`、`DungeonEventPoolRouter`、`UnknownHumanoid` 虚钩子与动画路由、`FPSFireTornado`、`MonsterDamageBalance`、`MonsterCoreStats`、`MonsterAIController`、`MonsterCombatComponent`、`MonsterToughnessProfiles`、`DevelopmentSpawnComponent`、`HolyLightTargets`、`monster-toughness.json`、`DefaultGame.ini`、全部作者工具与 SKILL）已精确合入 `origin/main` 保持远端编译完整；涉及本机叠合未发布矿洞事件/隐藏首领的共享总线文件（`MineCavernProgressionSubsystem` R12 双首领池、`DungeonRandomEventNode`、`MineCavernDungeonGenerator`、`MonsterPreloadRegistry`）保留于本机已编译集成工作树（前序完整编链 `2026-12-11 21:53:13` `BUILD_EXIT=0`；本次收尾 P0 加固全部 10 份本轮源码 0 错误编译通过，仅最终 `Link` 受并行会话在编文件 `MimicCallerEncounter.cpp` 暂缓；`runtime_tested=false`）。

---

## 本机二进制资产与恢复边界（不随公开源码推送）

- 正式 UE 5.8 包保留于 F 盘 `Content`（`DefaultGame.ini` 常驻 Cook）：
  - `/Game/Monsters/ScorchedFireMage/`（13 包：`SK_ScorchedFireMage_Head` 4 LOD、`T_ScorchedFireMage_Head_{BC,N,ORM,Emissive}`、`M_ScorchedFireMage_Head`、`SM_Pavel_EnergyLine` 64t、`M_Pavel_LeftPunchLine`、`A_Pavel_{CastGather,CastRelease,LeftPunch,LeftPunch_Charge}`）
  - `/Game/Dungeons/UniversalEvents/EerieMirror/`（`SM_DungeonEvent_EerieMirror_Frame` Nanite ON、`Glass` / `GlassShattered` Non-Nanite、2K PBR 与材质）
  - `/Game/Skills/DragonBreath20261013/VolumeV8/M_DragonVolumeFlame_R2`
- 可编辑源资产（Blender 母版、选定 Colab `#1/#4` `.npz/.bvh` 与溯源、2K 贴图、导入回执）完整保留于 `F:/FPSGAMEData/ArtProduction/SourceAssets/`。
- 逐文件 SHA-256 退役清理清单位于 `F:/FPSGAMEData/ArtProduction/StorageLayout/ScorchedFireMageAndMirrorCloseout20261211/cleanup-manifest.json`；NAS 版本待备份。
