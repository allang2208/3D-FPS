# 玩家第三人称双手剑突刺动作复用与优化（`GreatswordThrust3P20261209`）

本条目遵循 `WORKFLOW.md §4.1` 双盘（D / F）存储规范，将首领「侵蚀骑士·Анна」已获认可的「裁决重击」动作（Colab HY-Motion 1.0 V2 `#1`, seed `411`）复用到玩家第三人称（Jason & Kaitlin × 普通柄 & 长柄）：

1. **高地双手剑特殊改造（`highland_ridge_piercer` 棱脊穿甲刃）全部突刺动作**：重击蓄力（`HighlandRidgeCharge`）、蓄满重刺（`HighlandRidgeRelease`）、裂角弹反重刺（`HighlandRidgeCounter`）、普攻三段强化突刺（`HighlandRidgeFinisher`）、冲刺突刺（`HighlandRidgeDash`）。
2. **全部 7 款双手剑普通攻击三连击第三段突刺攻击**：`Melee.FullBody.Thrust`（含 `.Standard` 与 `.LongGrip` 握柄自动切换）。

## 跨盘落盘索引

| 类别 | 路径 |
|---|---|
| 源动作（Colab SMPL-H `.npz`） | `F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/BlueCrystalKnight/MotionsColabV2/Candidates/anna_judgment_pierce_v01.npz` |
| 玩家双体型双握柄骨架输入 | `D:/FPS3D/FPSGAME/SourceAssets/HighlandThirdPerson20261106/Inputs/{Jason,Kaitlin}-{Standard,LongGrip}.json` |
| 制作与验收脚本（D 盘） | `D:/FPS3D/FPSGAME/Tools/GreatswordThrust3P20261209/` |
| 120fps 母带 JSON（F 盘） | `F:/FPSGAMEData/ArtProduction/SourceAssets/Characters/GreatswordThrust3P20261209/Masters/` |
| 批次制作回执（F 盘） | `F:/FPSGAMEData/ArtProduction/GreatswordThrust3P20261209/V1_20261209/` |
| 正式 UE 5.8 包（F 盘 `Content`） | `/Game/Weapons/HighlandClaymore20260922/ThirdPerson20261209V2/A_{Highland3P_*_RidgeThrust,Sword3P_*_ComboThrust}`（8 套 120fps 动画，由既有 `AlwaysCook` `/Game/Weapons/HighlandClaymore20260922` 覆盖；旧 `ThirdPerson20261106` 原件保留可回退） |
| 共享玩家动作配置（D 盘事务写入） | `D:/FPS3D/FPSGAME/Content/ColdSteelData/player_body.json`（仅经 `Tools/PlayerBody/config_transaction.py` 更新 12 个自有叶字段） |
| UE 5.8 D3D12 实拍验收图板与 GIF（F 盘） | `F:/FPSGAMEData/ArtReviews/GreatswordThrust3P20261209/`（3 组 8 联实拍图板 + 3 条连贯 GIF，压缩握柄最大漂移 `0.00778 cm`，D3D12 实测最大握柄误差 `0.0086 cm`） |
