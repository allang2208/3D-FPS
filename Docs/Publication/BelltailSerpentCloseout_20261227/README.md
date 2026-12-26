# 钟尾棘蟒 V4 终版收尾、联机命中与尸体 LOD 加固及清理发布（2026-12-27）

本批从 `origin/main`（`3bc3872622`）精确发布钟尾棘蟒（`ABelltailSerpentLord`）V2–V4 完整玩法、尖啸、连环尾锤与巨钟共鸣、死亡软体和收尾清理。工程正式资产仍存本机 `F:/FPSGAMEData/Content/Monsters/BelltailSerpent/`（`/Game/Monsters/BelltailSerpent/`）；公开仓库只含源码、配置、制作工具和文档。

## 1. 最终交付与基线适配

- **源码**：`Source/FPSGAME/Monsters/Belltail*.cpp/.h`、`BelltailDrum.h`、`Dungeons/HedgeThornBell.cpp/.h`、`Dungeons/HedgeThornBellEncounter.cpp`、`Development/BelltailCloseoutAuditCommandlet.cpp/.h`；接入 `MonsterNetworkHitHistory.*`、`MonsterAIContract.h`、`MonsterBTNodes.cpp`、`MonsterCoreStats.cpp`、`MonsterTraits.cpp`、`MonsterToughnessProfiles.cpp`、`ColdSteelSkillCombat.cpp`、`FPSGAMEPlayerController.h`、`DevelopmentSpawnComponent.cpp`、`FatZombieAnimInstance.cpp`。
- **配置**：`DefaultGame.ini` 增加 `/Game/Monsters/BelltailSerpent` 常驻 Cook；`monster-toughness.json` 增加 `belltail_serpent`。
- **工具**：[钟尾棘蟒工具入口](../../../Tools/Monsters/BelltailSerpent/README.md)只保留终版重建/安装/核对脚本与顺序母版依赖；V2/V3/V4 A–D/I 映射、尖啸与尸体安装在 `F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/BelltailSerpent/`。中转输入集中到 `F:/FPSGAMEData/ArtProduction/BelltailSerpent/Closeout_V4_J_20261226/inputs/`（`ue_tracks.json`、`Motion_V4_A_motion.json`、`CorpseG/`、`CorpseV3/`），`check_reach.py` 已改为读写终版批次并复测通过。
- **共享基线适配**：上游 `origin/main` 的 `AHedgeMazeDungeonGenerator` 没有 `GetRoomMonsterSpawnAnchors` / `MulticastPlaySpawnSmoke`。发布版 `HedgeThornBellEncounter.cpp` 改用房间包围盒内 7 个候选落点（仍由 `AlwaysSpawn`/AdjustIfPossible 选地面并保留生成音效），不引入局部 WIP 生成器文件；本地最终编译与该版一致。`MonsterPreloadRegistry.cpp` 未合入上游，本批不夹带该并行文件。
- **最终机制**：连环尾锤原地 10 拍（0.6 s 首拍、1.5 s 间隔、15 s、45 s 冷却），落锤前后各 0.25 s 可直接击钟壳/钟舌反制；每拍独立位、全队接力、第三拍打断并眩晕领主 6 s，期间伤害 ×0.5 且临时抵抗击退；尖啸保留 28° 半角、645 cm 射程与遮挡/闪避/无敌规则，扣血且存活才通知受击镜头模糊；历史命中与三档尸体 LOD 加固保留在 `fpsgame-task-closeout-audit` 记录中。

## 2. 构建、回读与未验证边界

