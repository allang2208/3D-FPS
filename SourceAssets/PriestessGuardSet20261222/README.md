# 秘陵祭卫重铠 · 祭师守卫

当前本机版本为 Stage5Lord / PursuitR7。游戏内继续使用 Stage4AttacksR9，分件交付使用 Stage2R9。[首版正式包与恢复说明](../../Docs/Publication/PriestessGuardLord20261223/README.md)

## PursuitR7 · 玩家持续步行后退

2026-12-26。恢复时在 R6 基础上同步 [MonsterBTNodes.cpp](../../Source/FPSGAME/Monsters/MonsterBTNodes.cpp)、[PriestessGuardLord.cpp](../../Source/FPSGAME/Monsters/PriestessGuardLord.cpp) 和 [PriestessGuardTuning.h](../../Source/FPSGAME/Monsters/PriestessGuardTuning.h)。仅祭卫在可见目标前持续推进时保留追击任务，避免每 0.25 秒重启时中断移动输入。黑板仍可中断追击，普通招式和特殊招式继续逐帧判断。下劈与横扫的起手距离相差不超过 8 厘米且都可用时，等到共同范围再抽取。大旋风按第一圈正面接触时刻和服务器帧间位移留量，起手落脚目标间距改为 152 厘米，追步上限仍为 154 厘米。未提高伤害、移速或碰撞半径，旋风与冲刺冷却保留 20 秒和 10 秒。

[专项模拟](../../Source/FPSGAME/Monsters/PriestessGuardBackpedal.cpp) 通过同目录的 PriestessGuardAuditCommandlet.h/.cpp 分发。编译 FPSGAMEEditor 后用 UnrealEditor-Cmd 加工程路径及 `-run=PriestessGuardAudit -Backpedal -nullrhi -unattended -nosound -nop4`。附加 `-Quick` 只跑 60 Hz 的 10 米组。PG_CASE 记录追上和首次扣血时间，PG_CAST 记录每招的起手间距、刃部接触和扣血。自由选招有随机性。

临时平地世界使用项目玩家角色、非持久化远端档案、服务器 MoveAutonomous 和 BT_Monster。玩家背向移动方向，未受控时持续输入后退，起始速度 337.5 厘米/秒。测试血量设为 10000，自由交战延长回巢边界至 240 米。未模拟网络延迟、地形障碍、主动闪避或冲刺。单招只锁其他四招，等待首次出手上限 8 秒。起距 1.5 至 14 米，冲刺从 4.5 米开始。自由交战从 2.6、6、10、14 米开始，每轮 30 秒并结算最后一招。

[修复前后逐招回执](F:/FPSGAMEData/ArtProduction/PriestessGuardSet20261222/Stage5Lord/PursuitR7/backpedal.json) 记录 20、30、60 Hz 的结果。20 Hz 单招在 8 秒内未出手的情况由 23/50 降到 0/50。10 米自由交战首伤由 9.95 秒降到 1.85 秒，14 米由 18.10 秒降到 2.65 秒。最终 150 次单招与 12 场自由交战的 187 次攻击均产生扣血。旋风自由释放 24 次，均首圈命中、每次两段伤害和一次击倒，冲刺突刺 10 次均命中。

## PursuitR6 · 追击后退目标

2026-12-26。[速度与步幅参数](../../Source/FPSGAME/Monsters/PriestessGuardTuning.h) 在 ForceR5 之上再乘 1.25，步行和奔跑速度上限约 161.45 和 844.98 厘米/秒。旋风原推进曲线独立乘 1.25，无阻挡时两圈推进约 502 厘米，另按目标远离速度决定是否带入起手追步。刃光在第 16 帧按实际落脚位置定锚，受阻后扣除未走完的位移。

静止目标仍按 ForceR5 的停步与起手距离处理。对后退目标按其沿双方连线远离的速度提高追击速度下限，缩短停步间距，收招后及时跟进。普攻、冲刺和旋风按各自接触时刻预判，预期够不到时继续追击。普攻追步在起手时确定，只有实际前进才有距离余量，保留实体接触、遮挡、互斥和转向锁定。伤害、冷却、主动帧、击退与击倒规则未变。

