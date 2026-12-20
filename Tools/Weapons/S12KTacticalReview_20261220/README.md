# S12K 双侧战术挂件与护木检查 R1

本页为变更前记录。后续版本见 [双侧短轨与五款握把 R3](../S12KDirectFit_20261220/README.md)。

2026-12-20 · 原厂枪身。检查沿用 M16、A762 的装配检查方式。当前配置能加载左右两套挂件，模型的接触面和无前握把时的手部空间需要调整。

[双侧装配与手部交叉](F:/FPSGAMEData/ArtReviews/Weapons/S12KTacticalReview_20261220/S12K_Rails.png) · [夹座与握把](F:/FPSGAMEData/ArtReviews/Weapons/S12KTacticalReview_20261220/S12K_Contact.png) · [逐项数据](F:/FPSGAMEData/ArtReviews/Weapons/S12KTacticalReview_20261220/measurements.json) · [位置试排](F:/FPSGAMEData/ArtReviews/Weapons/S12KTacticalReview_20261220/trial.json)

## 现用结构

[GunsmithSystem](../../../Source/FPSGAME/Weapons/GunsmithSystem.cpp) 将共用赐福镭射并入战术位，再为 S12K 建立副槽。按 [RedLaserSeats](../../../Source/FPSGAME/Weapons/RedLaserSeats.inl) 的 SAIGA12K_1、SAIGA12K_2 取实例。[TacticalDeviceComponent](../../../Source/FPSGAME/Weapons/TacticalDeviceComponent.cpp) 使用各自烘焙位置和 WPN_root 下的 0.01 缩放。实际护木两侧有防滑纹和边框，无独立的侧挂齿轨。顶部是瞄准条，与两处战术挂点无关。

| 设备 | Ⅰ 向内首次接触 | Ⅱ 向内首次接触 | 无握把左手交叉帧数 Ⅰ / Ⅱ |
|---|---:|---:|---:|
| RL-01 红色镭射 | 0.021 mm | 0.026 mm | 40 / 31 |
| BL-01 赐福镭射 | 0.330 mm | 0.391 mm | 40 / 27 |
| FL-01 战术手电 | 0.407 mm | 0.407 mm | 38 / 31 |

六个夹座在现位置都没有与枪身相交。红色镭射最近处几乎贴住，但两侧距离护木 0.12 mm 以内的投影面积各仅约 11 mm²。三种设备均缺少完整承托。六个 Emitter 和 AimGuide 均存在，中心射线向前，未击中所测前段。未作地图内光效检查。

## 左手和前握把

- 无前握把时取裸手待机、瞄准首帧各一帧和战术冲刺进、出各 93、97 帧，共 192 帧。六个位置在待机、瞄准及松手回握部分帧均与手部相交。红色区域为交叉三角面的透视标记，不代表整片体积穿入。
- 双挂 9 种几何组合、设备与五款握把的 30 种配对均未检出相交。四款普通前握把分别取待机、瞄准、冲刺进出共 28 个姿势。人体工学握把取共振 R2 的 8 个接触姿势及相应手套与裸手模型。上述采样中未发现手部与挂件相交。
- 五个握把的顶座均与护木存在几何重叠。沿竖直方向试移到分离边界，人体工学约 1.68、45° 侧倾和垂直各 5.50、战术垂直 8.57、棱镜阻手器 7.84，单位均为游戏模型毫米。包含内部嵌合，不能直接作为可见穿模深度或握把整体下移量。

## 建议与试排边界

保留双侧槽位和原有左手姿势。护木两侧前端各做一段随形短轨，保留中央防滑区。设备主体向前错开左手，将夹座向设备尾端收回，使接合位置仍留在护木上。未装配时可隐藏对应侧的附加轨。底部握把局部修顶座，保留抓握面与手腕位置。

为判断空间可行性，试排仅平移现有挂件外壳与旧座，未改变方向和手部轨迹。六处在同样 192 帧中均不再与左手相交。因旧座会越过护木前缘，不能把试排坐标直接作为安装结果。未建新夹座，未检查新轨的最终手套余量、换弹或检视全过程。

## 来源和复做

在 [独立目录](F:/FPSGAMEData/ArtProduction/S12KTacticalReview_20261220/) 中保存输入快照与记录，工作文件在 D:/FPS3D/FPSGAME/Work/S12KTacticalReview_20261220。通过 read.ps1 读取 12 份现用网格 LOD0，前段与护木共 30,492 个制作源顶点和 UE 网格对齐，最大偏差低于 0.001 mm。手部使用 Game07 的压缩轨道与现用 R2 人体工学关键姿势。20 个非人体工学动作输入包与各自发布散列一致。

按 read.ps1、prepare.py、Blender 5.1 后台 contact.py、trial.py、Python review.py 的顺序复做。接触使用 BVH 三角面相交和二分试移，间隙图在 0.25 mm 网格采样。未改正式模型、挂点、动作、材质或枪匠设置。未启动 PIE，正式资产沿用当前版本，无需回退。
