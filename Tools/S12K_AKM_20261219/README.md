# Saiga-12K · 项目 AKM 动作移植 R1

[制作索引](../../Docs/Production/README.md) · [当前 AKM 正式动作](../../Content/Weapons/AKM_MW19_R1/AKM/Animations/) · [S12K 正式动画](../../Content/Weapons/Saiga12K/AKM_R1/) · [作者源与差异](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/S12K_AKM_20261219/R1/) · [发布回执](F:/FPSGAMEData/ArtProduction/S12K_AKM_20261219/R1/R1.json)

## 动作

2026-12-19。母版为用户确认的工程 AKM Game_R1b。直接提取 /Game/Weapons/AKM_MW19_R1/AKM/Animations 中 30 个已安装 AnimSequence 的 60 Hz 源轨道，按现役 SK_Saiga12K_Manny 的 101 骨层级制作。AKM、A762 及 S12K 的原模型、材质和旧动画资产保留。

| 类别 | 动作 |
|---|---|
| 操作 | draw_first、draw、holster、inspect |
| 瞄准与射击 | idle、ads_in、aim_idle、ads_out、fire、fire_ads |
| 弹匣 | reload、reload_empty 供原厂 8 发使用。12 发使用新制 reload_ext、reload_empty_ext。20 发使用 reload_drum、reload_empty_drum |
| 移动 | walk_loop、jog_loop、jog_out、sprint_in、sprint_loop、sprint_out、super_sprint_in、super_sprint_loop、super_sprint_out、jump、freefall_loop、jump_land |
| 近战和选择器 | melee_miss_01、melee_hit_01、semi_on、semi_off。选择器片段绑定到现有动作槽，保留原有射击模式与触发条件 |

- 双手按枪身局部坐标调整握持和指关节。四套下挂参考沿用 S12K 的共振斜握、垂直、侧倾和棱镜数据，战术垂直沿用垂直参考。使用当前 AKM 的抓握层和战术冲刺松手逻辑。S12K 机瞄、枪口、光学瞄具按本枪定位。
- 弹匣非空仓在第 50 帧交给物理，第 55 帧将手持新匣交给挂点。空仓在第 44 帧打落旧匣，第 47 帧交接新匣。20 发空仓弹鼓在第 44 帧释放，第 45 帧交接。非空仓换鼓沿用 AKM 手持换鼓与第 56 帧残留弹鼓掉落。处理换弹打断和只补拉栓流程。
- 本地动作、相机、机械操作声及服务端插匣和拉栓结算共用 AKM 源时钟。S12K 属性决定实际动作耗时。保留 12 号弹、射速、伤害、普通与消音开火声，沿用现有第三人称持枪与动作同步流程。
- 以安装后的 S12K 腰射和瞄准开火各 29 个枪根采样生成独立 Gunplay 标定。原生轨迹已含后坐，按改装和角色属性补差。原有长枪标定工具的 S12K 输入和类型同步更新。

## 制作与恢复

脚本在本目录，临时数据位于 Work/S12K_AKM_20261219。stage.ps1 依次调度 source、publish、impulse 三种后台制作。source 读取现有项目动作。fit.py 和 mounts.py 生成逐帧轨道与左手局部挂点。publish 通过独立宿主保存 32 段动作与 4 套握把参考，install.ps1 仅发布指定目录内的新包。impulse 与 calibrate.py 负责开火动作标定。build.ps1 编译 FPSGAMEEditor Win64 Development。archive.py 保存修改前后文件、差异、制作源、日志与回执。

F 盘制作宿主位于 ArtProduction/S12K_AKM_20261219/R1/Native。正式包经 D 盘工程 Content 入口保存至 F:/FPSGAMEData/Content/Weapons/Saiga12K/AKM_R1。按 S12K_AKM.patch 合并或回退本次改动，保留其他并行工作。NAS 待备份。未启动游戏，未做实机、视角或联机验收。
