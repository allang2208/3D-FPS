# 赤脊防滑纹

随传说枪身图纸解锁，可安装在原厂、霰弹手炮和金色子弹三款枪身上。腰射散布 -15%，换弹速度 -15%，空仓和普通换弹时长均乘 1/0.85。原厂和金色子弹使用独立贴合网格，手炮在原有掌托上切换材质。

保留三个握把可编辑场景、两份 FBX、四套 4K 贴图和图标。握把轮廓和曲面分别取自原厂与金色子弹基准。依赖原厂 RefExport、金色子弹 BakedMaster、Model_R6 的 geo0.npy、mat0.npy、Game_R1 基础贴图及 Game_R6/F 合并网格。依序使用 Blender hosts.py、Python finish.py、panels.py、inlay.py 和 Blender render.py。icons.py 读取 GripIcon.png。发布由 import_grip.py 和 publish.py 处理，执行前指定独立批次并使用工程队列。
