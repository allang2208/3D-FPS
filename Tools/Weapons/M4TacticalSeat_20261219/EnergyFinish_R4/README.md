# M4A1 能量加速 · R4 防滑面和指示灯

本批只更新离线美术源和渲染图。原枪托、握把、弹匣、R2 短轨的几何和赐福预览位置沿用 [R3](../EnergyFinish_R3/README.md)。游戏挂点、蓝图、粒子、枪械属性及原始资产保持不变。

## 工程

- [可编辑分件](F:/FPSGAMEData/ArtProduction/M4EnergyAccelerator_20261213/Source/EnergyFinish_R4/EA_R4_Construction.blend) 从 [R3 分件源](F:/FPSGAMEData/ArtProduction/M4EnergyAccelerator_20261213/Source/EnergyFinish_R3/EA_R3_Construction.blend) 派生。继续改形时优先在这份文件工作。建模脚本见 [author.py](author.py)。
- [带 4K 材质的母版](F:/FPSGAMEData/ArtProduction/M4EnergyAccelerator_20261213/Source/EnergyFinish_R4/M4_Energy_Finish_R4.blend) 使用已应用倒角的网格和 [三套 4K 贴图](F:/FPSGAMEData/ArtProduction/M4EnergyAccelerator_20261213/Source/EnergyFinish_R4/Textures_4K/)。原有枪托、握把、弹匣及 BL-01 仍引用 [能量加速原贴图](F:/FPSGAMEData/ArtProduction/M4EnergyAccelerator_20261213/Textures/) 和 [BL-01 的贴图](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/BlessedLaser_20261219/Model_R2/Textures/)。跨目录转移工程时保留相对路径。
- 01 为右侧短轨，02 为可选 BL-01，05 至 07 为护木、机匣、发射端。08 保存烟灰色光学层、扩散面及保留的轴向发光段。09 默认隐藏，保留原发光件及换下的 R3 装饰。回退整版可打开 [R3 纹理母版](F:/FPSGAMEData/ArtProduction/M4EnergyAccelerator_20261213/Source/EnergyFinish_R3/M4_Energy_Finish_R3.blend)。
- 机匣两面采用连续几何菱纹、截平顶部和独立 UV 条带。前版的铜色块改成双凹槽中的窄铜标。右下两条灯使用金属边框、遮光槽、扩散发光面和烟灰色弧面罩。发光面峰值系数由 2.45 降到 1.47，画面亮度还受遮挡和透射影响。核心改为带刻度底盘、分段光环和弧形光学罩的静态评审件。新增光学节点仅用于 Blender，原放电效果隐藏。
- [展开](unwrap.py) 后，01 与 05 共用 Guard，06 用 Receiver，07 用 Emitter。三部分分别有 154662、351976 和 157088 个三角形，数量不含光学组件、其他原有部件和可选镭射。该版本为高精美术源，未制作游戏 LOD、导入 UE 或进行游戏测试。NAS 尚未备份。

## 材质与恢复

[AO 烘焙](bake.py) 使用三个组件的合并网格，不包含可拆卸的镭射。每个占用的 2 × 2 区块采样 24 条半球射线。[表面加工](finish.py) 按物体坐标计算拉丝、喷砂、抛光与铜色氧化，最后由 [材质绑定](bind.py) 接入 Blender。

[Guard](F:/FPSGAMEData/ArtProduction/M4EnergyAccelerator_20261213/Source/EnergyFinish_R4/Textures_4K/Guard/) · [Receiver](F:/FPSGAMEData/ArtProduction/M4EnergyAccelerator_20261213/Source/EnergyFinish_R4/Textures_4K/Receiver/) · [Emitter](F:/FPSGAMEData/ArtProduction/M4EnergyAccelerator_20261213/Source/EnergyFinish_R4/Textures_4K/Emitter/)

每组输出八张 4096 × 4096 PNG。Blender 使用 BC（sRGB）、ORM 和 N_GL（线性），另存 AO、Roughness、Metallic、N_DX 和 Height16。ORM 按 R、G、B 依次存放环境遮蔽、粗糙度和金属度。高度图以中灰为零点，只表示表面微起伏，菱纹由实体网格定义。灯光用独立材质控制。

[批次入口](build.ps1) 在新的同级目录重建。环境沿用 R3 的后台 Blender 5.1、Python 3.11、Pillow、NumPy、OpenCV、Numba、Embree 和 Bahnschrift 字体。本次在工程 `Work/M4TacticalSeat_20261219/EnergyFinish_R4` 分步制作，批次脚本未另行复跑。[渲染入口](views.py) 可独立读取保存后的母版。

## 图片

同机位可拖动对比（本地历史图） · [全部原图](F:/FPSGAMEData/ArtReviews/Weapons/M4TacticalSeat_20261219/EnergyFinish_R4/) · 整枪斜视（本地历史图） · 装配 BL-01（本地历史图）

| 区域 | R3 | R4 |
|---|---|---|
| 机匣 | 原版（本地历史图） | 精修（本地历史图） |
| 菱纹与双铜标 | 原版（本地历史图） | 精修（本地历史图） |
| 指示灯 | 原版（本地历史图） | 精修（本地历史图） |
| 聚能核心 | 原版（本地历史图） | 精修（本地历史图） |
