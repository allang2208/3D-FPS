# 玩家第三人称跳跃/下落/着陆动作与空中状态机优化（`PlayerJump3P20261209`）

本条目遵循 `WORKFLOW.md §4.1` 双盘（D / F）存储规范，全面重构玩家第三人称跳跃体系（Jason & Kaitlin 双体型 × `Jump` 原地/低速跳、`JumpRun` 奔跑大步跃、`Fall` 受控蓄势下落循环、`Land` 错脚前掌缓冲与弹性起身，共 8 套 120fps 动画 + C++ 无缝空中状态机）。

## 根治的原版基线缺陷
1. **旧 `J_MM_Jump` 0s 帧内嵌 111° 蹲伏蓄力**：与角色起跳瞬间 `+650 cm/s` 物理腾空脱节，起跳发闷。
2. **旧 `J_MM_Jump` 50–70% 帧 144° 团身抱膝 + 45° 弓背**：男女体型均呈不自然的“缩虾/跨栏团身”姿态。
3. **旧状态机顶点 37 cm 瞬切换脚 & 0.22s 着陆回弹 `Fall_Loop`**：旧 `FPSPlayerBodyAnimInstance` 仅单节点 `Air`，在 `VerticalSpeed` 过零瞬间零过渡切到 `Fall_Loop`（左右脚互换 37 cm），且落地 `0.22s` 时在 `AirAlpha` 未归零前反向切回 `Fall_Loop`。
4. **旧 `J_MM_Fall_Loop` 3 秒乱蹬 + `J_MM_Land` 僵硬平脚前扑**：替换为受控蓄势下落循环与前掌先触地→错脚滚落→弹性屈膝缓冲→自然起身的着陆序列。

## 跨盘落盘索引

| 类别 | 路径 |
|---|---|
| 制作、烘焙、发布与 D3D12 验收脚本（D 盘） | `D:/FPS3D/FPSGAME/Tools/PlayerJump3P20261209/` |
| C++ 空中状态机与防 IK 冲突（D 盘） | `D:/FPS3D/FPSGAME/Source/FPSGAME/Characters/FPSPlayerBodyAnimInstance.{h,cpp}` |
| 120fps 母带 JSON（F 盘） | `F:/FPSGAMEData/ArtProduction/SourceAssets/Characters/PlayerJump3P20261209/Masters/` |
| 批次审计与烘焙/发布回执（F 盘） | `F:/FPSGAMEData/ArtProduction/PlayerJump3P20261209/V1_20261209/` |
| 正式 UE 5.8 包（F 盘 `Content`，既有 `AlwaysCook` 覆盖） | Jason: `/Game/Characters/JasonPlayer20261003/Animations/JumpV2_20261209/A_Jump3P_Jason_{Start,RunStart,FallLoop,Land}`<br>Kaitlin: `/Game/Characters/KaitlinPlayer20261023/Motion/JumpV2_20261209/A_Jump3P_Kaitlin_{Start,RunStart,FallLoop,Land}`<br>（旧 `J_MM_*` 与 `K_*` 资产完整保留可回退） |
| 共享玩家动作配置（D 盘事务写入 8 键） | `D:/FPS3D/FPSGAME/Content/ColdSteelData/player_body.json`（经 `Tools/PlayerBody/config_transaction.py` 更新 `Jump`/`JumpRun`/`Fall`/`Land` × Jason/Kaitlin） |
| UE 5.8 D3D12 前后对比图板与抛物线 GIF（F 盘） | `F:/FPSGAMEData/ArtReviews/PlayerJump3P20261209/` |
