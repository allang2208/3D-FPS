# M4A1 能量加速 · R5 竖直灯窗及材质核对

2026-12-19。独立 Blender 5.1 制作源。R5 沿用 [R4](../EnergyFinish_R4/README.md) 的握把、枪托、弹匣、侧轨和聚能核心。两侧 EA-04 面板的指示灯改成竖直、等高、平行的窄灯窗。金属面板重新开槽，灯罩低于外壳表面。两端保留暗铜触点。连续灯芯通过带色发光图控制横向亮度与末端衰减，取消斜条和重复亮点。

[带 4K 材质的分件母版](F:/FPSGAMEData/ArtProduction/M4EnergyAccelerator_20261213/Source/EnergyFinish_R5/M4_Energy_Finish_R5.blend) · [贴图目录](F:/FPSGAMEData/ArtProduction/M4EnergyAccelerator_20261213/Source/EnergyFinish_R5/Textures_4K/) · [旧版母版](F:/FPSGAMEData/ArtProduction/M4EnergyAccelerator_20261213/Source/EnergyFinish_R4/M4_Energy_Finish_R4.blend) · [同机位对比](F:/FPSGAMEData/ArtReviews/Weapons/M4TacticalSeat_20261219/EnergyFinish_R5/compare.html) · [渲染图目录](F:/FPSGAMEData/ArtReviews/Weapons/M4TacticalSeat_20261219/EnergyFinish_R5/)

## 本次材料核对

本次按用户要求核对美术源，参考 [BL-01 4K 配件](../../BlessedLaser_20261219/Model_R2/README.md) 的 PBR 分通道、法线方向和源文件组织。R5 的三套实体图集符合基础 4K PBR 通道约定。UV 仍有空白，未达到用户希望的极限利用率。当前只保存 Blender 源和图片，未进行 UE 替换、游戏低模制作或运行测试，不能视为游戏交付验收。

| 三套实体图集 | 可见网格三角形数 | 4K 有效像素覆盖 | UV 内部相交对 | 零面积 UV 三角形 | 越界坐标 |
|---|---:|---:|---:|---:|---:|
| 护木及侧轨 Guard | 154630 | 56.14% | 0 | 0 | 0 |
| 机匣与灯框 Receiver | 342010 | 59.46% | 0 | 0 | 0 |
| 前端 Emitter | 157088 | 48.13% | 0 | 0 | 0 |

