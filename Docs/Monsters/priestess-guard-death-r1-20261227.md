# 秘陵祭卫 · 死亡与长戟落地

[审片与临时文件归档](combat-release-20261227.md) · [正式编译、链接与三包散列](F:/FPSGAMEData/ArtProduction/PriestessGuardSet20261222/Stage5Lord/DeathR1_20261227/linked.json)

目标为开发菜单的「秘陵祭卫（祭师守卫·领主）」与树篱迷宫叶穴的 APriestessGuardLord。仅修改领主表现。玩家版密陵守卫套装、普通击倒、起身、攻击伤害、击杀奖励以及 18 秒尸体寿命不变。

[审片与临时文件归档](combat-release-20261227.md)

## 动作与落地

- [动作源](F:/FPSGAMEData/ArtProduction/SourceAssets/Characters/PriestessGuardSet20261222/DeathR1/Anim60/) 沿用 [R9 持戟母版](F:/FPSGAMEData/ArtProduction/SourceAssets/Characters/PriestessGuardSet20261222/Stage4AttacksR9/PriestessGuard_Attacks_R9.blend) 的 Jason 骨架及 Knockdown 受力起段。[制作脚本](../../Tools/PriestessGuardSet/DeathR1/author.py) 按 60 Hz 解算腕、肘与膝，双足错开落地，肩部、前臂与腕部依次松开。终姿膝部保留约 9° 屈曲，肘部约 20°，脚尖自然外倾。两条序列各 2.40 秒，无根运动。
- 站立死亡的右手在第 20 帧松开。长戟从离手前两帧取得速度与角速度，按重心、转动惯量、摩擦和实际模型凸包以 480 Hz 计算，再烘焙为 [60 Hz 落地轨道](../../Source/FPSGAME/Monsters/PriestessGuardDrop.inl)。第 37 帧首次触地，杆尾随后落下，约第 79 帧稳定。倒地后死亡以第 72 帧作为已躺稳的入口，第 97 帧松手，第 104 帧首次触地。中途被击杀按原击倒或起身进度映射。
- [角色与预加载](../../Source/FPSGAME/Monsters/PriestessGuardLord.cpp) 和 [播放时钟](../../Source/FPSGAME/Monsters/PriestessGuardPlayback.cpp) 使用单独的 Death / DeathDown，取代原先死亡复用 Knockdown 的运行时逻辑。死亡分支随 FPriestessAction 序号与时间同步。新增死亡分支标记需要主机和客机使用同版本。
- [长戟交接](../../Source/FPSGAME/Monsters/PriestessGuardDeath.cpp) 只隐藏三个 LOD 的 PG_Halberd 材质段。独立长戟按同一动作年龄显示，结束时按本地地面调整位置与倾斜。专服跳过视觉长戟。长戟不参与碰撞、不造成二次伤害、不生成拾取物，随尸体一起退场。

## 文件与恢复

正式入口为 `/Game/Characters/ModularOutfit20260924/PriestessGuardSet20261222/Guard/`，工程 Content 联接 F:/FPSGAMEData/Content。新增 Animations/A_PG_Death、Animations/A_PG_DeathDown 及 Weapon/SM_PG_Halberd。静态长戟来自同版 Stage4AttacksR9 隔离宿主，保留三档 LOD 与原有材质。

[动画保存回执](F:/FPSGAMEData/ArtProduction/PriestessGuardSet20261222/Stage5Lord/DeathR1_20261227/installed.json) · [长戟来源与散列](F:/FPSGAMEData/ArtProduction/PriestessGuardSet20261222/Stage5Lord/DeathR1_20261227/weapon.json) · [离手和落地帧](F:/FPSGAMEData/ArtProduction/PriestessGuardSet20261222/Stage5Lord/DeathR1_20261227/drop.json) · [动作与视频采样](F:/FPSGAMEData/ArtProduction/PriestessGuardSet20261222/Stage5Lord/DeathR1_20261227/contact.json) · [改动前源码清单](F:/FPSGAMEData/ArtProduction/PriestessGuardSet20261222/Stage5Lord/DeathR1_20261227/Before/index.json)

使用 [制作工具](../../Tools/PriestessGuardSet/DeathR1/) 时，先运行 author.py、drop.py，再用 run.ps1 的 install 与 sample 模式保存并读回。使用 movie.py、measure.py 生成预览及采样记录。角色源姿势来自 UE 压缩序列，镜头固定，使用 LOD0 原蒙皮和贴图离线绘制。长戟独立播放，使用平地参考。预览未运行游戏 AI、联网或实时 Chaos 布料。原版 20 个动作包、重甲和玩家套装未覆盖。

恢复时按 Before/index.json 仅还原本次源码差异，移出新增的 PriestessGuardDeath.cpp、PriestessGuardDrop.inl 并重编 FPSGAMEEditor。先解除新资源绑定，再按资产规则处理三个新包，保留并行修改。NAS 待备份。

2026-12-27 正式 FPSGAMEEditor Win64 Development 已完成链接。四个相关编译单元、死亡动画两包和落地长戟一包均已登记。平地离线采样中，两种松手动作的武器交接偏差均低于 0.5 mm，双腿最终屈曲约 9°，肘关节约 20°。当前表现使用正式动作离线渲染，未启动 PIE 或实机联机测试。

[归档清单](F:/FPSGAMEData/ArtProduction/PriestessGuardSet20261222/Stage5Lord/DeathR1_20261227/retired.jsonl) 记录 98 个中间帧、临时缓存与编译副本，位于 D 盘工程及 F 盘 FPSGAMEData 各自的 `trash/PriestessGuardDeathR1-20261227`。保留 Work/PriestessGuardDeathR1 的动画读回数据和长戟采样以便复现。
