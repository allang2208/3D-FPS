# G18 跳跃握持与双持手枪空中惯性

1. [制作目录与功能索引](../../Docs/Production/README.md) 为正式入口，按[存储规则 4.1](../../WORKFLOW.md#41-存储分配与文件操作边界)区分制作源、正式输出与工作文件。
2. 制作版本 `PistolAirCarry_20261218`。源数据来自 [G18 R2](../G18X13_Hands_R2_20261218/README.md)，沿用[已认可的跳跃持握参数](../../Docs/Weapons/jump-carry-transition-20260923.md)。工作目录为 `Work/PistolAirCarry_20261218`，恢复源在 [F 盘制作目录](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/PistolAirCarry_20261218/)。游戏包仍为 `/Game/Weapons/G18/X13_R2_20261218`，原始三段动作完整保留。
3. 原始 R2 起跳与下落的左右腕相对枪根发生独立位移。用 `motion.py` 读取完整父链，从 `jump`、`freefall_loop`、`jump_land` 中提取相对待机的枪根平移和旋转，保留原始 60 Hz 时钟。输入的握点偏移、取样数和源文件散列见 `source.json`。
4. G18 单持使用 `FPistolAirCarry` 按相机坐标整体移动已完成握持的视模，左主手按镜像坐标应用。起跳、走下平台、持续下落、提前落地和连续跳跃使用实际移动状态。触地回收从当下姿势过渡。空中淡出最后一步，不启动新的收步。枪和手没有各自的空中动作层。
5. 双持统一消费现有 `UpdateWeaponJumpPose` 的速度、侧摆和落地弹簧。左右臂分别在 80 毫秒内给占手动作让位、160 毫秒内恢复。各手的相机空间变换同样作用到该手的视觉会聚参考点。实际射线、枪械稳定性、后坐力、弹药处理与网络判定保持原样。主手其他装备配副手枪时，副手用同一套自然惯性。保留双持换弹下沉、独立射击和战术冲刺。
6. 从工程根运行本目录的 `motion.py` 生成 `Source/FPSGAME/Weapons/G18AirMotion.inl`。按 `runtime_files.txt` 合并对应逻辑，后台执行 `when_free.ps1` 构建 FPSGAMEEditor。共享源码按变更合并，旧快照只用于定位和恢复本功能。游戏内表现由用户实机验收。
