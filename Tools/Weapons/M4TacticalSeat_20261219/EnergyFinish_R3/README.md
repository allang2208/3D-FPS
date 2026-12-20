# M4A1 能量加速 · 护木和枪身表面 R3

2026-12-19，Blender 5.1.2 离线美术源。保留 [R2 右侧短轨](../EnergyRail_R2/README.md) 的几何与位置，重新制作护木、机匣、上方轨齿、聚能环与前端爪形外壳。下方三扇斜窗各增加一圈内衬，后侧紧固件从散热板边角移至两块侧板间的空白区域。R2 母版、原始母版、UE 游戏包和挂点代码均未替换。

## 制作文件与恢复版本

- [R3 可调倒角的分件工程](F:/FPSGAMEData/ArtProduction/M4EnergyAccelerator_20261213/Source/EnergyFinish_R3/EA_R3_Construction.blend) 保留各零件的修改器与材质分组。继续改形时从这里开始。
- [R3 纹理工程](F:/FPSGAMEData/ArtProduction/M4EnergyAccelerator_20261213/Source/EnergyFinish_R3/M4_Energy_Finish_R3.blend) 已应用倒角和加权法线，按零件保留可编辑网格，使用三套 4K 贴图。配套 [Textures_4K](F:/FPSGAMEData/ArtProduction/M4EnergyAccelerator_20261213/Source/EnergyFinish_R3/Textures_4K/) 保持同级。原枪托、握把、弹匣及可选镭射仍引用[原枪贴图](F:/FPSGAMEData/ArtProduction/M4EnergyAccelerator_20261213/Textures/)和[赐福 R2 贴图](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/BlessedLaser_20261219/Model_R2/Textures/)。迁移工程时需保留这些相对目录。
- 集合 01 为原短轨，02 为可选赐福镭射，04 为旧定位参考。05、06、07 依次是护木、机匣和前端。00 为 R2 原枪身，03 为最早原枪身，两者均默认隐藏。完整恢复 R2 直接打开 [R2 工程](F:/FPSGAMEData/ArtProduction/M4EnergyAccelerator_20261213/Source/EnergyRail_R2/M4_Energy_RH_Rail.blend)。
- 机匣小字 EA-04 为本版美术编号，原物品名、配件属性和单槽逻辑不变。聚能核心和指示条沿用原发光件，展示时隐藏放电电弧。枪托、握把和弹匣保留原网格与贴图。机匣和前端的刻线、孔位和内部造型为本次美术设计。
- 分区展开后的高精源网格包含护木与右侧轨 154662、机匣 209800、前端 157088 个三角形。仅供近景评审，未做游戏 LOD、导入、运行或多人测试，NAS 待备份。

## 贴图

[Guard](F:/FPSGAMEData/ArtProduction/M4EnergyAccelerator_20261213/Source/EnergyFinish_R3/Textures_4K/Guard/) · [Receiver](F:/FPSGAMEData/ArtProduction/M4EnergyAccelerator_20261213/Source/EnergyFinish_R3/Textures_4K/Receiver/) · [Emitter](F:/FPSGAMEData/ArtProduction/M4EnergyAccelerator_20261213/Source/EnergyFinish_R3/Textures_4K/Emitter/)

每套八张 4096 × 4096 PNG。颜色 BC 用 sRGB，其他数据贴图用线性采样。Blender 使用 BC、ORM、N_GL 三张。ORM 的 R、G、B 分别存放环境遮蔽、粗糙度和金属度，同时交付单通道 AO、Roughness 和 Metallic。N_DX 为翻转绿通道后的切线法线。Height16 是以中灰为零点、全幅 0.08 mm 的微表面高度。大倒角和散热窗直接由网格表现。AO 使用三组网格一起采样，每 2 × 2 像素块 24 条半球射线，避免将可拆卸镭射阴影烘进护木。

## 制作链与评审图

[批次脚本](build.ps1) 生成新的同级目录。建模、展开与贴图绑定使用后台 Blender。AO 与材质生成使用本机 Python、NumPy、Numba、OpenCV、Pillow、项目现有 Embreex 依赖和 Bahnschrift 字体。原始分步制作顺序为 [author](author.py)、[unwrap](unwrap.py)、[bake](bake.py)、[finish](finish.py)、[bind](bind.py)。工作数据在 D 盘工程 `Work/M4TacticalSeat_20261219/EnergyFinish_R3`。成品保存在 F 盘。仅需出图时，用 [views.py](views.py) 重新打开纹理工程，机位清单见脚本。批次入口仅做归档，未另行复跑。

[全分辨率目录](F:/FPSGAMEData/ArtReviews/Weapons/M4TacticalSeat_20261219/EnergyFinish_R3/) · 整枪右侧（本地历史图） · 整枪左侧（本地历史图） · 斜视（本地历史图） · 赐福镭射（本地历史图）

| 局部 | R2 | R3 |
|---|---|---|
| 护木 | 旧版（本地历史图） | 新版（本地历史图） |
| 机匣和上导轨 | 旧版（本地历史图） | 新版（本地历史图） |
| 聚能三环和爪形外壳 | 旧版（本地历史图） | 新版（本地历史图） |


左右拖动查看 R2 与 R3（本地历史图） · 上导轨细节（本地历史图） · 护木近景（本地历史图）

对比页使用同目录原图。整枪右视旧版取自相邻 EnergyRail_R2 目录下的 04_Rifle.png。
