# S12K 全景红点 RD-01 · Game R3

2026-12-20。只处理 `ue_saiga12k` 的 `panoramic_red_dot` 和独立镜座。主工程从 D 盘 Content 入口写入，物理目标为 `F:/FPSGAMEData/Content`。本批保留旧配件键、静态网格路径、角色组件和存档结构。其他武器的全景红点和 S12K 的 EOTH 全息镜不随本批改动。

- [正式镜体](../../../../Content/Weapons/Saiga12K/Detail20261018/Attachments/SM_Saiga12K_panoramic_red_dot.uasset) · [正式镜座](../../../../Content/Weapons/Saiga12K/Detail20261018/Attachments/SM_Saiga12K_OpticSeat_panoramic_red_dot.uasset) · [专用材质与贴图](../../../../Content/Weapons/Saiga12K/RD01_R3/)
- [R2 制作源](../Model_R2/README.md) · [母版与 4K 贴图](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/PanoramicRedDot_20261220/Model_R2/) · [R3 几何输入](F:/FPSGAMEData/ArtProduction/PanoramicRedDot_20261220/S12K_Game_R3/Source/) · [独立制作宿主](F:/FPSGAMEData/ArtProduction/PanoramicRedDot_20261220/S12K_Game_R3/Stage/)
- [发布回执](F:/FPSGAMEData/ArtProduction/PanoramicRedDot_20261220/S12K_Game_R3/published.json) · [原镜体及镜座](F:/FPSGAMEData/ArtProduction/PanoramicRedDot_20261220/S12K_Game_R3/Before/Content/Weapons/Saiga12K/Detail20261018/Attachments/) · [保存记录](F:/FPSGAMEData/ArtProduction/PanoramicRedDot_20261220/S12K_Game_R3/Release/saved.json)

## 装配与开镜

[装备入口](../../../../Source/FPSGAME/Weapons/Saiga12KOpticVisual.cpp) 的两个组件分别使用 [RailMount 和 OpticMount](../../../../Source/FPSGAME/Weapons/Saiga12KAttachments.h)。镜体在镜座上方 0.15 cm。按旧座的两个机匣支脚位置重建承托面，去掉旧镜夹，中央留槽，沿用 S12K 原接口钢材。RD-01 保留自身夹爪和横栓。

从 R2 皮轨版的 FBX 导出前数据直接生成 UE 几何，应用与 Saiga12K 相同的坐标变换。沿用四挂点。SightRear 和 AimCenter 共用 (2.125, 0, 3.25) cm，SightFront 为 (12.125, 0, 3.25) cm，SightUp 为 (2.125, 0, 4.25) cm。红点单面片的中心取自同一坐标，材质用 UV 中心控制红核和光晕。曲面镜片使用低透明度青绿色镀膜，不引入额外场景捕获。

[开镜](../../../../Source/FPSGAME/FPSGAMECharacterViewmodel.cpp) 从三挂点求方向和上轴，[瞄点](../../../../Source/FPSGAME/Weapons/M4GunsmithVisual.cpp) 读 SightRear。第三人称沿用 [配件收集](../../../../Source/FPSGAME/Characters/FPSPlayerBodyEquipment.cpp) 和 [装配](../../../../Source/FPSGAME/Characters/FPSPlayerBodyWeaponAssembly.cpp)。镜体及座沿用 WPN_root 和原相对变换，各客户端须使用同版资产。未增加复制字段、逐帧代码或组件。

## 制作预算

| 部件 | LOD0 | LOD1 | LOD2 | LOD3 |
|---|---:|---:|---:|---:|
| RD-01 镜体 | 21,616 | 9,676 | 5,118 | 2,396 |
| 承托座 | 236 | 156 | 72 | — |

以上为写入 UE 的几何面数。镜体切换阈值为 0.072、0.032、0.012，座为 0.070、0.027。前三档保留曲面镜片和双层红点，最远档只保留不透明外壳。镜体与座使用传统网格 LOD，关闭 Nanite。保留近景高精度 UV 和切线。7 张流送贴图中外壳底色和法线上限为 4K，外壳 ORM 及光学小件上限为 2K，发光上限为 1K。三角面数为模型预算，无帧率或显存实测结论。

## 重建与恢复

[seed.py](seed.py) 初始化 D 盘临时工作目录 `Work/PanoramicRedDot_20261220/S12K_Game_R3`。首次制作使用 `stage.ps1 -Task extract` 取得旧座轮廓。[geometry.py](geometry.py) 优先读取 F 盘 R3/Source 中冻结的原座和三个 R2 皮轨版网格流。经 `stage.ps1 -Task build` 在独立宿主生成 13 个包。发行版的宿主、输入及保存记录由 `publish.py --archive` 留存至 F 盘批次。后续修改请另起批次，保留原回执。

[publish.ps1](publish.ps1) 在工程互斥锁下按清单写入，遇到其他版本的同名包停止覆盖。`publish.ps1 -Restore` 恢复原来的两个静态网格，保留 R3 专用材质和贴图供重新接入。未启动交互编辑器或实机验收，未打包或创建 NAS 快照。