本次恢复需同时使用 PriestessGuardLord.h/.cpp、PriestessGuardTuning.h、PriestessGuardImpact.cpp、PriestessGuardPlayback.cpp。旋风消息包含起手步长，主客端须同版。未改动玩家移速、其他怪物、动画包或正式 Content。

## ForceR5 · 长戟射程、击退与旋风击倒

[正式构建](../../Saved/BuildEditor/PriestessGuardForce-20261224-100358.log) 成功。[无界面距离检查](../../Saved/BuildEditor/PriestessGuardDistance-20261224-100552.log) 用 `-run=PriestessGuardAudit -GuardReach -NullRHI` 核对 260 厘米停步距离和三招各三个站位。10 项通过。静止目标半径 42 厘米，起手上限加 1 厘米均未发动对应普攻。上限处突刺、横扫、下劈分别前进 81、102、85 厘米，在 175 厘米处三招均未前进。距离检查关闭了靶子的受击位移，未做击退、倒地和真实主客端实机验收。

2026-12-24。以 [统一怪物标准](../../Source/FPSGAME/Monsters/MonsterCombatTuning.h) 为基础，[祭卫参数](../../Source/FPSGAME/Monsters/PriestessGuardTuning.h) 只对普攻基距使用一次 1.5 倍换算。横扫取 190 厘米，突刺和下劈加长 10 厘米后取 200 厘米。普通追击在 260 厘米停步，冷却间隔可在 290 厘米内原地待机。以下数值替代之前的 TacticsR4 距离与 GaitR3 移速。

|动作|起手上限|从起手位置算的接触上限|命中后的标准推退|
|---|---:|---:|---:|
|突刺|290 cm|330 cm|70 cm|
|横扫|275 cm|315 cm|75 cm|
|下劈|290 cm|330 cm|90 cm|
|冲刺突刺|690–850 cm|沿原推进与戟尖采样|115 cm|
|大旋风|大于 290 至 435 cm，或近身多人|沿两圈实际刃口轨迹|首次有效击倒带击飞，普通推退配置 85 cm|

接触上限是额外限制。远端起手时按目标体积、距离与提前量计算上步，用移动组件处理墙体、落脚和互斥。实际伤害仍要求 R9 接触帧、刃口或前段戟杆触及和无遮挡。步行与奔跑上限分别为 129.16 和 675.99 厘米/秒，移动步频跟随实际速度。五招的伤害、主动帧和冷却不变。

[命中处理](../../Source/FPSGAME/Monsters/PriestessGuardImpact.cpp) 沿用玩家生命组件的延迟推退、抗性和网络通知。旋风按侵蚀骑士的玩家分支使用 UPlayerKnockdownComponent，非玩家战斗组件用 2 秒击倒请求，每次旋风每个目标最多击倒一次。免控、格挡、目标状态和墙体会影响最终位移。两端同步使用领主类、参数头文件、命中处理、动画实例、播放逻辑和 FPSCombatHealthComponent 的本版源码，普通攻击消息包含上步距离。未改动角色资产包。

## TacticsR4 · 近身步行、直线追击与普攻轮换

2026-12-23 18:50，编辑器退出后[正式构建成功](../../Saved/BuildEditor/PriestessGuardTactics-20261223-184949.log)，已链接 `Binaries/Win64/UnrealEditor-FPSGAME.dll` 并写入 `FPSGAMEEditor.target`。本轮未启动编辑器或游戏，未做实机验收。

普通追击在 4.4 米内开始减速，3 米以内限制到步行速度。已进入步行后，目标退到 3.8 米外且持续达到追跑速度才恢复奔跑。保持 1.84 米停步和收招期间 2.11 米的原地等候范围。特殊攻击仍能在步行前起手。

[直线接近条件](../../Source/FPSGAME/Monsters/PriestessGuardApproach.cpp) 只用于祭师守卫。统一 [NavigateTo](../../Source/FPSGAME/Monsters/MonsterPursuitNavigation.cpp) 在沿用绕行点之前判断目标是否可见、胶囊宽度是否足够、地面是否连续。通畅时清除旧绕行方向，转向后按目标实时位置直进。遇障、高差、失去目标或归位沿用原导航。

