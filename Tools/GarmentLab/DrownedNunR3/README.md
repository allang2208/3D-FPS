# 溺亡修女 R3 · 实缝、叠穿、雕刻与 PBR 交付

[统一制作入口](../README.md) · [最终版本和恢复输入](../../../SourceAssets/DrownedNun/Final_R16.md)

以保留的人体、量体数组、起版 fcraft 和分件坐标为输入。面料读取已授权的 ShadowWidow 扫描源。默认用 [make_garment.ps1](../make_garment.ps1) 的 Sewn 阶段。单独手动运行脚本时选择新的批次名。旧整身与审片已经归档。

## 版型与几何如何传递

1. [muslin.py](muslin.py) 用实模截面起装，保留原始人体，另建服装人台。初缝人台不含双臂，避免起缝时被手臂堵住。Newton 使用含双臂的人台。
2. [draft.py](draft.py) 输出真实厘米纸样、纱向、缝段、边序映射和材质，生成可供 FashionCraft 导入的工程。[fc_api.py](fc_api.py) 仅使用本机 CLI 的标准输入输出。引擎从原始纸样重新三角化后，[arrange.py](arrange.py) 保留同一三角化、原长和缝线图，安排内外裙与衣身。双袖、头纱、披肩和其余附件在分件支模上起缝。缩小腰侧固定范围，沿椭圆等弧长定位肩颈，每个帽顶裁片分担弧长。
3. 读取[缝合原件](F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/DrownedNun/Garment_R3/Pattern/Habit_R3.fcraft)中实际求解的位置缓存。[transfer_sewn.py](transfer_sewn.py) 将纸样节点按材质坐标映射回显示网格，合并同缝边坐标。裙身采用实际落布位移，支模件将求解位移变换到人体局部切线框架。对领口、腰围、前襟及拖尾做受限的造型修正。原始分件 OBJ 保留在 Pattern，最终穿衣体请使用 Export 中的 GLB。
4. [vbd.py](vbd.py) 将两层裙身、双宽袖及两层腕口、头纱、披肩和上身一起放入一个 VBD 求解场，含地面、人台、顶点对三角形和边对边接触。衣身、衬袖作为约束面，六个活动面分别定形。缝后和落布结果分开，求解历史属于阶段诊断。使用 [tailoring.py](tailoring.py) 把位移场和造型变形结合，单独修复层间余量、折返和破损边缘，再调用 [foundation.py](foundation.py) 中的分区补权。
5. [dress.py](dress.py) 按显示面采样佩饰、包边与刺绣，输出带裁片 UV 的控制母版。[loft.py](loft.py) 将各块分别高密度细分和位移雕刻，保存含 UV 的高模 PLY 和切线投射数据。烘焙使用显式对应 UV，不跨层寻找最近面。[occlude.py](occlude.py) 在同一模型上烘焙近距离遮蔽。
6. [surfaces.py](surfaces.py) 读入两套原生 4K 织物、Material Maker 原生 weave_random 节点、高模对应面和局部遮蔽。[linen.frag](linen.frag) 输出经纬、受力短褶、缝线、干湿端点、污垢及磨损。综合烘焙后重新封装 Blender 和 GLB 并独立派生 FBX。Blender 的 glTF 导出器对合并贴图提示共用首个采样器，各输入采用相同的平铺和插值设置。
7. 美术审片使用 [studio.py](studio.py) 从已保存母版渲染。三面同棚图使用真实网格实例。环绕通过相机运动展示定形结果。这里只交付服装离线造型及试衣蒙皮，未交接 UE 实时求解、动作、持盆、联网或游戏验收。
