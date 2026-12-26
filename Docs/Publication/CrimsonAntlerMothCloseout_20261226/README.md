# 赤角飞蛾 / 绯翼眠蛾（`CrimsonAntlerMoth`）全链路交付、收尾 5 项 P0 加固、双盘 SHA-256 归档与 SKILL 沉淀发布记录（2026-12-26）

本批为 2026-12-25 至 2026-12-26 **赤角飞蛾（`CrimsonAntlerMoth`）13 条 60 fps 动作、2 套 5 发射器 Niagara 特效、纯 C++ 玩法/原生动画/认可寻路/3 珠体积互斥/`MonsterSpellAim` 提前量与技能冷却闭环、收尾 5 项 P0 碰撞/专服/晚进/冰冻击杀/3-LOD 加固、双盘 SHA-256 可逆清退归档与 SKILL 沉淀**的正式发布记录。严格遵循 `FPSGAME/WORKFLOW.md §4.1 / §7 / §8` 基于 `origin/main`（`22f645a6b`）通过独立隔离索引精准发布，不夹带任何并行会话未提交内容，也不提交任何 UE `.uasset`、Blender/FBX/GLB 模型、贴图、音频或检测截图/GIF。

> 注：`HandBrain`（手脑）两款新攻击方式按用户指令暂停于设计方案阶段，未改动任何代码或资产，不在本批发布范围内。

## 1. 本批核心交付与收尾 5 项 P0 加固

1. **13 条 60 fps 动作与原生厘米 UE 5.8 导入工具链（`Tools/Monsters/CrimsonAntlerMoth/`）**：
   - 8 条基础状态动作（`Idle` / `FlyForward` / `Hit` / `Stun` / `Death` / `Knockdown`〔V3 五段有机胸腹贴地 `1.0 mm`〕 / `DownedLoop` / `KnockdownRecover`）与 5 条战斗动作（`Attack_Dive` / `Attack_WingGust` / `Skill_Lullaby` / `Attack_AntlerRam` / `Attack_MeleeSweep`），全量起止回归 `NEUTRAL`、拉伸 `>2.0× = 0`、`sub_err ≤ 0.80°`；
   - `step0_export_ue5_cm_fbx_blender.py` 内存换算 `1.0 cm` 导出（根治 Blender→UE5 `1/100` 缩骨，默认读取 F 盘唯一权威源）；`step1_import_moth_mesh_and_anims_ue5.py` 导入骨骼网格/2K BaseColor/2K BC5 Normal/1K ORM/`DA_Moth_LOD`/13 条 60 fps `AnimSequence`；`step2_author_moth_vfx_ue5.py` 生成 5 套 SM6 TSR 抗拖影材质（`+0.0 MB` 新增显存，复用 `T_VFX_Noise_01`）与 2 套 5 发射器 Niagara（`NS_Moth_WingGust` / `NS_Moth_Lullaby`，零阴影灯、`9500 cm` 距剔除）；`step4_run_moth_gameplay_audit.py` 与 `step5_closeout_polish_moth_ue5.py` 提供无头回归审计与碰撞/LOD/显存幂等加固入口。
2. **纯 C++ 玩法、原生动画、认可寻路、体积互斥与提前量接入**：
   - 新增 `Source/FPSGAME/Monsters/CrimsonAntlerMoth.{h,cpp}` 与 `Source/FPSGAME/Monsters/CrimsonAntlerMothAnimInstance.{h,cpp}`，完整接入 `IMonsterAIContract + UMonsterCharacterMovementComponent + UMonsterCombatComponent + AMonsterAIController (BT_Monster)` 四层防卡寻路与冰墙破障；
   - 精准合入 7 处工程唯一真源/配置：`EntityBodyContact.cpp`（3 珠胸翼包络 + 客户端独占 `HeadCamShield` + `TorsoCamShield`）、`MonsterCoreStats.cpp`（Lv6 精英、`AttrWeight=11.40`、`Caster`）、`MonsterTraits.cpp`（`Beast`）、`MonsterToughnessProfiles.cpp` + `Content/ColdSteelData/monster-toughness.json`（`crimson_antler_moth: 200/400/600`）、`ColdSteelSkillCombat.cpp`（头颅常驻弱点 + 催眠引导期胸口琥珀弱点暴击）、`DevelopmentSpawnComponent.cpp`（开发刷怪条目 `CrimsonAntlerMoth` / `赤角飞蛾（精英）`）及 `Config/DefaultGame.ini`（`+DirectoriesToAlwaysCook=(Path="/Game/Monsters/CrimsonAntlerMoth")`）；
   - 全 5 招数学零空挥校准与 `MonsterSpellAim`（墙体扫停、免疫跳帧）提前量 + 释放前公平锁定躲避窗，起手即扣 CD + 普攻全局间隔 `1.65 s` + 技能共冷 `3.0 s` + 招后喘息。
3. **收尾 5 项 P0 缺陷根治（2026-12-26）**：
   - **17 体 `CTF_UseSimpleAsComplex` 骨骼贴合 `PhysicsAsset`**：修复空体致实弹穿身与弱点失效，冷重载复杂 `ECC_Visibility` 射线稳定命中 `head`（弱点）与 `wing_l_02`；
   - **专服/离屏听房主骨架同步**：存活期设 `HasAuthority() ? AlwaysTickPoseAndRefreshBones : OnlyTickPoseWhenRendered`，确保专服与离屏房主击倒/升空受击体同步，专服仍零 VFX/音效/镜头护盾/程序摆姿，死亡落定后冻结 Tick；
   - **原子状态时钟 `FCrimsonAntlerMothStateRep`（`State + Serial + StartServerTime`）**：晚进遇已死尸体静默定格尾帧不重播死亡，晚进过期技能抑制幽灵 VFX；
   - **冰冻/石化态击杀防浮空锁死**：`bFrozenControl` 增加 `!IsMonsterDead()` 守卫；
   - **3-LOD 持久化与显存减负**：新建 `DA_Moth_LOD`（`1.00 / 0.35 / 0.14`，`108,464 / 33,001 / 18,320` 顶，Non-Nanite D 类），`T_Moth_BaseColor` 压至 `MaxTextureSize=2048`（总贴图显存 `14.0 → 6.0 MiB`，4K 母本留存 F 盘），`LDMaxDrawDistance=12000 cm`。

