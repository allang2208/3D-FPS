# 小肉块和大肉排的篝火分支

`CF-MEAT-R01` 使用四个现役 `WildlifeLoot20261207` 编辑工程和原制作用的 `export_lods` 函数。生肉供体沿用 WL-TROPHY-R01，其中烤大肉排也用于 CK-BENCH-R01。本入口不发布掉落或修改皮革，旧版鹿、猪、狐狸肉仅按原代码登记存档映射。

在 FPSGAME 工程根目录以 Python 3.11、Blender 5.1.2 运行。每次使用不同的新目录名。

~~~powershell
$tool = 'Tools/AssetHygiene/SourceConsolidation/CampfireFoodCloseout/MEAT/rebuild.py'
python -B -I -X utf8 $tool trial NewMeat01
python -B -I -X utf8 $tool official NewMeat02
~~~

[输入清单](inputs.json)核定四份母版、Blender 和制作程序。生产进程只取可编辑场景，实际计算三档网格。保存的场景带有后续拍摄图标的环境照明，模型导出阶段按原脚本恢复无背景世界，避免把图标环境光写入 FBX。正式工程及场景不变。生产结束后才比较定稿导出与贴图。12 份 FBX 中的 108 组数值数组和结构逐项吻合，排除序列号、时间、图像根路径等。四个源文件内嵌的 12 张贴图与正式贴图逐字节一致。

临时输出在 `Work/RoastMeat-01a2cd38`。长期入口为 `F:/FPSGAMEData/ArtProduction/SourceAssets/Items/WildlifeLoot20261207/`，游戏内沿用 `/Game/Items/WildlifeLoot20261207`。不从工作目录、旧档或归档读取。
