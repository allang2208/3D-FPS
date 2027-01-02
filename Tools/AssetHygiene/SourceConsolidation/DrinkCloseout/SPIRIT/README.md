# 冲天白酒 V2 复建

项目 `IT-DRINK-SPIRIT-R01` 使用 [输入清单](entry.json) 限定 `SourceAssets/Chongtian_20261202` 中的脚本与两份作者文件。以 `Chongtian_Master.blend` 为现役可编辑入口。作者脚本还会保存 `Chongtian_Authored.blend`，两份工程均核对对象、层次、变换、顶点、面、UV、材质槽和图像关系。保留原作者工程与发行分件。

从 FPSGAME 根目录用 Python 3.11.5、NumPy 2.4.6、Pillow 12.3.0、Blender 5.1.2 和现有 Windows 字体执行。每次用未占用的批次名。

~~~powershell
$script = 'Tools/AssetHygiene/SourceConsolidation/DrinkCloseout/SPIRIT/rebuild.py'
python -B -I -X utf8 $script trial Bottle02
python -B -I -X utf8 $script official Bottle02
~~~

- 两次均在新的工作目录用 `make_chongtian_textures.py` 从头生成 15 张 PBR 及粗糙度贴图。试制按 `author_chongtian.py` 的参数生成完整场景，复取直接打开另取的定稿母版并将纹理指向当次生成目录。两条路径均通过原导出函数生产 Shell、Cap、Liquid、Full、Ribbons、BodyOnly 六份 FBX。
- 四个丝带零件归属于 `Empty_RibbonMount`，挂点距瓶底 17.75 cm。独立丝带和不含丝带的瓶身保留单独入口。导出时将世界变换烘入临时分件，保持原点、厘米换算和碰撞体。
- `Work/DrinkSC-01a2cd38/<批次>/SPIRIT/<阶段>/evidence.json` 记录制作文件访问、脚本摘要、场景属性及逐个 FBX 数组。先关闭生产进程，再与正式源对照。FBX 比较层级、连接、材质、碰撞、长度单位、坐标轴与所有数值数组，排除文件时间、对象内部 ID 和绝对根路径。14 张 .fbm 内解出的贴图逐一追到各自原图。导出阶段不读取原 FBX、旧宿主或归档。未运行 UE 或渲染图标。
- [pipeline.py](pipeline.py)、[worker.py](worker.py)、[compare.py](compare.py) 供大力士精酿共用。仅在新版本定稿后另行修订输入指纹。
