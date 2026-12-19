# DE-50X × V9　R9 检查片

[有声播放器](Index.html) · [完整七段](Set_R9.mp4) · [末发后锁与空仓换弹](LastEmpty_Clean.mp4) · [检视时的弹匣比例](Scale.gif)

| 检查项目 | GIF | V9 带声视频 | 原版与 V9 同步对照 |
|---|---|---|---|
| 末发、后锁、空仓换弹 | [原速](LastEmpty.gif) · [慢放](LastEmpty_Slow.gif) | [整段](LastEmpty_Clean.mp4) | [原速](LastEmpty_Wide_1x.mp4) · [1/3 倍](LastEmpty_Wide_Slow.mp4) |
| 普通换弹 | [双弹匣交接](Reload.gif) | [整段](reload_Clean.mp4) | [原速](reload_Wide_1x.mp4) · [1/3 倍](reload_Wide_Slow.mp4) |
| 普通检视 | [完整动作](Inspect.gif) · [等比例跟随](Scale.gif) | [整段](inspect_Clean.mp4) | [原速](inspect_Wide_1x.mp4) · [1/3 倍](inspect_Wide_Slow.mp4) |

双栏左边按原包 MDL 离线播放，手臂用本地 HEV 模型，右边为 V9 与 DE-50X。GIF 无声音。原速和慢放视频均为 60 fps，慢放把每个声音事件挪到对应的慢放时刻，保留录音本身的音调。弹匣跟随图使用同一追踪框，从左到右是原包、R8、R9。三个画面共用同一投影和裁切中心，没有按单个弹匣的轮廓分别放大。

## 动作与接触

- 按相同场景比例排除隐藏在画外的备用模型和弹药子网格后，原包弹匣壳的纵向包围长度为 14.31，R8 为 11.61，R9 为 14.32。只比较游戏模型空间。两只弹匣都更新了网格，保留原 UV 和材质。主体加长，重新适配握把中心线、外形和底板。没有在抛接时动态缩放。
- 普通换弹只保留 reload P0，左手分指抓持两只弹匣。空仓换弹只保留 reload_empty P0，按原包的画外切换处理甩离和补入。检视调整接回、握持和回插，同时约束右手中指、无名指和小指贴合 V9 已选握姿。[尺寸对比](Scale_058.jpg) · [接回](Scale_141.jpg)
- 末发为 fire_last P0，14 个样本按 60 Hz 播放，叠加 empty_offset P1。该参数来自运行时空仓标志，离线版在首个开火事件处切入。后锁一直延续至空仓换弹的套筒回位。按源动作首尾时间算，末发约 0.217 秒，换弹约 2.267 秒。连播去掉了接缝处的重复端点。对比片另留 0.4 秒起始画面和枪声衰减时间。
- 读取包内 4 条末发事件和 9 条空仓换弹事件。末发机械声按声音表实际启用的文件播放，随机音高范围 80–90 固定取中值 85。扳机释放以骨骼回程估算。未叠加基础包的通用装备声、场地反射、额外震屏、枪口焰或抛壳粒子。项目弹匣保持原有封闭式外观，未增加原版的黄铜弹药细节。

## 检查范围

[七条动作的几何与声音记录](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleArt20261216/Motion_R9/Report.json) · [声音事件](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleArt20261216/Motion_R9/SoundEvents.json) · [弹匣对比数据](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleArt20261216/Motion_R9/Prop.json)

在 180 Hz 下检查了 6,730 个姿势。对单手非相邻面、双手和道具、两只弹匣之间做了三角面检查。本轮采样未检出单手非邻接三角面自交、手与道具相交或两只弹匣互相穿过。双手保留轻微重叠，左手采样点进入右手表面的深度估算峰值，普通换弹约 1.36 毫米，末发和空仓换弹约 1.40 毫米，检视约 1.42 毫米。持握区间的指腹距离单独列在检查记录中。未将弹匣进入实心外观握把的预期遮挡计入碰撞。重新打开母版后抽取 49 个时间点与单段手模求值结果对照。影片用于离线制作，未做 UE 实机验证。
