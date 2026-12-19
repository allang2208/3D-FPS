# 双持手枪换弹取景和冲刺对照 · 2026-12-18

[项目制作入口](../../Docs/Production/README.md) · [Game R3](../PistolFamily_20261217/README.md) · [原有 V5 作者源](../../SourceAssets/PistolDualWield20260914/README.md) · [对照影片](../../Work/DualPistolView_20261218/Delivery/M1911_V5_vs_R3.mp4)

## 历史换弹取景

此处的上抬方案已被[双持换弹下沉与回握](../DualReloadLower_20261218/README.md)替代。下文仅记录对照版本。

[双持动作](../../Source/FPSGAME/Weapons/PistolDualWieldComponent.cpp) 中的 PairReloadFraming 在相机坐标系对当下换弹的手臂和整把枪应用相对取景偏移。UE 镜头挂着两套视模，只移动世界相机会同时带走双臂。该版保留原瞄准方向和未换弹手的空间位置，根据各手实际 ActionTime 单独过渡。

适用双持中的 M1911、Pit Viper 2011 和沙漠之鹰，兼容同型和混用。以源动画 60 Hz 的退匣、取匣和压入为基准，交接时 1911 与 Viper 最多向前 5.4 cm、向上 8.6 cm，沙鹰为 6.2 cm、10.8 cm。旧匣与新匣切换仍在取景下方。循环补做、单持、非手枪副手、枪口逻辑和联机装填时点不变。本批已构建 FPSGAMEEditor，换弹未实机验收。

## 双持冲刺对照

用隔离的 FPSGAMEEditor 模块和两份独立临时档录制，分别加载原双持 M1911 的 NaturalAimV3 待机、SprintSmoothV5 冲刺及现有 Game R3 的夜鹰网格和动作。录制限定 WITH_EDITOR、专用参数和审查档，旧版仅供对比，未把正常游戏切回 V5。

- [V5 录制](F:/FPSGAMEData/ArtReviews/DualPistolView_20261218/First/V5/) 和 [R3 录制](F:/FPSGAMEData/ArtReviews/DualPistolView_20261218/First/R3/) 采用同一机位、输入序列和 30 Hz 时间步，每侧 119 帧。稳定冲刺第 24 至 84 帧，左右枪根相机空间高度的相关系数约为 -0.824 和 +0.9995。曲线以相同刻度绘制，原速在前，半速重复原帧。
- V5 在作者层将左手偏移半周期。R3 的 bake.py 对已错峰的左侧输入再次取了半周期偏移。当前保留原状，便于选版。两侧使用各自当时的枪身和绑定，不据此判断模型尺寸变化。
- [记录及恢复文件](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DualPistolView_20261218/Files.json)。源代码按 Before/Release 的对应片段回退，保留并行改动并重新构建 FPSGAMEEditor。隔离副本 F:/FPSGAMEData/ArtProduction/DualPistolView_20261218/Game 通过只读使用的目录联接加载正式内容，不将其内容目录当作可清理的独立副本。
