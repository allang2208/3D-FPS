# 赤角飞蛾 R7 战斗系统加固

[制作和恢复记录](F:/FPSGAMEData/ArtProduction/CrimsonAntlerMoth/CombatR7_20261227/r7.json) · [修改前清单](F:/FPSGAMEData/ArtProduction/CrimsonAntlerMoth/CombatR7_20261227/Before/manifest.json) · [R6 动作和特效](crimson-antler-moth-combat-r6-20261227.md)

适用于 `ACrimsonAntlerMoth`。沿用 R6 的五招和 R5 的受力动作，素材包、碰撞体积、伤害倍率、冷却和状态持续时间均保留。本轮修改了攻击选取、接触距离、推进与预判。主机和客机都要使用更新后的模块，尤其是波与雾的网络序列化格式。

## 距离与接触

[飞蛾参数](../../Source/FPSGAME/Monsters/CrimsonAntlerMoth.h) 通过[位移曲线](../../Source/FPSGAME/Monsters/MothStroke.h)引用[项目统一规则](../../Source/FPSGAME/Monsters/MonsterCombatTuning.h)。对三类近战基础值各应用一次统一倍率。下表按当前 1.5 倍、水平中心距、单位 cm 记录。起手和接触分开判断，不能把突进后移动的距离再算进接触半径。

| 招式 | 起手范围 | 接触范围与动作 |
|---|---|---|
| 赤角重撞 | ≤217.5 | 以空手档扣除出力前约 45 的行程，基础接触 172.5。最多推进 73.6 |
| 翼爪横扫 | ≤262.5 | 持械档扣除首步 18 并加 12 容差。两次接触分别为 256.5、269.5，第二击独立预判 |
| 折翼俯冲 | 245–430 | 长近战接触 285，起手上限另含 145 的接近行程。最多推进 235.2。近攻均冷却时可缩短起手下限，仍需可移动且通道安全 |
| 绯尘翼风 | 340–760 | 第一波 840，第二波 756。提前 0.18 秒锁定朝向 |
| 琥珀催眠礼赞 | 460–1380 | 波前最远 1520，提前 0.21 秒锁定朝向 |

- 两招突进用实际平滑位移曲线和目标水平速度求接触窗口中的首次可达时刻。预判落点调用公共 `MonsterSpellAim`，再从施法者检查遮挡。远程计入传播时间，按中距离档限制上下界，不叠乘近战倍率。
- [运行路径](../../Source/FPSGAME/Monsters/CrimsonAntlerMoth.cpp) 在选择俯冲和锁定方向时检查整个有效行程，包括上升净空、完整 76 cm 直径胶囊和地面支撑。执行时重新限制每一步，遇阻后不补跳。束缚时禁止俯冲和追击，近战按剩余原地接触距离决定。
- 保留三球互斥、镜头保护、通用行为树和地面导航。低障碍阻断直线时可以否决停步，交给既有寻路、局部绕行与同伴避让。默认准备停距 177.5，测试场互斥保底 106。
- 服务器决定移动、发射、伤害与状态。波与雾分别把种类、时间、原点、半径、方向和持续时间作为整体发送。客户端按服务器时钟播放，冻结和解除由动作状态中的暂停年龄控制。长帧重定起始时间，避免表现跑到判定之前。

## 复查与回退

- [后台检查脚本](../../Tools/Monsters/CrimsonAntlerMoth/CombatR7/run.ps1) 以临时目录加载正式模块副本。普通模式运行[单场景检查](../../Source/FPSGAME/Monsters/MothCombatR7Checks.inl)，`-Wire` 使用 [Entry 地图检查模式](../../Source/FPSGAME/Development/MothWireAudit.cpp) 启动本机监听服和一台客机。专用测试角色无正式背包、存档或护甲。命中计数指测试角色收到的伤害调用次数。
- [单场景结果](F:/FPSGAMEData/ArtProduction/CrimsonAntlerMoth/CombatR7_20261227/Checks/20261227-154339/audit.log) 95 项通过。15、30、60、120 Hz 检查最大起手距离，覆盖束缚、门洞、低顶、台阶、柱体、断崖、临时阻挡和同伴避让。只检查了可复现的平地与遮挡场景，尚未遍历正式地牢种子。
- [监听服](F:/FPSGAMEData/ArtProduction/CrimsonAntlerMoth/CombatR7_20261227/Checks/20261227-154216/server.log)与[客机](F:/FPSGAMEData/ArtProduction/CrimsonAntlerMoth/CombatR7_20261227/Checks/20261227-154216/client.log)分别设置 PktLag 55 ms、PktLoss 2%。五招按顺序触发，服务端命中 1、2、1、6、1，客机本地伤害调用为零。已覆盖动作、突进位移、三道波与眠雾生灭。未做公网、重连和跨地图联机验收。
- [独立距离计算](../../Tools/Monsters/CrimsonAntlerMoth/CombatR7/reach.mjs) 采用 14 种帧率和 100 种起始相位。计算结果仅代表本版无遮挡的直线运动。
- 恢复时对照本批次 Before 与 Installed，仅回退飞蛾头文件、实现及对应文档，撤下新增的 `MothStroke.h`、`MothCombatR7Checks.inl`、`MothWireAudit.h/.cpp` 与 CombatR7 检查工具，再统一构建 FPSGAMEEditor。保留 R6 资产和其他并行修改。临时宿主收尾见[退役记录](F:/FPSGAMEData/ArtProduction/CrimsonAntlerMoth/CombatR7_20261227/retired.json)。
