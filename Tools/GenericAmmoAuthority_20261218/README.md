# 通用枪械的服务端弹药账本与主神空间换弹

2026-12-18 · FPSGAMEEditor Win64 Development

[核验汇总](F:/FPSGAMEData/ArtProduction/GenericAmmoAuthority_20261218/R1/verified.json) · [常规双端](F:/FPSGAMEData/ArtProduction/GenericAmmoAuthority_20261218/R1/LAN01/host.json) · [弱网双端](F:/FPSGAMEData/ArtProduction/GenericAmmoAuthority_20261218/R1/Weak01/host.json) · [主神空间](F:/FPSGAMEData/ArtProduction/GenericAmmoAuthority_20261218/R1/Range02/range.log)

## 机制

- 通用枪械和三款独立狙击枪按玩家 Pawn、武器实例与开火序号校验。服务端射击请求获准时扣掉本次发射的弹量，保留扣弹前的枪械、弹种和耗弹数。空枪、穿透、汇聚和多发齐射不会在命中时再扣一次。手枪与管式霰弹枪继续使用已有发射执行器。
- 所有者先预测弹量，按服务器回执更新对应枪械，再应用尚未确认的后续射击。射击仍使用原来的可靠请求，新增的单次回执不发送整份档案。服务端扣弹后同步角色显示缓存，避免离场存档以旧弹量回写。
- 换弹由服务器按实际改造后的容量、动作和时间计算，装入前取消不扣备弹，装入后未完成上膛或关盖时保留待完成标记。主副枪切换沿用按序请求，旧档案上传不能改回已结算的弹量。Saiga 与管式霰弹枪共用 12 号弹药袋，其余长枪和手枪沿用同一弹药袋回执，避免同口径重复入账。
- 主神空间的无限备弹模式对已启用且兼容的枪弹生效。弹种选择、轮盘、换弹数与 HUD 共用判定。更换弹种仅退还真实剩弹，无限补入的部分记在 VirtualMagazineAmmo。弓箭、配件数值、枪械伤害和容量均未调整。沿用游戏原有的房间和开发模式开关。

## 实测

正常网络和弱网各运行一个本机 UDP 监听主机及一台客机。首台客机退出后，启动新的客机进程连接同一主机。弱网在两端的 UE 网络驱动各设置 PktLag=85 ms、PktLoss=5%。这是模拟设置，未统计实测 RTT 与丢包率。

| 项目 | 两轮一致的结果 |
| --- | --- |
| 未命中与重复序号 | 3 发起始，两次实际射击及一次重发请求后剩 1 发 |
| 提前取消、常规补弹 | 取消后仍为 1 / 100，补满后为 30 / 71 |
| 191 和 201 切换 | 副枪从 3 发变 2 发，191 已装弹量保留 |
| 两种零库存弹药 | DBP10 和 DBP191 都能装入 30 发，虚拟弹不退入弹药袋 |
| 退出并以新进程重连 | 恢复 DBP191 的 29 发及另一把枪的 2 发，覆盖测试用旧数据 |
| Saiga 同一发两次目标接触 | 服务端接受两份目标记录，仅扣 1 发，3 发变 2 发 |
| 空仓装入后中断和续上膛 | 两阶段均为 30 / 70，不重复扣备弹 |

范围为真实本机双进程 UDP 和无渲染游戏运行。测试固定角色及隔离档案，穿透用动态生成的两个目标调用正式的服务端命中准备路径，未测实景弹道和伤害。重连通过新连接、房间缓存与旧档合并路径检查，未覆盖主机进程重启、断电或公网。主神空间直接加载 DayNight_Lighting，191 的 9 项检查通过。未逐枪实射全目录，也未目视检查 HUD。启动日志有 GameFeatures 和 Python 工具集注册错误，枪口及抛壳挂点在初始加载时曾未就绪，随后均出现 GUNPLAY_FX_READY。未修改相关插件或特效。

## 制作和恢复

- 工程 D:/FPS3D/FPSGAME。主入口 Source/FPSGAME/Multiplayer/ColdSteelMagazineAuthority.cpp、ColdSteelGenericLaunch.cpp、ColdSteelPistolAuthority.cpp、ColdSteelPistolRecovery.cpp，轮盘和本地换弹位于 Source/FPSGAME/UI 与 FPSGAMECharacter 系列。正式模块 Binaries/Win64/UnrealEditor-FPSGAME.dll。
- Tools/GenericAmmoAuthority_20261218 下 run_pair.ps1 和 run_range.ps1 用独立批次名复跑。Work/GenericAmmoAuthority_20261218 保存原始日志与独立 UserDir。首次 Range01 停留在菜单，未计入结果，Range02 跳过菜单。测试未替换正式玩家档案。
- F:/FPSGAMEData/ArtProduction/GenericAmmoAuthority_20261218/R1 保存 Before、After、构建和测试记录。恢复按 verified.json 的 backup 和 new 项合并，保留其他并行修改后重新编译。网络结构有更新，主机与客机需同版。未新增 Y 盘备份。