1. [原 R4 材质与 UV](F:/FPSGAMEData/ArtProduction/M4EnergyAccelerator_20261213/Source/EnergyFinish_R5/R4_material_nodes.json) 中有 529 个 UV 三角形面积小于 1e-15。保留原版，R5 局部合并重合角点、去掉塌陷面，对残留微小面分配独立 UV。两套表面共 29 个产生局部重叠的三角形另行拆分和重烘。未全枪重新打包。
2. [R5 保存后读回](F:/FPSGAMEData/ArtProduction/M4EnergyAccelerator_20261213/Source/EnergyFinish_R5/R5_material_nodes.json) 中 653728 个可见三角面的 UV 与烘焙数据逐角一致。以实体三套 UV0 为范围，剔除共享边后按三角形求交，交集大于 1e-8 像素平方的面对应计 0。见 [相交结果](F:/FPSGAMEData/ArtProduction/M4EnergyAccelerator_20261213/Source/EnergyFinish_R5/R5_uv_intersections.json) 和 [有效覆盖](F:/FPSGAMEData/ArtProduction/M4EnergyAccelerator_20261213/Source/EnergyFinish_R5/R5_coverage.json)。这些数字不含玻璃、独立发光件、旧模块及隐藏的装配件。
3. [贴图核对](F:/FPSGAMEData/ArtProduction/M4EnergyAccelerator_20261213/Source/EnergyFinish_R5/R5_textures.json) 覆盖 29 个 4096 × 4096 PNG。三个 ORM 分别与 AO、Roughness、Metallic 的对应通道完全一致。GL 与 DX 法线的红、蓝一致，绿通道按 255 减原值，三组差异像素均为 0。由 8 位图还原的向量长度与 1 的最大偏差约 0.00426。
4. 每套实体材质在 Blender 使用 BC（sRGB）、ORM 与 N_GL（Non-Color）。ORM 红通道作为弱遮蔽乘入预览颜色，绿、蓝分别连接粗糙度和金属度。UE 应将 AO 接到独立输入，使用 N_DX 且避免再次翻绿。每套另交付独立 AO、Roughness、Metallic、N_DX、Height16、MaterialID。高度为 16 位中灰基准微表面，不能再把网格倒角和菱纹算一次。AO 每个 2 × 2 有效像素块使用 24 条半球射线，再滤波至 4K。
5. 两侧共四个导光面共用 [发光色图](F:/FPSGAMEData/ArtProduction/M4EnergyAccelerator_20261213/Source/EnergyFinish_R5/Textures_4K/Receiver/T_EA_Status_Emissive.png)（sRGB）。[灰度发光遮罩](F:/FPSGAMEData/ArtProduction/M4EnergyAccelerator_20261213/Source/EnergyFinish_R5/Textures_4K/Receiver/T_EA_Status_EmissionMask.png) 为线性独立控制备选，当前未与已含亮度的发光图重复相乘。灯罩、聚能核心光环和原发光段为 Blender 节点材质。未将这些节点转换为 UE 材质。原枪托、握把和弹匣沿用旧图集，活动节点读到的原 BC、ORM、N 也为 4K。未对这些旧件单独重新展开或烘焙。
6. MaterialID 为单通道线性区域表。0 未用，1 银钛，2 亮边，3 深钛，4 磷化石墨，5 深色阳极氧化，6 紧固钢，7 铜，8 氧化区，9 密封材，10 内腔，11 刻字候选。图层用于重制与选区，游戏无需同时采样全部 29 个源文件。

## 恢复

- [分步脚本入口](build.ps1) 从 R4 保存工程和 [R4 原始几何、表面分类及法线输入](F:/FPSGAMEData/ArtProduction/M4EnergyAccelerator_20261213/Source/EnergyFinish_R5/BakeSource/) 生成同级新批次。原 [能量加速贴图](F:/FPSGAMEData/ArtProduction/M4EnergyAccelerator_20261213/Textures/) 和 [赐福配件贴图](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/BlessedLaser_20261219/Model_R2/Textures/) 仍按相对路径引用，移动时需保留原目录关系。
- [灯窗与局部 UV](author.py) · [求交](overlap.py) · [修补](patch_layout.py) · [遮蔽](bake.py) · [表面加工](finish.py) · [材质分区与光带](maps.py) · [母版](bind.py) · [读回](inspect_source.py) · [通道核对](verify_maps.py) · [渲染](views.py)。Python 3.11 依赖沿用 R4 并使用 Shapely。工程下工作目录为 `Work/M4TacticalSeat_20261219/EnergyFinish_R5`。本次按步骤执行，未额外复跑批次入口，NAS 待备份。
- [正视](F:/FPSGAMEData/ArtReviews/Weapons/M4TacticalSeat_20261219/EnergyFinish_R5/R5_Front.png) · [微距](F:/FPSGAMEData/ArtReviews/Weapons/M4TacticalSeat_20261219/EnergyFinish_R5/R5_Windows.png) · [机匣](F:/FPSGAMEData/ArtReviews/Weapons/M4TacticalSeat_20261219/EnergyFinish_R5/R5_Detail.png) · [整枪](F:/FPSGAMEData/ArtReviews/Weapons/M4TacticalSeat_20261219/EnergyFinish_R5/R5_Hero.png)。展示为静态 Blender Cycles，沿用原灯光，未启动 UE。
