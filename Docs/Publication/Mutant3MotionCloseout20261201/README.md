# Mutant3MotionV3 & MotionPipelineColab 收尾发布说明（2026-12-01）

## 1. 发布范围（仅源码、工具、文本配方与技能文档，零二进制资产）

- **3D 动作 Colab Ultra 自动管线（`Tools/MotionPipeline/`）**：
  - Colab 服务端、单源 Notebook 构建器与一键 Notebook（`HY-Motion 1.0` / `FlowHMR` + Cloudflare Quick Tunnel + Google Drive `FPSGAME_MotionBridge` 队列兜底）。
  - 本地双通道客户端（`colab_motion_client.py`）、Blender 5.1 60fps 精修脚本（`retarget_polish_blender.py`，已补齐 `--fbx-scale-options`）与 UE 5.8 跨宿主互斥无头导入器（`import_motion_ue.py`、`run_ue_import.ps1`）。
- **突变体 `AMutant3` V3 动作接入与联机/性能修复（`Source/FPSGAME/Monsters/Mutant3*`）**：
  - 接入 `A_Mutant3_FeralSprint` 新 60Hz 步态相位表（`Mutant3GaitPhases.inl` `120↔50`，`AnimationFastRunSpeed = 630.7f`）与 `DeathClips` 50/50 随机死亡池（`DeathClipVariant` 使用 `COND_InitialOnly` 单次同步，兼容蓝图覆写 `DeathClip`）。
  - 修复远端客机死亡 `StartDeathRagdoll()` 误入权威专属 `Knockdown->StartDeath()` 导致 60% 处僵死跪姿且随服务端骨盆拖滑的严重联机缺陷；客机改为解绑本地装饰性布娃娃（`QueryAndPhysics` + `UpdateKinematicBonesToAnim` + `AlignContainerRoot` + `RelaxJointDrives`）并在 `4.0 s` 后 `FreezeDeathRagdoll()` 调用 `MonsterRagdollPhysics::RetireCorpseTicks()` 接入冻结尸体 LOD/阴影缓存。
  - 修复远端客机 `OnRep_State` + `OnRep_FeralState` 同包到达重复调用 `TransitionTo` 覆盖混合快照；`UpdateFeralFloorOffset` 在 `NM_DedicatedServer` 跳过绑定；`TransitionFeralLocomotion` 先比对指针再判路径并加非负索引保护。
- **可复现制作配方与技能沉淀**：
  - `SourceAssets/Mutant3MotionV3_20261201/` 文本配方与终版导入规格（9 份 `.py`/`.json`，不含 `.fbx`/`.blend`/`.npz`）。
  - 沉淀并同步 [ue5-motion-workflow](../../skills/ue5-motion-workflow/SKILL.md)、[feral-humanoid-pounce](../../skills/ue5-monster-workflow/references/feral-humanoid-pounce.md)、[humanoid-knockdown](../../skills/ue5-monster-workflow/references/humanoid-knockdown.md)、[ue5-multiplayer-netcode](../../skills/ue5-multiplayer-netcode/SKILL.md) 及 [AGENTS.md](../../AGENTS.md)。

## 2. 清理归档与内容依赖（不入公开 Git）

- **已归档退役/冗余文件**：200 个文件（`471.98 MB`，含全部 28 份审片截图/GIF、8 份一次性脚本/旧导入规格、18 份未入选与已替代 FBX/Blend 草案、115 份 RawColab 预览与未选候选、13 份旧导入日志/中间回执、18 份临时帧/`.blend1` 副本）已迁入本地 `trash/Mutant3MotionV3_20261201/`，SHA-256 逐文件读回校验 `mismatch=0`；隔离外恢复清单位于 `F:/FPSGAMEData/ArtProduction/Mutant3MotionV3_20261201/cleanup-manifest.json`。
- **本地与 NAS 内容依赖**（公开仓库不含二进制资产）：
  - 5 份正式 UE 5.8 `.uasset`（`F:/FPSGAMEData/Content/Monsters/Mutant3Meshy/KhaimeraV2/Animations/`：`A_Mutant3_FeralSprint`、`A_Mutant3_Death_V3`、`A_Mutant3_PounceWindup`、`A_Mutant3_PounceFlight`、`A_Mutant3_PounceLand`）与 4 份改前恢复备份（`F:/FPSGAMEData/ArtProduction/Mutant3MotionV3_20261201/BackupBeforeImport/`）。
  - 5 份可编辑母版 `.fbx`/`.blend` 与 4 份上游 RawColab `.npz` 留存本机 `SourceAssets/Mutant3MotionV3_20261201/`（已写入 `.gitignore`）。
  - Y 盘 NAS 归档：`Y:/备份/20261201/Mutant3MotionV3_20261201`（65 文件、`18.22 MB`，SHA-256 `19/19` `0` 差）。

## 3. 构建与测试状态

- **编译验证**：`FPSGAMEEditor Win64 Development` `18/18` 编链零错（`UnrealEditor-FPSGAME.dll`，`2026-12-01 23:50:23`，`63,494,656 B`，`STALE=0`，日志 `Saved/BuildEditor/mutant3-mp-perf-audit-20261201.log`）。
- **运行验收**：`runtime_tested=false`（按工程规则未启动交互式 UE 编辑器/PIE；待用户进单机及双人 PIE 实机复验冲刺步态、客机 50/50 死亡转布娃娃与飞扑三段）。
