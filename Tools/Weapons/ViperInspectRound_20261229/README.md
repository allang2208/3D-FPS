# Pit Viper 2011 传说枪身检视展示弹

[制作索引](../../../Docs/Production/README.md) · [位置规则](../../../WORKFLOW.md#41-存储分配与文件操作边界) · [原厂检视动作来源](../../PistolFixes_20261225/README.md)

恢复版本为 `ViperInspectRound_20261229`。剧毒蛇咬 R5 与矢量标定 R4 使用原厂单持骨架。原厂的有弹检视动画在 `N9_DisplayRound` 叶骨上驱动抛出、翻转、接弹和复位。原先两条派生管线在替换枪壳时都去掉了该骨的刚性几何，保留动画仍没有可见弹体。

## 输入和接入位置

- [制作批次](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/ViperInspectRound_20261229/) 包含最终两套可编辑模型及同名 FBX、[输入清单](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/ViperInspectRound_20261229/inputs.json)和[保存回执](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/ViperInspectRound_20261229/published.json)。UE 包继续使用 `/Game/Weapons/PitViper2011/VenomBite_R5/SK_VB05_single` 和 `/Game/Weapons/PitViper2011/VectorCalibration_R4/SK_DEB01_single`。
- [制作配方](build.py) 从 `PitViperVenomBite_20261228/Game_R5/Hosts/single.fbx` 获取仅由展示骨控制的原厂面，保留两套 UV、角法线和骨骼局部位置。原厂黄铜和铜材质使用同一个 `MI_PV2_Controls`，因此两款改造只在原有槽位之后各追加一个 `M_PitViper2011_DisplayRound`。它独立于弹匣、枪口和防滑纹的显隐。
- [剧毒蛇咬](../PitViperVenomBite_20261228/README.md) 的输入为 `Game_R5/SlideRepair_R2/Rigs/VB05_Repaired_Single.blend`，[矢量标定](../PitViperPenumbra_20261229/README.md) 的输入为 `Model_R4/Rigs/DEB01_Single.blend`。这两份是生成展示弹之前的基础母版。后续重建单持网格时，先更新基础母版，再以 Blender 后台运行本配方，双连字符后传入 Weapons 制作源下的独立输出目录。不要用基础母版直接覆盖含展示弹的版本。
- 原厂 `PistolFamily/R3/PitViper2011/Single` 和 `Left` 两套有弹检视共用此单枪载体。保留空仓动作、快近战、双枪专用动作和原有检视声音。动作没有生成额外的游戏实体或弹药消耗。
- [发布脚本](publish.py) 通过 `Tools/Build/Invoke-UEPython.ps1` 单票执行，`FPSGAME_VIPER_INSPECT` 指向制作批次。仅处理清单内的两个稳定包名，备份被替换的包，保留骨架、原形态键、材质槽次序和四档 LOD。恢复以前版本时先比对回执中的目标散列，避免覆盖后续编辑。

## 发布

[资产指纹](assets.json) 记录两套单持网格、输入 FBX、原厂检视动作和替换前散列。[上批资源清单](../../../Docs/Publication/ViperShieldTracer_20261229/assets.json) 的两条单持记录已同步更新。Git 仅提供制作与发布脚本、文档和指纹，恢复时需原厂 Host、两套已认可的绑定母版、UE 工程资源和项目材质。

队列批次 `0639341341798859644-17739c5e6a854544bd2ec848ebcbdfaf` 已保存两个网格。每款新增 1,152 个源三角面、1 个材质槽，保留 4 档 LOD、67 个形态键。替换前的两个包及其旧 FBX 已转存至下方归档。原保存回执中的 `previous` 是当时的路径。

## 退役与恢复

- [Y 盘 trash](Y:/备份/trash/ViperInspectRound_20261229/) 收录检视修复前的两个 UE 包、两份已替换 FBX、两份流程日志及两份重复回执，共 8 个文件，合计 257,610,275 字节。已从 F 盘移出，上一轮归档另计。
- [逐项清单](F:/FPSGAMEData/ArtProduction/StorageLayout/ViperInspectRound_20261229/retired.json) 记录原址、实盘归档地址、SHA-256 和替代物。[恢复脚本](F:/FPSGAMEData/ArtProduction/StorageLayout/ViperInspectRound_20261229/restore.py) 默认只列出清单。需要重建历史版本时，带 `--copy SK_VB05_single.fbx` 等精确文件名恢复缺失文件，跳过已有路径。还原旧 UE 包只会补回原制作批次的备份，不会覆盖游戏中的正式包。
- 当前 `SK_VB05_single.fbx` 和 `SK_DEB01_single.fbx` 位于本批制作根。保留各自同名可编辑场景、原厂供体、两份输入母版与正式回执。两版的同名 FBX 位于不同目录，使用时按完整路径和清单区分。未重新编译 C++，未实机播放检视动画。
