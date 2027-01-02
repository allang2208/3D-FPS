# 药瓶母版和装配重建

对应 IT-POT-BASE-R01 与 IT-POT-BODY-R01。两项使用同一入口，[共用母版清单](../BASE/inputs.json)和[装配清单](inputs.json)按 SHA-256 限定输入。请在 FPSGAME 工程根用 Python 3.11 和 NumPy 运行。需要本机 Blender 5.1.2。每次选择尚不存在的工作目录名。

~~~powershell
python -B -X utf8 Tools/AssetHygiene/SourceConsolidation/PotionCloseout/BODY/rebuild.py trial LocalProof01
python -B -X utf8 Tools/AssetHygiene/SourceConsolidation/PotionCloseout/BODY/rebuild.py official LocalReadback01
~~~

输出在 Work/PotGeo-01a2cd38 下的独立子目录。两个模式都先用四档瓶型剖面、材质参数和制作脚本重新生成高模、三档游戏模型、锚点、软木贴图、凸包和各分件。Blender 对边的枚举顺序会影响六棱瓶倒角，因此先从获认可的四份编辑母版读取边序。每个新多边形推导出的边集须与原件相同，顶点、面、UV 和材质均由参数生成。

trial 用新建的四份母版驱动 V2。official 再从正式入口取四份可编辑母版到另一个空目录，按同一 V2 脚本重建五套装配。净心瓶使用特级瓶供体。V2 只生成四档瓶的 Shell 和 Closed、净心瓶的全部四件。四档的 Liquid 和 Stopper 仍从 BASE 取用。素材按制作脚本限定为五张默认腰封底色图，其余腰封变体由 LABEL 项负责。

[高级瓶接缝标定](high_bevel.json)来自定稿 Shell 和 Closed 第一套 UV。六棱瓶倒角的浮点舍入末位会影响接近退化的 UV 三角形方向。每个坐标只留单精度尾数最低三位，不能由此还原坐标。导出前，在角点数和顶点指纹一致的工作网格上，从当前求值结果中找到最近的对应末位值。调整最多跨三个相邻单精度值，且绝对改变量不大于 0.00000025。整套 UV 指纹必须与定稿完全一致，然后由 Blender 重算切线。该标定不含几何、完整 UV、切线或材质，不改写可编辑母版。生产进程不读正式 FBX 或历史卷。输入有意改变时应另立修订，原清单不会自动接受新值。

生成进程退出后，另取正式场景副本核对作者数据、抓握锚点和材质。逐个核对 FBX 连接、材质槽、顶点、碰撞体、法线、切线和 UV。铆钉面序和 UV 共享索引可能变化，按有向面和展开角点核对。GLB 比较材质、内嵌图像和展开三角形。BASE.json 与 BODY.json 分别记录原始哈希、重建哈希、数组比较与最大偏差。profiles.json 为场景细项。保留原始导出文件，重建文件可能有二进制重序或浮点差异。本工具不启动 UE，不替换正式资产。