## 2. 验证状态

- **C++ 编链**：`FPSGAMEEditor Win64 Development` **`BUILD_CLOSEOUT_EXIT=0`**（`Binaries/Win64/UnrealEditor-FPSGAME.dll` `2026-12-26 15:00:03`，`96,561,152 B`，`STALE_COUNT=0`）。
- **UE 5.8 无头实机审计与渲染回执**：
  - `ACrimsonAntlerMoth::RunHeadlessGameplayAudit()`（冷重载）：**`46/46 PASS`**（`MOTH_AUDIT_EXIT=0`，`FINAL_RESULT=ALL_PASS`）；
  - `EntityContactAudit`：**`44/44 PASS`**（`failures=0`）；
  - D3D12 9 格实拍与 4 组 `NiagaraSimCache` 全通（永久机器回执存于 `F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/CrimsonAntlerMoth/QA/ue5_d3d12_qa_receipt.json`）。
- **未验证范围**：`runtime_tested=false`（未启动交互式 UE Editor、PIE、真实双端联机或打包 EXE）。

## 3. SKILL 知识沉淀

- 新增 [飞行/有翼精英怪全链路规范：Blender 厘米导出、60 fps 落地击倒、UE 5.8 LOD/碰撞、提前量攻距数学与联机原子时钟](../../../skills/ue5-monster-workflow/references/flying-winged-monster-pipeline-and-combat-contracts.md)
- 更新 `skills/ue5-monster-workflow/SKILL.md`
- 更新 `skills/_shared/fpsgame-task-closeout-audit/references/closeout-audit-checklist.md`（补充联机/专服与 UE 5.8 SkeletalMesh LOD/PhysicsAsset 两项高发门禁）

## 4. 双盘 SHA-256 可逆清退归档（`CrimsonAntlerMothCloseout_20261226`）

- **唯一最终认可版本保留**：
  - UE 正式资产：`/Game/Monsters/CrimsonAntlerMoth/`（`29` 份 `.uasset`，含 `DA_Moth_LOD` 与 17 体 `PhysicsAsset`）；
  - F 盘唯一权威生产源：`F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/CrimsonAntlerMoth/`（最终 `Master/Moth_RiggedAnim.blend`、14 份 `FBX_UE5_CM/*.fbx`、3 张 4K `Textures/*.png`、4 份永久 JSON 回执及逐文件恢复清单 `retired.json`）；
  - D 盘原始输入与可复现脚本：`Work/CrimsonAntlerMoth_20261223/{src/CrimsonAntlerMoth.glb, README.md, REFERENCES.md, TODO.md, scripts/(7 份权威建模/绑骨/动作脚本)}` 与 `Tools/Monsters/CrimsonAntlerMoth/{step0,step1,step2,step4,step5}_*.py`。
- **同盘可逆移入 `trash/`**：本轮共归档 **254 文件 / `660.45 MiB`（`692,532,402 B`）**，涵盖阶段中间 `.blend`（`Moth_Base`/`Moth_Rigged`）、与 F 盘字节一致的 `Work/out` 副本及 `.fbm` 伴生图、已替代的 V1 基线目录、全部 41 个检测 GIF 与 66 张 Blender 检测图、ArtReviews 全部 D3D12 检测图与 UE 运行日志、以及 54 份一次性探针/绘表/截屏脚本。逐文件校验前后 SHA-256 100% 一致（`sha256_mismatches=0`，`skipped_count=0`，**同盘归档不计释放量 `space_released_bytes=0`**；另注此前收尾阶段已直接删除 `1,996` 张原始渲染中间帧 PNG + `.blend1` 实释放 `637.32 MB`）：
  - **D 盘** `D:/FPS3D/FPSGAME/trash/CrimsonAntlerMothCloseout_20261226/`：`228` 文件（`639.46 MiB`）
  - **F 盘** `F:/FPSGAMEData/trash/CrimsonAntlerMothCloseout_20261226/`：`26` 文件（`20.99 MiB`）
  - 仓库摘要：[retired-summary.json](retired-summary.json)；完整逐文件恢复清单（位于 `trash/` 之外）：`F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/CrimsonAntlerMoth/retired.json`。

## 5. 本机留存二进制与并行会话隔离边界

- UE 正式资产包（`/Game/Monsters/CrimsonAntlerMoth/` 共 `29` 份 `.uasset`）、原始输入 `Work/CrimsonAntlerMoth_20261223/src/CrimsonAntlerMoth.glb` 与 F 盘最终权威源（`Master/Moth_RiggedAnim.blend`、14 份 cm FBX、3 张 4K PNG 及 `retired.json`）仅留存本机 D/F 盘（NAS 待备份），不提交公开 Git 仓库。
- 本机宿主专属文件 `Source/FPSGAME/Monsters/MonsterPreloadRegistry.cpp` 尚未合入 `origin/main`（属于并行会话资产），本批精准隔离不越界推送，待该注册表合入主线后再补入 3 行飞蛾预载条目；全部合入清单与隔离项详载于 [Integration/order.json](Integration/order.json)。
