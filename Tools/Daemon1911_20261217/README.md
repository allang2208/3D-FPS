# 9mm Daemon · 项目 M1911 外观与分件 R1.1

2026-12-17 · [制作目录与功能索引](../../Docs/Production/README.md) · [标准 GMod 工作流](../../skills/ue5-gmod-workflow/SKILL.md) · [原枪制作源](../../SourceAssets/M1911RearRain20260913/README.md)

## 外观审片 · R1.1

[主视图](F:/FPSGAMEData/ArtReviews/Weapons/Daemon1911_20261217/Exterior_R1/D9_Hero.png) · [另一侧](F:/FPSGAMEData/ArtReviews/Weapons/Daemon1911_20261217/Exterior_R1/D9_Reverse.png) · [正侧图](F:/FPSGAMEData/ArtReviews/Weapons/Daemon1911_20261217/Exterior_R1/D9_Profile.png) · [握片](F:/FPSGAMEData/ArtReviews/Weapons/Daemon1911_20261217/Exterior_R1/D9_Grip.png) · [照门与击锤](F:/FPSGAMEData/ArtReviews/Weapons/Daemon1911_20261217/Exterior_R1/D9_Rear.png)

本次用 Blender Cycles 直接渲染。首轮看到 R1 套筒缺少标记，木握片出现了原本属于弹匣的 9 MM 印记。烘焙器曾缓存前一轮几何的部件编号。现改为每次读取最终布局的编号，重烘四套贴图，避开抛壳窗摆放背面小字。保持几何、UV、骨架和分件不变。保留[原始 R1 母版](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/Daemon1911_20261217/Model_R1/D9_1911_Master_R1.blend)。未改游戏资源。使用脚本 exterior.py 并传参 `-- final --rebake Hero Reverse Grip Profile Rear` 可从工作目录的修正版母版重出上述角度。

## 可用文件

[Blender 母版](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/Daemon1911_20261217/Model_R1_1/D9_1911_Master_R1_1.blend) · [独立 PBR 模型](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/Daemon1911_20261217/Model_R1_1/Exchange/D9_1911_PBR.glb) · [骨骼 FBX](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/Daemon1911_20261217/Model_R1_1/Exchange/) · [贴图](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/Daemon1911_20261217/Model_R1_1/Maps/) · [分件记录](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/Daemon1911_20261217/Model_R1_1/Rig.json)

按用户选择，沿用项目 M1911 的握把轮廓、握点、主体和骨架基准。现役单持源为 `/Game/Weapons/M1911/RearFinish20260913/SK_M1911_Manny` 对应的可编辑母版。新外观以发蓝钢、油浸胡桃木、深色小五金、少量黄铜和陶瓷构成。前部切槽、消光顶棱、扳机减重孔、后照门、准星、击锤防滑纹、保险压纹、握片嵌章、螺钉衬圈与弧形底托使用几何。木纹、双菱格、侧面原创新刻字、拉丝、手触磨亮和微细划痕由物体坐标与烘焙遮罩生成。

主枪 69,348 个三角面，140 个可编辑对象，18 组刚性权重。另有备用弹匣 15,438 个三角面、独立展示弹 1,440 个三角面。三项合计 86,226 个三角面，未含手臂。FBX 分别合并同一物体的零件，保留骨骼通道。主枪有 4 个材质槽，备用件复用弹匣图集。GLB 为静态主枪，便于单独查看外观。

| 4K 图集 | 含义 | UV 岛面积合计 | 近似像素 / 毫米 |
|---|---|---:|---:|
| Crown | 套筒、枪管与机械瞄具 | 67.5% | 14.6 |
| Chassis | 枪架、击锤与操控件 | 73.2% | 14.7 |
| Walnut | 木握片、镶嵌与螺钉 | 75.5% | 26.0 |
| Magazine | 弹匣、底托、托弹板与展示弹 | 80.4% | 21.3 |

每组保留 BaseColor、ORM、NormalGL、NormalDX、Height、WS1 共六张图。底色采用 sRGB，其他数据按线性读取。ORM 依次为环境遮蔽、粗糙度和金属度。WS1 依次为凸边、凹腔、遮蔽、暴露度。高度为 16 位，0.5 中性，已将细节合成到法线。Blender 内嵌 GL 法线与底色、ORM。UE 使用 DX 法线，避免重复翻转绿通道或重复叠加同一高度。UV 数据来自制图时的独立岛面积，弹列实例和备用匣复用同一份 UV，未做额外验收。

## 拆分与动作交接

