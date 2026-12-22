# 溺亡修女 · 认可版与写实衣物交接

[制作索引](../../Docs/Production/README.md) · [标准衣物流程](../../skills/_shared/ue5-clothing-workflow/references/garmentlab-production.md) · [工具与环境](../../Tools/GarmentLab/README.md) · [正式读回与联机](Closeout_R15.md) · [仓库交付边界](../../Docs/Publication/GarmentLabFinal20261222/README.md)

## 从成品继续

- 完整角色打开 [R10 作者母版](F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/DrownedNun/Attacks_R10/Author/DrownedNun_R10.blend)。保留待机、移动、受击、眩晕、击退、死亡和四个攻击。石盆、液面已绑定。单改衣物用 [R5 精绑成衣](F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/DrownedNun/Garment_R5/Author/DrownedNun_R5.blend) 和 [最终 4K PBR](F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/DrownedNun/Garment_R5/Maps/Material.json)。前者含 58 项打包图像，后者含 55 项。两份母版在交付前均未发现未打包路径。
- 当前基础身形与衣物共 150,432 个显示三角面。加石杯和液面后，UE 近景为 198,076 个三角面、95 骨。三个衣料图集各使用底色、法线、ORM、Fabric 与 WaterFilm。当前身体、布料和杯体仍需各自的贴图。低模局部改线后重新投射法线。
- 重新烘焙使用 [缝合工程](F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/DrownedNun/Garment_R3/Pattern/Habit_R3.fcraft)、[14 片高模](F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/DrownedNun/Garment_R3/High/)与 [R4 环线记录](F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/DrownedNun/Garment_R4/Author/layout_loops.json)。完整重做使用 [make_garment.ps1](../../Tools/GarmentLab/make_garment.ps1)。R1 必需输入为 Body.glb、body.npz 和 fit.json，R2 保留原始 Abbey.fcraft 与两份 tailoring 参考。原生扫描面料仍在已授权的 ShadowWidow/Fab 制作目录，不随仓库分发。
- [Game_R11](F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/DrownedNun/Game_R11/) 保留正式重导 FBX、纹理和原创音频。[Visual_R12](F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/DrownedNun/Visual_R12/) 保留最新物理代理、补充贴图和 DNW2。Chalice_R6、Reactions_R7、Attacks_R9 和 Attacks_R10 中各动作与液面源数据由正式打包配方继续读取，保留对应 FBX 和数据。旧的 R8 水形和重复的整身试制版本已退出在用目录。
- [正式包](F:/FPSGAMEData/Content/Monsters/DrownedNun/) 经 [工程 Content](../../Content/Monsters/DrownedNun/) 联接。运行时只用 `/Game/Monsters/DrownedNun`。F6 选溺亡修女。T3 房间领主沿用实体验证、导航与战斗时钟，死亡摄取最终布料姿态后冻结。近景六块布面，远景按普通骨骼 LOD 渲染。

## 当前战斗参数

圣盏冲撞近身优先，基础 1.58 米。圣泉连矢常规射程 11 米。两者仅受动作和距离限制。弧潮横扫至 3.82 米，冷却 6 秒。三叠涌泉九处前沿，动作速率 1.22 倍，可对 1.65 至 10 米目标起手，冷却 9 秒。四招均有击退，修女自身不可击倒。

同一射手从至少 3 米处在 1.6 秒内三次有效枪击触发水盾。300 点独立盾值，持续 5 秒，从开盾起冷却 10 秒。枪弹扣盾并在交点起涟漪，破盾水环半径 5.5 米、基础伤害 48、击退 90 cm。自然结束无伤害。近战、弓箭和法术沿原通道。

## 归档与恢复

批次 `GarmentLabFinal20261222` 分别在 [D 盘 trash](D:/FPS3D/FPSGAME/trash/GarmentLabFinal20261222/) 和 [F 盘 trash](F:/FPSGAMEData/trash/GarmentLabFinal20261222/)。[主清单](F:/FPSGAMEData/ArtProduction/StorageLayout/GarmentLabFinal20261222/paths.json) · [补充清单](F:/FPSGAMEData/ArtProduction/StorageLayout/GarmentLabFinal20261222/Supplement/paths.json) · [恢复工具](../../Tools/Monsters/DrownedNun/FinalR16/restore.py)。默认列出组号，带 `--group 组号` 仅预演，明确加 `--restore` 才从归档复制该组。恢复补充组时加 `--receipts F:/FPSGAMEData/ArtProduction/StorageLayout/GarmentLabFinal20261222/Supplement`。恢复不覆盖不同内容，不重接临时宿主的目录联接。旧对照图、逐步历史、旧版工作目录按清单按需取回。当前游戏、最终母版和新成衣入口不要求先恢复历史制品。

本次没有重做整身或重跑游戏。旧版 UE 数据与实测证据详见 R15。NAS 待下一次实际备份。
