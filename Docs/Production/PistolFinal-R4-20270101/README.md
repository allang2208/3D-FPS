# 手枪六项收尾 R4　2027-01-01

[统一台账](../outputs/01a2c531-56c9-7e02-be13-bb10765ae3aa/FPSGAME_唯一制作源收束台账.xlsx) · [增量回读](ledger.json) · [R2 复用关系](../PistolChecks-R2-20270101/Reuse.md) · [R3 双持](../PistolDual-R3-20270101/README.md) · [复核入口](../../../Tools/AssetHygiene/PistolFinal-R4-20270101/README.md)

**本轮 11 条通过，已在原编号回填。** 六个专项全部勾选。360 条中 336 条通过、24 条有依据排除，手枪专项无受阻明细。对照开工快照，另外 349 行内容和证据不变。已等父目录读取保护全部释放并比对备份哈希后才修改游戏源码。

## 逐项结果

|结果|原编号|对象|证据|
|---|---|---|---|
|✓|BOOK-HG01|主书配 M1911|[40 项](BookR4-result.json)|
|✓|BOOK-HG02|主书配 Pit Viper 2011|[40 项](BookR4-result.json)|
|✓|BOOK-HG03|主书配 G18|[40 项](BookR4-result.json)|
|✓|BOOK-HG04|主书配沙鹰|[40 项](BookR4-result.json)|
|✓|BOOK-HG05|主书配 Dan Wesson 715|[40 项](BookR4-result.json)|
|✓|BOOK-HG06|主书配 RSH-12|[40 项](BookR4-result.json)|
|✓|HG03/magazine/g18_drum_50|G18 大弹鼓冲刺|[26 组、1,690 帧](DrumR4-result.json)|
|✓|HG02/tactical/blessed_laser|Pit Viper 赐福激光|[首连 6 组、重连 6 组](LaserR4-result.json)|
|✓|AXE/blade_2/knife_mark_wing|折翼纹|[6 种斧刃](PI-OTHER.json)|
|✓|AXE/blade_2/knife_mark_knot|环结纹|[6 种斧刃](PI-OTHER.json)|
|✓|AXE/blade_2/knife_mark_peaks|三峰纹|[6 种斧刃](PI-OTHER.json)|

## 使用边界

- [成对装备规则](../../../Source/FPSGAME/UI/ColdSteelPistolPairRules.h)只拒绝主手元素炼金魔法书配副手手枪。两组按 6/8、9/11 分开检查。背包、仓库和夹层按最终排列判断，交换也不能绕过。快捷装备跳过非法位置。反向主枪副书及主书副火把保留。实测先放书、先放枪、跨组、直接交换、背包和容器、快捷目标、服务端装备事务拒绝及反向保护，见 [240 项原生检查](BookR4.json)。
- 旧档原有违规组合先将副枪按原实例放回背包。背包没有足够占格时，优先保留双方物品，由代码在同一组换成主枪副书。隔离档验证了归包分支，未另造满背包或修改玩家存档。服务端装备拒绝通过隔离处理函数验证，未执行公网换装。
- [G18 冲刺修正](../../../Source/FPSGAME/Characters/FPSBodyDualPistolSource.inl)仅在实际装着对应弹鼓的一侧，对第三人称冲刺后摆整臂做外展。原厂和 Pulse18 枪身分别检查六款枪互配的左右顺序与双鼓，65 帧覆盖原先穿入 3.544 cm 的首帧。[检测结果](DrumR4.json)共 393 项通过。手臂、枪身与挂件在采样帧的躯干穿入值均为零。原有装卸和 399 项装填检查沿用 R2。
- [Pit Viper 远端表现](../../../Source/FPSGAME/Characters/FPSPlayerBodyLaser.cpp)对双持实例、动作绑定、配件可见性及激光类型逐项匹配。首连与重连均先等待新实例就绪，保持超时失败和光束过期条件。原厂、DEB01、VB05 三种枪身交换红色和赐福激光，检查两侧独立挂点与远端采样。[主机](LaserR4/host.json) · [客机](LaserR4/client.json) · [重连](LaserR4/rejoin.json)。没有把本机无渲染结果扩展为公网和画面验收。
- [战斧原厂承载网格](carrier-update.json)按作者配方恢复专用材质槽，未把纹章映射到握柄和柄尾共用的槽。首次比较几何包围盒时字符串检查中止，确认磁盘未变后按坐标复核。仅保存单个 UE 网格。新进程中三种纹章在六种斧刃上分别加载、替换和还原，[18 个材质组合](carrier-read.json)均通过。同步保留前批各纹章的 12 个手枪搭配记录。未改其他枪的挂件、数值、共用纹章材质或配置表。

## 版本与恢复

[构建证据](build-v1.json)对应 V4.2 隔离编译、全量链接和正式发布。三组手枪检查加载相同模块。[源码明细](source-v1.json)按文件保存改前、改后摘要。按需从 [F 盘本批备份](F:/FPSGAMEData/RetiredSources/待转存NAS/武器/手枪/PI-FINAL-R4/20270101-1334/) 的 PistolInputs 和 Hatchet 子目录逐项合并恢复，先核同路径是否有后续修改。未覆盖其他任务的登记。台账备份只用于追溯，禁止整本回退。

OH02 保留原始网格及导入用槽名，独立槽为 UE 运行时修订。[单网格隔离重建](carrier-rebuild.json)使用正式 OH02 制作源，顶点、面、法线和 UV 与认可记录一致。重新导入时应按 Factory.json 的 target_slot 恢复运行时槽，再由独立进程回读。[人工清退](working-copies.json)仅含本批 3 份临时重建副本。正式网格与来源保留，发布快照和工具在 HatchetProof。
