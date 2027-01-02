# FG-TOOLS-R01　锻锤、铁钳与 V7 握姿

使用本机 Python 3.11、NumPy、Blender 5.1 和 UE 5.8 附带的离线数据解压库。从 FPSGAME 根目录运行。每一轮指定尚未占用的批次名。

~~~powershell
$script = 'Tools/AssetHygiene/SourceConsolidation/ForgingCloseout/TOOLS/rebuild.py'
python -I -B -X utf8 $script trial LocalTrial
python -I -B -X utf8 $script official LocalReadback
~~~

## 生产输入

[输入清单](inputs.json)的作者文件复制到 `Work/ForgeTools-01a2cd38/TOOLS-<批次>/isolated`。由 [锻造原始配方](../../../../Forging/author_forge.py) 使用 Manny 握持供体、对齐依据和 V7 原生骨架及蒙皮生成工具，再由 [动作配方](../../../../Forging/rebake_forge_motion.py) 烘焙。生成的工具和可编辑工程在该目录下的 `SourceAssets/ForgeInteraction20260927`。配方同时产生的热环和火星仅属临时中间结果，不能替代后来的 FG-FX-R01 修订。切勿在正式项目直接重放完整旧脚本，它会写握姿表、导出件与可编辑母版。

原始手掌拟合在右腕产生不足 0.000001 cm 的偏差，六个右手指节存在最高约 2.83° 的离散拟合差异。[V7 校准文件](V7.json)仅保留已采用的右腕和这六个旋转，取自 [当前握姿](../../../../../Content/ColdSteelData/forge-grip.json)。其他手部值与时序从配方重建。打击控制使用 100 fps、第 25 帧接触、第 29 帧停顿结束、第 36 帧回弹、第 73 帧待机。批次 `evidence.json` 记录定稿与重制的全部 1,024 条动画曲线及 75,776 个关键帧值的比对结果。世界第三人称旧动作保持停用，参见 [工位站姿调整](../../../../../Docs/Characters/workstation-third-person-idle-20261029.md)。保留枪械装配和炼金台共用的手部输入。

## 版本边界

- UE 包记录的 FBX 导入为 2026-09-27 10:40:57，现存文件为同日 11:02:00 的后续导出。未恢复早期字节，也未回写历史导入摘要。
- 锻锤 1,352 面，旧木柄和铁材来自既有材质。锤头接触点在工具局部 (6.8, 0, 21) cm。铁钳钳口以局部 25.4 cm 对齐锻胚握点。铁钳 FBX 的 984 个三角面中有 32 个重合顶点造成的零面积面，UE 源层留下 952 面。记录遗漏面序号，后续保留可见几何、UV 和材质分区。
- 两件 FBX 共 26 组数组逐值相同。磨损通道按 sRGB 字节截断再还原，可对应 UE 源层的线性颜色。保留 [旧导入依据](../../../../../SourceAssets/ForgeInteraction20260927/import-20260927-104229.json)、WR-FORGE-R01 服装切换和 SMT-QUENCH-R01 的独立淬火动作。未启动 UE 或游戏。