[普攻选择](../../Source/FPSGAME/Monsters/PriestessGuardLord.cpp) 先按距离、朝向、遮挡、冷却筛选，再由服务端一次加权抽取。距离按角色中心计算。普通玩家目标在 2.11 米内可用突刺或下劈，1.86 米内可用横扫。刀刃实际命中仍取决于轨迹。目标横移或较近时提高横扫权重，慢速时偏向下劈，外圈偏向突刺。有替代招式时排除上次普攻。起手冷却分别为突刺 3.2、横扫 2.4、下劈 3.0 秒。大旋风 20 秒、冲刺突刺 10 秒。

恢复时同步领主类、头文件、直线接近实现、统一导航里的祭卫分支和对应检查命令。未替换 UE 资产或动作曲线。

## GaitR3 · 接近与收招

步行参考速度 103.33 厘米/秒。距离阈值已由 TacticsR4 更新。归位和特殊招式使用各自的规则。

服务端根据寻路意图、距离和持续移动时间选择步态。每次切入攻击或恢复持戟待机都清除旧的移动意图。待机、走、跑使用同一动作包中的已有编码，切换步态不重置攻击序号。客户端仅用速度调节步频。主客端一起更新 [领主类](../../Source/FPSGAME/Monsters/PriestessGuardLord.cpp)、[状态定义](../../Source/FPSGAME/Monsters/PriestessGuardLord.h) 与 [播放逻辑](../../Source/FPSGAME/Monsters/PriestessGuardPlayback.cpp)。本次没有改动动画包、攻击采样或弱点数据。

## ReachR2 · 长戟间距、动作过渡与头部

[同帧对比](F:/FPSGAMEData/ArtProduction/PriestessGuardSet20261222/Stage5Lord/ReachR2/comparison.json) · [姿势检查](F:/FPSGAMEData/ArtProduction/PriestessGuardSet20261222/Stage5Lord/ReachR2/Pose-180449.log) · [回执](F:/FPSGAMEData/ArtProduction/PriestessGuardSet20261222/Stage5Lord/ReachR2/receipt.json)。20 条动作共 1,602 帧，28 根关键骨骼的位置偏差最大 0.0947 毫米，旋转偏差最大 0.1966 度。按九根骨骼的局部旋转混合后，五招头盔中心偏差最大 0.89 毫米，奔跑切入混合段最大 0.72 毫米。无界面姿势检查 40 项通过。未用真实玩家联机、开枪或体验第一人称战斗。

普通停步距离 184 厘米，按双方中心计算。单人贴近至 145 厘米以内时，守卫可面向目标退至约 177 厘米，退步间隔 2.5 秒。被墙挡住或后方无落脚处时停下。旋风和冲刺推进受角色互斥体限制，额外留 80 和 122 厘米。未改变武器采样、主动命中帧或特殊技冷却。

主播放时钟与受击体共用相位。常规切换期间两条动作继续采样，过渡被再次打断时继承当前混合姿势。起步和收步使用作者速度。退步反向采样走路循环。服务器单独保存短时头盔、胸甲和下身轨迹，专服可直接使用紧凑采样。头部判定按盔壳拟合，不含飘缨。枪械使用统一弱点倍率，远端命中使用服务器认可的弹道和历史受击体。

恢复本轮代码时一同保留 [角色时钟和碰撞](../../Source/FPSGAME/Monsters/PriestessGuardPlayback.cpp)、PriestessGuardShotTracks.inl、动画实例和领主类，以及 ColdSteelSkillCombat 和 ColdSteelPlayerHitSettlement 的祭卫分支。联机主客端都需更新到同一版本。未改动 69 个正式包。

重采样时设置 PG_SOURCE 指向 Stage4AttacksR9 源目录，PG_POSES 指向本批工作目录。在 Blender 中打开持戟母版并执行 [pose_sample.py](../../Tools/PriestessGuardSet/Stage5Lord/pose_sample.py)，再用正式 UE 工程的无界面 Python 命令执行同一脚本。用 [pose_bake.py](../../Tools/PriestessGuardSet/Stage5Lord/pose_bake.py) 按顺序传入这两个目录，比对同帧同骨坐标和旋转，生成受击体数据。头盔改版时同步重拟合半径和纵轴。按用户要求复核动作用 `-run=PriestessGuardAudit -PoseFit -NullRHI`，独立于真实网络连接、地图战斗与 GPU 测量。