[组件绑定表](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/Daemon1911_20261217/Model_R1_1/SourceMotion/ComponentMap.json) · [原始映射](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/Daemon1911_20261217/Model_R1_1/SourceMotion/study.json) · [部件活动](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/Daemon1911_20261217/Model_R1_1/SourceMotion/mechanism.json) · [后锁层](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/Daemon1911_20261217/Model_R1_1/SourceMotion/layer_split.json)

用户提供的 Workshop 3529260905 对应 `mg_iw9_mike2011`，默认 `models/fritz/weapons/mike2011/vm_iw9_mike2011.mdl`，MDL 49，209 根骨，68 个本地序列，96 个输入记录。范围为部件拆分依据，未把 GMod 网格、手套或旧 P9 动作并入新枪。

| 源动作部件 | 当前目标 | 交接处理 |
|---|---|---|
| `j_slide` / `j_barrel` / `j_hammer` | `WPN_Slide` / `WPN_Barrel` / `WPN_Hammer` | 保持独立。末发含 `empty_offset`，其静态输入 63 与 65 同时改变这三件，不能只看单条记录的运动量。 |
| `j_trigger` / `j_safety` | `WPN_Trigger` / `WPN_Safety` | 扳机与拇指保险分开。握把保险由原固定枪架权重解耦到 `D9_GripSafety`，预留单独姿势。 |
| `j_mag1` / `j_mag2` | `WPN_SOCKET_Magazine` / `D9_MagazineB` | 两条轨均有独立运动。按源帧判断主次、同屏和离场。B 与 A 同尺寸、同一绑定基准，B 有独立托弹板和顶弹。 |
| `j_ammo_01` | `D9_DisplayRound` | 检视和空仓换弹有独立变换。作为可选展示物体，保留每只弹匣的顶弹控制。按可见性事件决定启用哪一个。 |
| `j_ammo_02…08` / `j_follower` | A/B 顶弹、各自 6 个弹列控制和托弹板 | 标准弹匣模块的网格分组。保留展示弹与匣内弹列的区分。观察孔后可逐层切换，托弹板复位偏移量记录在 Rig.json。弹列数量只为外观服务，不设定玩法容量。 |
| `j_magrelease` / `j_slidestop` | `WPN_MagRelease` / `WPN_SlideRelease` | 保留现有分件。当前记录内未发现超出阈值的局部运动。后续仅按有效驱动、事件或用户选定的接触修正制作。 |
| 两个未命名散列骨 | 待确认 | `bone_fe0c4e40` 在检视等片段有局部旋转，`bone_60f0ddf2` 在部分快速换弹分支活动。主模型 VVD 显示前者覆盖握把后端，后者覆盖横向小杆。握把保险和解脱杆是对应候选，尚未应用动画绑定。 |

**拆分结论**　标准分支当前无需继续切开主枪。照门、准星和嵌件跟随宿主，保留编辑对象即可。备用弹匣和展示弹在 Blender 中默认关闭对应集合，交换时使用各自独立的 FBX。未设置动作之前，三份文件共享绑定位置，不能全部同时显示。保留原 108 根骨的父级和绑定矩阵，另加 20 个控制或参考点，包括枪口与瞄具的视觉定位。后续重定向按目标骨与父级空间计算，不能直接照搬源位移。

## 制作与恢复

原始几何沿用项目 [Xeradev M1911 来源记录](../../SourceAssets/M1911P9Retarget20260913/CREDITS.md) 与 [Hero 加工记录](../../SourceAssets/M1911Hero20260913/CREDITS.md)。原包和既有模型的许可随来源保留，本轮没有核实外部发行权。现役武器、手模、已保存动作、游戏逻辑和玩家存档未改。

- 制作脚本从本目录定位工程和 `Work/Daemon1911_20261217`。恢复成品直接使用 Model_R1_1。制作缓存可由原枪、GMA 和脚本重建。Python 3.11 使用 NumPy、SciPy、Numba、OpenCV、Pillow，Blender 5.1 后台运行。
- 在工程根使用标准 `Tools/GModMotion/study.py`，指定上述类和原包，输出到 `Work/Daemon1911_20261217/GMod`。再用 Python 运行 `parts.py`、`layerplan.py`、`component_map.py`。
- Blender 后台依次运行 `source.py`、`bind.py`、`sculpt.py`、`unwrap.py -- --tight`。再用 Python 依次运行 `relief.py`、`bake.py`。最后用 Blender 后台运行 `publish_model.py`，用 Python 运行 `archive.py`。每次重排 UV 后要重烘全部对应贴图。
- 本阶段交付外观、骨架与分件。已出 Blender Cycles 外观渲染。尚未做 V9 手部重定向、UE 导入或游戏验收。
