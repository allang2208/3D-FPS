# S12K EOTH 与 ASH-12 两款传说 · 视距优化 R1

2026-12-20。仅改 S12K 的 EOTH 全息镜、蚀日与蔷薇线的两套枪身网格和原有两份分级配置。仍使用常规网格。未更换任何材质、纹理、骨架、瞄具座、配件配置或游戏代码。

[模型与恢复清单](F:/FPSGAMEData/ArtProduction/S12K_ASH12_ViewLOD_20261220/published.json) · [原包](F:/FPSGAMEData/ArtProduction/S12K_ASH12_ViewLOD_20261220/Before/Content/Weapons/) · [制作记录](F:/FPSGAMEData/ArtProduction/S12K_ASH12_ViewLOD_20261220/Release/)

## 分级预算

三角面数来自本次 UE 制作时的渲染网格。枪身含绑定手臂。数字表示单个模型的分级几何预算，未扣除运行时隐藏分区，不能换算为帧率。

| 模型 | 近景 LOD0 | LOD1 | LOD2 | LOD3 |
|---|---:|---:|---:|---:|
| S12K EOTH | 169,117 | 64,512 | 30,911 | 18,391 |
| ASH-12 蚀日 | 544,085 | 163,224 | 58,758 | 19,584 |
| ASH-12 蔷薇线 | 558,424 | 167,527 | 60,309 | 20,101 |

EOTH 原为单级 169,117 面。蚀日和蔷薇线原有后三档分别为 233,956、95,213、35,907 和 240,121、97,723、36,852。正式 5 个包合计减少 72,953,279 字节，未扣除归档和独立宿主开销。

- [S12K EOTH](../../../Content/Weapons/Saiga12K/Detail20261018/Attachments/SM_Saiga12K_eoth_holographic.uasset) 按原坐标保留首级。外壳后三档保留比例为 34%、12.8%、4.9%。镜片 10,624 面和分划 2 面在各级沿用原几何。沿用 SightFront、SightRear、SightUp、AimCenter，四个材质槽和碰撞不变。屏占比设为 1、0.072、0.032、0.013。[光学分区记录](F:/FPSGAMEData/ArtProduction/S12K_ASH12_ViewLOD_20261220/Release/EOTH.json)
- [蚀日](../../../Content/Weapons/ASH12/EclipseX_R3/SK_ASH12_EclipseX_Manny.uasset) 和 [蔷薇线](../../../Content/Weapons/ASH12/RoseLine_R3/SK_ASH12_RoseLine_Manny.uasset) 沿用各自的 DA 及切换阈值 1、0.18、0.08、0.03。只将远三级的目标预算由 43%、17.5%、6.6% 调整为 30%、10.8%、3.6%。保留原参考姿势、骨骼、材质槽、原有可见分区及近景网格。保留蚀日 85 个修形、蔷薇线 81 个修形。只对蔷薇线第一个简化级增加 13、14、15 三个分区的保留权重，以保住机头涂装和枪托字样。[蚀日记录](F:/FPSGAMEData/ArtProduction/S12K_ASH12_ViewLOD_20261220/Release/EX.json) · [蔷薇线记录](F:/FPSGAMEData/ArtProduction/S12K_ASH12_ViewLOD_20261220/Release/RL.json)
- 制作脚本在副本上对照近景面数、顶点位置摘要、材质与关键挂点信息后才保存。首次通用减面没有保住蔷薇线第二档枪托字样，未发布该份网格或配置。采用第二次定向制作的整对文件。关卡内开镜、细节切换、联机与 GPU 帧时间留待玩家检查。此轮没有改动任何开镜倍率或校准逻辑。

## 路径与恢复

正式项目通过 D:/FPS3D/FPSGAME/Content 联接 F:/FPSGAMEData/Content。制作脚本在本目录，D 盘临时文件为 Work/S12K_ASH12_ViewLOD_20261220。F 盘同名 ArtProduction 批次保留 Before 原包、Stage 蚀日、RoseStage 蔷薇线、OpticStage 全息镜，Release 记录实际采用的版本。NAS 待备份。

- 复做使用 source.py 对干净输入分批备份。stage.ps1 -Task rigs 生成两对骨骼网格及配置，optic.ps1 只生成全息镜。rose.ps1 用于从原包重新制作蔷薇线。请使用新的制作批次保留历史输入。原始制作记录中的 rigs.log 对应蚀日和未采用的蔷薇线第一轮，rose.log 对应蔷薇线成品。首次自动减面时 UE 对蚀日部分源网格的边共享关系给出警告，保留原 LOD0 拓扑。
- [蚀日](../../ASH12EclipseX_20261215/assemble_mesh.py)、[蔷薇线](../../ASH12RoseLine_20261215/assemble_mesh.py) 的装配模板已同步。S12K 的 [原厂重建脚本](../../Saiga12KDetail/install_assets.py) 只在新建镜体时调用 [全息镜外壳分级](reimport_eoth.py)，现有四级模型不会重复生成。
- 主工程关闭时，在项目根运行 `pwsh -NoProfile -File Tools/Weapons/S12K_ASH12_ViewLOD_20261220/publish.ps1 -Restore`，按散列还原本轮五个包。保留原口径的重建配方可按 Release/Recipes/upgrade.patch 逐项逆向合并。未改其他枪械的 EOTH。