## 可编辑源

[造型概念](F:/FPSGAMEData/ArtReviews/HedgeMaze/20261222-PriestessGuard-ArmorConcept/PriestessGuard_Armor_Concept_V3.jpg) · [三视图](F:/FPSGAMEData/ArtReviews/HedgeMaze/20261222-PriestessGuard-ArmorConcept/PriestessGuard_Armor_Turnaround_V3.jpg)

- [定稿高模](F:/FPSGAMEData/ArtProduction/SourceAssets/Characters/PriestessGuardSet20261222/Stage2R8/PriestessGuard_Jason_R8_HP.blend) · [分件低模](F:/FPSGAMEData/ArtProduction/SourceAssets/Characters/PriestessGuardSet20261222/Stage2R9/PriestessGuard_Jason_R9_LP.blend) · [独立长戟](F:/FPSGAMEData/ArtProduction/SourceAssets/Characters/PriestessGuardSet20261222/Stage3Halberd/Halberd/PG_Halberd.blend)
- [持戟母版](F:/FPSGAMEData/ArtProduction/SourceAssets/Characters/PriestessGuardSet20261222/Stage4AttacksR9/PriestessGuard_Attacks_R9.blend) · [动作查看工程](F:/FPSGAMEData/ArtProduction/SourceAssets/Characters/PriestessGuardSet20261222/Stage4AttacksR9/PriestessGuard_Attacks_R9_Studio.blend) · [GLB](F:/FPSGAMEData/ArtProduction/SourceAssets/Characters/PriestessGuardSet20261222/Stage4AttacksR9/PriestessGuard_Attacks_R9.glb)
- 在 Blender 切换材质预览，Studio 文件用场景菜单选择动作，空格播放。主文件用动作编辑器选择 `PG_` 动作。显示和模拟层分开保存。图片使用相对路径，移动时保留相邻源目录。

## 保留的输入

- 旧高模 V3 为接手前的参考原件。R8 高模使用 R5 刺绣、R7 钢面划痕和 ShadowWidow 的授权布料图。保留 R5 纸样、R7 躯干四件及碰撞、R8 盔部和 R7/R8 材质。R8 低模仍是 [R9 组装脚本](../../Tools/PriestessGuardSet/Stage2R9/assemble.py) 的原生骨架与对照层输入。
- R9 分件保留 Authored、Binding、Drape、Maps 与三档简化数据。手套保留分指甲，锁甲护颈权重渐变。减面先运行 Stage2R9/compile.cmd，再运行 simplify.py、Blender assemble.py、rebake.py、Blender pack.py。工作目录中的 DLL、面角采样和 Registered.blend 可按这些步骤生成。
- [定稿选型与握持](F:/FPSGAMEData/ArtProduction/PriestessGuardSet20261222/Stage4AttacksR9/selection.json) 保留待机 02、眩晕 08（第二组第 04）、移动 02、受击 01、击倒 04、起身 01。死亡复用击倒。冲刺保留原选奔跑 01 的上身来源，腿部使用 Jason Jog Fwd 的 [原始轨道](F:/FPSGAMEData/ArtProduction/SourceAssets/Characters/PriestessGuardSet20261222/Stage3GuardR7/JasonRun.json)。定稿握持为左手在前、掌心向上，右手在后、掌心向下。
- 持戟角色使用 Stage4AttacksR9 下的 Authored、Anim60、Attacks、Halberd、Drape、FX 和 States.json。重建查看工程用 Stage3GuardR2/package_pair.py 加 `--attacks --recover-r9`，Blender 加 `-- studio --attacks --recover-r9`。历史目录名指复用的工具，不需要恢复旧的动画成品。
- [清退记录](F:/FPSGAMEData/ArtProduction/PriestessGuardSet20261222/Stage5Lord/Retirement/plan.json) 保留旧版说明、演示和每个阶段的原路径。当前清退不涉及正式 Content。
