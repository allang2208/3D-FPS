# 十二芯探照灯 · 灯头与建造预览 R3

`VM-DEFENSE-SL12-R03` 接续 [R2 恢复记录](LodRestore-20270102.md)。本次只替换 [灯头和整灯预览](F:/FPSGAMEData/Content/WorldGeneration/TemperateHills/HighVillageDefense/Searchlight12/) 两个网格。独立底座和转架、光束、材质、建造卡片、碰撞设置、脚本行为、数值与网络逻辑均沿用原件。

## 模型与分区

- [V1 可编辑母版](F:/FPSGAMEData/ArtProduction/SourceAssets/Items/Searchlight12/20261212-V1/Searchlight12_Master.blend)保留独立灯杯、玻璃、护网、壳体、把手、防尘盖和控制器。游戏重建读取该源的 TILT 部件及 R2 认可筛选规则，不读取旧导出缓存。
- [R3 游戏版 Blender 工程](F:/FPSGAMEData/ArtProduction/SourceAssets/Items/SearchlightRetopo-20270102/SL12Game.blend)默认显示俯仰灯头，隐藏整灯预览以避免重叠。预览保留底座和转架原来的 56,524 面，并用同源灯头组合。枢轴高度保留 36.4 cm，光轴为 UE +X。
- 十二只反光杯按裁边角点重新取样，保留外壁、亮边及曲面剖面，沿原角法线恢复高光。杯口金属线沿原中心线重采样。通风窗后保留 320 个六角开口，线材改用双坡脊面。保留 LED 面和透明盖板原件，不加图集。六种原材质与 R2 的逐面主平面 UV 规则不变。
- [581 个源部件的处理记录](F:/FPSGAMEData/ArtProduction/SourceAssets/Items/SearchlightRetopo-20270102/components.json)按部件记录双向顶点到表面距离，最大约 0.401 mm。反光杯最大约 0.258 mm。超出 0.41 mm 的十件保留原 R2 几何。距离为离散几何取样，不代表逐像素误差。
- 两包均为可移动或预览用途，含透明盖板，采用传统 LOD。未开启 Nanite。四档屏幕尺寸保留 1、0.55、0.25、0.10。

## 正式保存的三角面

| 网格 | R2 四档 | R3 四档 | 原简单盒 |
|---|---|---|---|
| 俯仰灯头 | 202,063 / 58,598 / 15,154 / 3,234 | 118,634 / 40,928 / 11,508 / 2,492 | 5 |
| 整灯预览 | 258,587 / 74,991 / 19,394 / 4,138 | 175,158 / 60,429 / 16,990 / 3,678 | 11 |

## 制作与恢复

从 FPSGAME 工程根运行以下命令，目的地必须是新的 Work 子目录。需要 Blender 5.1.2 及带 NumPy 的 Python 3.11。

```powershell
$job = Join-Path $PWD ("Work/SL12-" + [guid]::NewGuid().ToString("N"))
python -B -X utf8 Tools/AssetHygiene/SourceConsolidation/SearchlightRetopo/rebuild.py $job
```

[制作脚本](../../Tools/AssetHygiene/SourceConsolidation/SearchlightRetopo/author.py)在独立 Blender 进程生成灯头和整灯，不渲染、不改原件。[复取程序](../../Tools/AssetHygiene/SourceConsolidation/SearchlightRetopo/rebuild.py)在制作进程退出后比对已登记两份 FBX 与新结果。两份定稿的 22 组数值数组、几何、法线、UV、材质链接与元数据一致。

[UE 候选制作](../../Tools/AssetHygiene/SourceConsolidation/SearchlightRetopo/author_ue.py)读取正式位置的 R3 FBX，在独立空宿主中复制两份网格和六个材质输入，用新的 LOD0 派生另外三档，保留原材质和碰撞。使用 [V4.2](../../Tools/Build/README.md) 完成候选、切换和正式回读。[原批次入口](../../Tools/AssetHygiene/SourceConsolidation/SearchlightRetopo/package.ps1)只供本次受保护的发布，不可在新批次直接重放。新修订须使用新编号重新登记输入和归档。

[正式回执](F:/FPSGAMEData/ArtProduction/StorageLayout/SlingStationLight-20270102-01a2cd38/VM-DEFENSE-SL12-R03/Release.json) · [Y 盘恢复卷](Y:/备份/FPSGAME_SearchlightRetopo-20270102/)。Baseline 保留原包和制作资料，Approved 保留 R3 成品及配方，按各自 manifest.json 和 verified.json 核对。未进行游戏、画面或性能实测。
