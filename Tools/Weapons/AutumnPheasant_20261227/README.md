# 725 秋林飞雉 · 当前制作入口

现用枪身 [R6](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/AutumnPheasant_20261227/R6/AutumnPheasant.blend) 与 [Motion_R4](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/AutumnPheasant_20261227/Motion_R4/AutumnPheasant_Motion.blend) 保留。游戏主体见 [Game_R1](Game_R1/README.md)，折开式安装座见 [Game_R2](Game_R2/README.md)，选装件以 [Competition_R1](Competition_R1/README.md) 为准。通用 QR 的默认制作源是 [Core 简化母版](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/AutumnPheasant_20261227/Competition_R1/Source/Meshes/Core/SM_PerformanceStock.blend)。后续配枪保留本枪连接件，复用后托主体。

[归档与恢复](../../../Docs/Publication/AutumnPheasantCloseout_20261229/README.md)列出旧版触发条件、存储位置及恢复入口。下方和分阶段文档保留制作历史。旧版文件、演示影像、截图与回退包可按原路径在此次 trash 清单中查找。

## R3 历史工艺

[可编辑母版](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/AutumnPheasant_20261227/R3/AutumnPheasant.blend) · [原尺寸渲染和 Blender 窗口截图](F:/FPSGAMEData/ArtReviews/Weapons/AutumnPheasant_20261227/R3/) · [4K 贴图](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/AutumnPheasant_20261227/R3/Textures/) · [外形参考 R1](../Lockwood300_Ortho_20261227/README.md)

按原厂三视图做轮廓参考，以金色飞雉、银叶和打蜡胡桃木重制的游戏外观道具。全枪从放样截面、曲面和收尖线条生成。前端、折开内侧均为视觉封底。模型没有真实内部结构，也没有按实物尺寸制作。主场景使用单位化的展示比例。

## 打开和检查

- Blender 5.1 直接打开 `AutumnPheasant.blend`，F12 输出 Cycles 整枪图。工作区默认使用纹理实体模式，切换到材质预览或渲染模式可见蜡层、法线、金属和粗糙度。主材质所用 12 张贴图已嵌入文件，工作室环境随文件打包。
- `01` 集合为分件母版和骨架。另两档在 `03`、`04` 集合中，预设关闭。切换时保持骨架可见，只开启一套网格。母版 217,912 三角面，按原始样条环重新取样的两套展示网格分别为 85,392 和 30,560 面，按材质分为三个网格，保留同一套骨骼权重与图集。不含运行时距离策略。
- 原厂闭合轮廓和新作的二值投影交并比见 `Profile_IoU.json`，侧面 96.12%，顶面 95.84%，正面 93.46%。指标包含装饰轮廓，仅衡量投影面积。R3 调整托底收口、轮廓斜度、顶肋、扳机弧和折开状态下的视觉背板。
- 机械配合按两种普通换弹的首帧、最大折开及末帧检查 LOD0 刚性权重。源轨道直接从本地 GMA 的基础序列读取。MW19 的独立枪管与护木标签归并到新作折开骨。没有复制源网格、手臂、动画库和相机。未合成自动层，未实测手指和套袖。无 UE 导入、物品表、玩法或实机测试。

## PBR 和 UV

木件、五金和浮雕各一张独立的 UV0 图集。三个材质各有 11 张 4096 平方贴图，基础色用 sRGB，其余数据图用 Non-Color。金属度、粗糙度、AO 另提供单通道及 ORM 合图，通道顺序为 AO、粗糙度、金属度。Blender 读取 NormalGL，NormalDX 留给使用反向绿通道的管线。Coat 为表层权重，Height16 为微表面相对高度，Curvature 为明暗起伏辅助蒙版，MaterialID 标记材质分区。立体浮雕使用实际几何。AO 使用 Embree 24 路半球取样。

`Charts.json` 中 coverage 表示 4K 采样中心命中比例，summed_area 表示 UV 三角形的总面积，前者受半像素边界舍入影响。重叠计数排除恰落在共用边上的像素。薄小分件请保留图集留边，勿用自动重新展开覆盖主 UV。

## 骨架及衔接

- `Rig.json` 提供 MW22 原包坐标到展示空间的约定，两支项目武器的参考坐标、插槽偏移和原始动作采样记录。`GeometryAndBinding.json` 和 `MannyFit.json` 记录重开母版后的网格与挂接检查。Blender 里的 102 根骨骼加 UE 导入根对应项目 103 骨体系。
- Blender 文本区有 `AP_mount.py`，默认不自动运行。在拥有对应 Manny 骨架的场景中，`attach(host, 'm870')` 或 `attach(host, 'super90')` 按扳机基准对齐并跟随项目枪根。`host` 为目标骨架对象。`mount('studio')` 清除本工具的约束并回到棚拍位置。枪口使用新作自身的挂点。该适配仅处理道具定位与枪根跟随。
- `transfer` 接受以 tag_sling 为基准、相对绑定姿态的源机械骨变换。MW19 调用需传入 `source='MW19'`，MW22 为默认值。折开骨、开锁拨片、扳机、保险、两个退壳器独立设置。空的弹药跟随骨留给未来的项目弹药。新枪械仍需要单独的参考矩阵及握持动作适配。

## 重建

制作脚本在 `Tools/Weapons/AutumnPheasant_20261227`，中间件在 `Work/AutumnPheasant_20261227/R3`。Python 3.11 使用 NumPy、SciPy、Pillow、Numba、OpenCV 与项目既有 rectpack、Embree 4 环境。按顺序运行以下脚本。

1. `ornament.py` 生成完整 CAD 放样和 UV，调用 `refine.py` 进行 R3 校正。Blender 后台运行 `cage.py` 生成三角网格和烘焙输入。
2. `silhouette.py` 根据 R1 正交图生成叠图。`binding.py` 与 `sample.py` 读取本地 Workshop 包和已保存 Manny 参考。后者只写临时姿态采样。
3. `occlusion.py`、`finish.py`、`charts.py` 输出贴图和说明。存在 R2 配套缓存时只在未变化的局部沿用遮蔽，无缓存时可从头计算。接着执行 `seat.py` 和 Blender 后台 `-P cage.py -- --seat` 将 760 个装饰笔画背面接到底材，使用同一套表面贴图与 UV。`Seating.json` 统计每个笔画的底面射线接触，不代表笔画之间没有设计上的叠压。
4. Blender 后台运行 `author.py`，打开生成的母版后执行 `proof.py -- check pose final` 及 `hostproof.py`。需要真实窗口截图时单独运行 `viewport.ps1`。最后由 `package.py` 输出 ZIP，`publish.ps1` 仅向目标新版本写入清单列举的文件，已有版本拒绝覆盖。
