# GarmentLab · 写实衣物制作

**第一条　文件位置与引用路径。** 先查[制作目录与功能索引](../../Docs/Production/README.md)中对应角色，再按[工程规则第 4.1 节](../../WORKFLOW.md#41-存储分配与文件操作边界)分配位置。D 盘保存本目录和[独立工具库](D:/FPS3D/_tools/GarmentLab/)。工作文件进工程 Work/GarmentLab。可编辑大型源、试制导出及回执在 F 盘各角色的 ArtProduction/SourceAssets 子目录，按角色从 SourceAssets 入口访问。UE 引用使用 /Game/ 包名。

[正式 SKILL](../../skills/_shared/ue5-clothing-workflow/references/garmentlab-production.md) · [最终母版与恢复](../../SourceAssets/DrownedNun/Final_R16.md) · [装备组合](../../Docs/Characters/garment-waist-workflow.md)

## 本机工具

D 盘工具根为 `D:/FPS3D/_tools/GarmentLab`。已安装时直接使用对应环境。换机或修复环境时从 [install.ps1](install.ps1)、[install_patterns.ps1](install_patterns.ps1)、[固定发行来源](sources.json)、[仿真环境](drape-win64.txt)和[制版环境](patterns-win64.txt)恢复。外部软件、扫描原料、Meshy 输入和作者二进制按原许可保管。

| 用途 | 固定版本和本地位置 |
|---|---|
| 参数化制版 | [GarmentCode](https://github.com/maria-korosteleva/GarmentCode/tree/d449629979028123a5c4dc9e732a2ec19b7fce31) MIT · [源码](D:/FPS3D/_tools/GarmentLab/apps/GarmentCode-d449629/)  |
| 版片编辑 | [FashionCraft 0.2.9](https://github.com/opopina/fashioncraft/releases/tag/v0.2.9) MIT · [便携目录](D:/FPS3D/_tools/GarmentLab/apps/FashionCraft-0.2.9/)  |
| 织物 | [Material Maker 1.8](https://github.com/RodZill4/material-maker/releases/tag/1.8) MIT 主许可 · [便携目录](D:/FPS3D/_tools/GarmentLab/apps/MaterialMaker-1.8/material_maker_1_8_windows/)  |
| 离线物理 | [Newton 1.9.0](https://github.com/newton-physics/newton/releases/tag/v1.9.0) + [Warp 1.20.1](https://github.com/NVIDIA/warp/releases/tag/v1.20.1) Apache 2.0 主许可 · [独立环境](D:/FPS3D/_tools/GarmentLab/env/drape/)  |
| 权重修补 | [Robust Weight Transfer 1.2.0](https://github.com/sentfromspacevr/robust-weight-transfer/releases/tag/v1.2.0) GPL 3.0 · [本地包](D:/FPS3D/_tools/GarmentLab/apps/RobustWeightTransfer-1.2.0/)  |

## 正式工序

制作新衣物先读[动态分区、解算和性能标准](../../skills/_shared/ue5-clothing-workflow/references/first-person-soft-cloth.md)。从[三款软袖与布摆](../../SourceAssets/Wardrobe20261226/SoftRobeViewR1.md)找接入和回退案例，从[女性蓝袍碰撞优化](../../SourceAssets/Wardrobe20261226/KaitlinHem01.md)找分体型碰撞拟合与同机位计时案例。

已绑定衣物出现异常拆点时参考[分区重建 R01](../../SourceAssets/Wardrobe20261226/PanelRetopo.md)。需要收尾检查时，先用 [run.ps1](Wardrobe20261226/SoftClothCloseout/run.ps1) 的 Mesh 模式回读，再用同目录的 `read_tags.py --take <同批名称>` 与 `report.py <批次目录>` 汇总实际分段与贴图。用 `wire_report.py <联机用例目录>` 核对角色绑定。复盘历史用例时，第二个参数可以传入与该次散列一致的历史装备表。

修女配方有统一入口 [make_garment.ps1](make_garment.ps1)。在 PowerShell 7 从工程根运行下列命令会依次生成缝合与高模、游戏重拓扑、精绑与湿旧三批输出。后两段直接读本次上游输出，无需从 trash 取回旧整身成品。只做制版和高模可改用 `-Through Sewn`，只做到游戏网格可用 `-Through Retopo`。脚本不渲染、不导入 UE，也不覆盖正式版。

```powershell
& ./Tools/GarmentLab/make_garment.ps1 -Through Bound
```

1. [纸样、实缝、VBD 和高模](DrownedNunR3/README.md)。从实模截面起版，把 FashionCraft 求解后的缝边和形变传给显示面。版型和人台更新时调整对应角色的数据及配方。Material Maker 织纹和授权扫描分别承担编织结构与真实表面细节。
2. [整身游戏重拓扑](DrownedNunR4/README.md)。基于高模与低模各自的面角坐标系重烘法线。维持裁片边界、轮廓、握持区和关节环线。
3. [最终骨架、权重和湿旧](DrownedNunR5/README.md)。按任务导出衣料图集、分层绑定和设备所需级别。接入时区分运行贴图与美术端点。
4. [UE 披挂和材质](../Monsters/DrownedNun/VisualR12/README.md)、[死亡沉降](../Monsters/DrownedNun/WardR14/README.md)与[运行时 LOD](../Monsters/DrownedNun/CloseoutR15/README.md)。部署必须保留骨架、模拟槽与材质用途，保护 LOD0。

这些配方是角色级实现。先在新的 Work 批次制作，按需恢复上游输入，不回写认可母版。旧试衣入口、单层 XPBD 试制品和仅供历史审片的对照不作为默认制作流程。玩家的腰臀、裤靴、背包、原生手臂和镜像继续按各自适配要求处理。
