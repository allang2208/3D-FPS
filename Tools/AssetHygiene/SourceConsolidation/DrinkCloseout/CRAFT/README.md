# 大力士精酿复建

项目 `IT-DRINK-CRAFT-R01` 以 [输入清单](entry.json) 记录 `SourceAssets/DalishiCraft_20261202` 内的原配方和 `DalishiCraft_Master.blend`。与 [冲天入口](../SPIRIT/README.md) 共用 `SPIRIT/pipeline.py`、`SPIRIT/worker.py` 及 `SPIRIT/compare.py`，两者按目录相邻排放，恢复本项时一并取回这三份脚本。运行环境为 Python 3.11.5、NumPy 2.4.6、Pillow 12.3.0、Blender 5.1.2 与现有 Windows 字体。进入 FPSGAME 根目录后，每次使用未占用的新批次名。

~~~powershell
$script = 'Tools/AssetHygiene/SourceConsolidation/DrinkCloseout/CRAFT/rebuild.py'
python -B -I -X utf8 $script trial Can02
python -B -I -X utf8 $script official Can02
~~~

两次均运行 `make_dalishi_textures.py` 重新生成 6 张罐身和盖面贴图，使用 `author_dalishi_craft.py` 的三材质槽模型和 12 边 UCX 导出器。试制从参数生成罐体、拉环及底盖。复取另起空目录打开现役母版，保持原材质和 UV。作者工程在厘米导出后转回米保存，再次换算会积累舍入误差。复取时先按原配方得出换算前的顶点，模拟原换算后，要求每个顶点、面和材质索引均与母版严格相等，才为导出副本恢复首次换算前的坐标。保持罐高 15 cm、握点 8.9 cm，不回写母版。

`Work/DrinkSC-01a2cd38/<批次>/CRAFT/<阶段>/evidence.json` 保存两次各自的访问记录及几何、材质、单位和图像摘要。以定稿 FBX 为对照时，排除生成时间和内部 ID，按实际对象连接和全部数值数组比较。生产不读取原 FBX、旧宿主及归档。不重新渲染背包图标，不运行 UE。