- **最终本地构建**：`FPSGAMEEditor Win64 Development` `BUILD_EXIT=0`（`2026-12-27 00:32:21`，`UnrealEditor-FPSGAME.dll` `96,979,968 B`，日志 `F:/FPSGAMEData/ArtProduction/BelltailSerpent/Closeout_V4_J_20261226/build_final_20261227.log` 及 `Saved/BuildEditor/build_final_20261227.log`）。本轮只确认本机编译，未对 `origin/main` 合并树另建干净检出编译。
- **离线与无头夹具**：`Tools/Monsters/BelltailSerpent/V4/check_reach.py` `EXIT=0`（81 个连招站位、526 档直退速度、最大坐标误差 ≤0.499 cm）；UE 5.8 `-NullRHI` 私有宿主 `BelltailCloseoutAudit` 7/7 通过（蛇位移后尾锤中点移动 504.1 cm、下颚 177.0 cm；旧身体/下颚历史命中接受，新位置旧时间戳与离身点拒绝）；正式资产只读回读恢复 3 LOD `SK_Belltail_CorpseG`（`105,937 / 50,570 / 21,696` 顶点）、`SK_BelltailSerpent` 3 档、钟壳/钟响/圆环/尖啸网格 LOD 与材质标记，0 error。
- **未测试**：真实地图实机、Listen Host/客机/专服联机与网络延迟、尖啸/圆环视觉、落锤音效试听、新尸体 LOD 画面和帧率；`runtime_tested=false`、`multiplayer_tested=false`、`visual_tested=false`、`audio_tested=false`。NAS 快照未做。

## 3. 清理归档与恢复

- 同盘可逆移入两处垃圾区（未跨盘释放空间，`space_released_bytes=0`）：**452 文件 / 949,612,185 B（905.62 MiB）**，`sha256_mismatches=0`。
  - D 盘 `D:/FPS3D/FPSGAME/trash/BelltailSerpentCloseout_20261227/`：344 文件 / 430,869,016 B（临时隔离宿主 `Work/BelltailJHost` 的 167 个联接已先解挂并核验目标仍在，400.37 MiB；`Work/BelltailSerpent` 渲染缓存、14 份构建/安装日志、23 份旧文档、9 份旧工具/GLSL/缓存、旧暂停修补脚本与 pycache）。
  - F 盘 `F:/FPSGAMEData/trash/BelltailSerpentCloseout_20261227/`：109 文件 / 518,806,356 B（`ArtReviews/BelltailSerpent` 全部 19 份审片 MP4/JPG 377.47 MiB；旧 E/F/G/V2/V3/V4 A–D/UE_V3 批次 65.08 MiB；V1 FBX 19 份 28.30 MiB；Closeout 中 20 份中间日志和旧备份）。
- 保留：正式 `Content/Monsters/BelltailSerpent/`、SourceAssets 顺序重建母版（V1/V2/V3/V4 A–D/I、尖啸、贴图与原模）、最终 `Motion_V4_I_20261224`/`Shriek_V4_H_20261224` 回执批次、`Closeout_V4_J_20261226/inputs` 与最终回执。
- 完整逐文件原路径、SHA-256、原因、大小和恢复目标在 `F:/FPSGAMEData/ArtProduction/BelltailSerpent/Closeout_V4_J_20261226/retired.json`（SHA-256 `23776d08d8c983f97d8920c5b684f2bb9b86b7cd023ba2b3b12a0efc8d94ac68`）；公开摘要见 [retired-summary.json](retired-summary.json)。同一功能索引 `Docs/Production/README.md` 与原暂停台账条目已替换为终版入口。
- 沉淀：新增[钟尾棘蟒长身历史命中、巨钟共鸣与尸体三档 LOD](../../../skills/ue5-monster-workflow/references/belltail-serpent-longbody-drum.md)，链接到 `skills/ue5-monster-workflow/SKILL.md`、`skills/ue5-multiplayer-netcode/SKILL.md` 与 `skills/_shared/fpsgame-task-closeout-audit/references/closeout-audit-checklist.md`。远端台账原跟踪的 `TODO_PAUSE_20261223.md`、`author_belltail_anims.py`、`build_belltail_rig.py` 已移入 trash 并从本次提交删除。本批普通非强制推送到 `https://github.com/allang2208/3D-FPS.git` 的 `main`。
