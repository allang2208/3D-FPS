# 溺亡修女 · 沉陷圣泉迷苑房间领主

[制作索引](../../../Docs/Production/README.md) · [正式入口、输入依赖与恢复](../../../SourceAssets/DrownedNun/Final_R16.md)

1. 衣物见 [GarmentLab](../../GarmentLab/README.md)。以 R10 十动作母版做最终网格与动画。Game_R11 仍是本机重导源，保留分段 FBX、全部动作、贴图与 48 kHz 音源。[prepare.py](prepare.py) 从最终衣料图集、石杯和各动作的批准片段整理输入。
2. [mesh.py](mesh.py) 按六个物理显示分段和原 95 骨导出。[water.py](water.py) 仅从批准动作推导 DrownedNunTracks.inl。动态水缓存由 [VisualR12/water.py](VisualR12/water.py) 生成 DNW2。新导入仅在独立宿主中操作，保留正式包。
3. [import_game.py](import_game.py) 和 [game.ps1](game.ps1) 负责首次骨架和基础物理，再按 [VisualR12](VisualR12/README.md) 绑定修订物理面及光学材质，按 [CombatR13](CombatR13/README.md) 生成盾面。水盾耐久、破盾水环与死亡沉降由正式类负责。运行模型需保留 [R15 的 LOD](CloseoutR15/README.md)。
4. 游戏消费 `/Game/Monsters/DrownedNun`。房间和 F6 目标都是 ADrownedNunLord，T3 生成由主机控制。用户明确要求检查时再使用 [死亡检查](WardR14/README.md) 与 [联机运行器](CloseoutR15/README.md)。
