# 秋林飞雉 · 可拆卸导轨与战术挂件座

## 版本 Fittings_R1

[装配母版](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/AutumnPheasant_20261227/Fittings_R1/AP725_Fittings.blend) · [动作母版](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/AutumnPheasant_20261227/Fittings_R1/AP725_Fittings_Motion.blend) · [装配审阅页](F:/FPSGAMEData/ArtReviews/Weapons/AutumnPheasant_20261227/Fittings_R1/Review.html) · [换弹视频](F:/FPSGAMEData/ArtReviews/Weapons/AutumnPheasant_20261227/Fittings_R1/AP725_Reload.mp4)

基于 R6 的装配母版与 Motion_R4 的动画副本在 Blender 5.1 中独立保存。两者默认搭配 RD-01 红点与 BL-01 赐福镭射。上座沿原模型瞄准肋布置，双箍座在护木前方提供一个底部挂件位。烤蓝、银色金属、香槟金嵌线及阴刻采用新建的 Blender 材质，保留雕花、原枪贴图、原附件材质和 UV。原母版、游戏物品表和 UE 包保持原状。

## 在 Blender 中换装

选中场景里的 `00 • 725 | 配件切换`，进入物体属性下的自定义属性。上座和下座分开切换。数值 0 拆下该套，1 留空座。

| 值 | Optic | Device |
|---|---|---|
| 2 | RD-01 红点 | FL-01 手电 |
| 3 | HX-10 全息 | RL-01 红色镭射 |
| 4 | EOTH 全息 | BL-01 赐福镭射 |
| 5 | PX-20 棱镜 | |
| 6 | KV 四倍镜与专用过渡座 | |
| 7 | VX-16 变倍镜 | |
| 8 | TX800R 热成像 | |

动画版默认预览第 572～788 帧。取消时间轴预览范围后可查看所有原动作。第 348、572、996、1168 帧分别为逐发、双发、单发快装与双联快装起点。原第一人称相机名为 AP • Eye，本次展示另用了跟随机匣的外拍相机。上下座、附件、配件标记点均跟随 `tag_barrel_attach`，经 `j_barrel` 与枪管同步。根据原动画四段装填中的手部轨迹前移上座，保留原装填动作曲线。现阶段为游戏展示模型。瞄准视线、变倍、发光与实际射击逻辑留在 UE 接入阶段。

## 复作顺序

- `loc.py` 定义原始模型来源。Blender 在本目录运行 `read_models.py`、`surfaces.py` 读取源附件和局部标记。KV 直接从正式项目的 `SourceAssets/SVCHScopeUniversal20261019/Exports/SM_KVScope_Common.blend` 对象库装入。需要调整让位时运行 `reach.py` 生成动画中手和弹壳的轨迹参考。
- `metals.py` 负责底座造型，`pieces.py` 负责附件适配。静态与运动场景均由 `master.py` 建立，采用 Blender 原生驱动。发布源含独立选件、材质及坐标记录 Fittings.json。
- `review.py -- main options motion` 渲染正式画面。运行 `sequence.py` 输出动作序列，再用 Python 的 `encode.py` 生成 MP4。工作目录为 `Work/AutumnPheasant_20261227/Fittings_R1`。正式版本使用 `publish.ps1` 发布，已有同名产物时停止以保留原件。
