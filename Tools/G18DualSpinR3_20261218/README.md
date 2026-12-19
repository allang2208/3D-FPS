# G18 双持快速近战 · R3 转枪收尾

1. 从[制作目录与功能索引](../../Docs/Production/README.md)定位双持手枪，遵循[工程存储规则 4.1](../../WORKFLOW.md#41-存储分配与文件操作边界)。工作目录 `Work/G18DualSpinR3_20261218`，恢复版 [G18DualSpinR3_20261218](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/G18DualSpinR3_20261218/)。
2. 使用 [1911 双持 R3](../PistolFamily_20261217/README.md) 的主攻手运动和[上一版 G18](../PistolPairAudit_20261218/README.md) 的枪身、V9 手模、空仓状态与握点。保留起手和 0.18 秒命中，0.32 秒开始衔接 R3 甩腕，0.435 至 0.675 秒转一圈，保留接枪回摆，0.80 秒回到 G18 待机。动画频率为 120 Hz，播放时间沿用现有技能倍率。
3. 通过握枪手和枪根的相对变换分离原转动，按 G18 食指在护圈中的位置对齐旋转中心。甩腕、手指松开、翻转和接枪统一取自 R3。转枪期间仅有一条转动轨迹。沿用原有命中反馈、镜头和非主攻手避让。
4. 正式资源为 `/Game/Weapons/G18/DualSpinR3_20261218/{r,l}/Animations`。两手各有原厂、瞄具、长枪口三种配置的普通及空仓版本。仅双手各持一把手枪且 G18 为本次出手侧时选用。单持、另一手的退让、刀杖配手枪及开火、换弹路径沿用原版。
5. 在项目根运行 Python 3.11 的 `reuse.py`，Blender 5.1 后台运行 `export.py`。通过 `stage.ps1` 在独立项目导入，`publish.ps1` 只安装新增包。合并 `runtime_files.txt` 所列的动作选择与预加载改动，随后运行 `when_free.ps1` 构建 FPSGAMEEditor，使用 `archive.py` 归档。源轨迹路径、哈希与旋转中心见 `motion.json`。未运行实机验收。
