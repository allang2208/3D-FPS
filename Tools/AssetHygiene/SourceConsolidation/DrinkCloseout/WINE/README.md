# 白非红酒制作入口

对应 `IT-DRINK-WINE-R01`。保留高肩酒瓶、庄园酒标、锡封、软木塞及液面。整瓶 13,328 个三角面，瓶身高 27.6 厘米，握持点高 22.8 厘米。正式静态网格在 `/Game/Items/Consumables/BaifeiWine_20261202`。

从 FPSGAME 工程根运行，使用 Python 3.11、NumPy 2.4.6、Pillow 12.3.0、Blender 5.1.2 和 Windows 已安装字体。每次另选新批次名。脚本按 [entry.json](entry.json) 核定正式输入及工具指纹，若修改源文件或工具，请先核定新的认可版本。

```powershell
$tool = 'Tools/AssetHygiene/SourceConsolidation/DrinkCloseout/WINE/rebuild.py'
python -B -I -X utf8 $tool trial FreshA
python -B -I -X utf8 $tool official FreshB
```

- `trial` 用[原制作脚本](../../../../../SourceAssets/BaifeiWine_20261202/author_baifei_wine.py)的建模段从空场景重建瓶身、封口、液体及整瓶，保存一份可编辑工作工程。它不加载原有网格。
- `official` 另取[定稿生产母版](../../../../../SourceAssets/BaifeiWine_20261202/BaifeiWine_Authored.blend)到新目录，禁用自动执行，使用内嵌贴图。原版先导出网格，再布设摄影棚环境保存。此处仅在私有副本内解除摄影棚环境，恢复导出时的材质环境色。两条路线沿用原脚本的厘米换算、坐标轴、材质槽和 UCX 碰撞生成。
- 两轮均用[贴图配方](../../../../../SourceAssets/BaifeiWine_20261202/make_baifei_textures.py)重新生成 6 张纹理，核对像素、文件 SHA-256 与内嵌图像。制作进程退出后才读取正式贴图、FBX 及制作清单用于比对。检查四个 FBX 的几何与碰撞体数值数组、层级连接、单位、材质和边界。导出时间、内部随机对象 ID、文档位置不要求逐字节相同。
- 批次位于 `Work/DrinkBW-01a2cd38/WINE-<批次名>`。其中 `evidence.json` 是本次回读明细，保留两个阶段的正式回执后，工作目录不作为下次制作输入。避免引用旧导入宿主、备份和 trash。未重渲染图标，未启动 UE 或更改正式游戏包。
