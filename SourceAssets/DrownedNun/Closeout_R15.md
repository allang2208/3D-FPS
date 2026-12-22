# 枯枝兜帽 R6 与溺亡修女 R14 · R15 联机和资源收尾

2026-12-22 · [项目索引](../../Docs/Production/README.md) · [枯枝兜帽版本](../BriarHood/README.md) · [修女成品输入](Final_R16.md) · [复查工具](../../Tools/Monsters/DrownedNun/CloseoutR15/README.md) · [汇总](F:/FPSGAMEData/ArtProduction/DrownedNun/20261222-CloseoutR15/closeout.json)

## 已核对的范围

| 对象 | 具体范围 | 证据 |
|---|---|---|
| 枯枝兜帽与园艺剪 | F6 注册、共享怪物 AI、三招、五次合刃、冲刺截停、多人命中、独立五秒流血、遮挡、无敌、受击、击倒、回握起身、死亡片段、离开和回到网络相关范围 | [弱网 150/150](F:/FPSGAMEData/ArtProduction/DrownedNun/20261222-CloseoutR15/Wire/20261222-180803-037-BriarHood-Listen-Lag-Extended/results.json) · [专服 124/124](F:/FPSGAMEData/ArtProduction/DrownedNun/20261222-CloseoutR15/Wire/20261222-181303-258-BriarHood-Dedicated-Extended/results.json) |
| 溺亡修女与石盆 | F6 类、四种攻击的距离和伤害、冲撞及水弹连续出手、横扫遮挡、9 米涌泉、九处声点、三发轨迹、实际扣血、击退、开盾与冷却、实时及回溯盾面、HUD、破盾和自然消散、击倒转击退、死亡复制 | [弱网 58/58](F:/FPSGAMEData/ArtProduction/DrownedNun/20261222-CloseoutR15/Wire/20261222-181513-443-DrownedNun-Listen-Lag-Extended/results.json) · [专服 58/58](F:/FPSGAMEData/ArtProduction/DrownedNun/20261222-CloseoutR15/Wire/20261222-181521-315-DrownedNun-Dedicated-Extended/results.json) |
| 正式资源 | 两个目录合计 117 包、21 段锁根动作、43 个音频和 27 张可流送纹理。骨骼、刚体、约束、衣料映射、材质槽、细节等级以及五个安装文件逐项核对 | [正式包 42/42](F:/FPSGAMEData/ArtProduction/DrownedNun/20261222-CloseoutR15/proof.json) · [基线](F:/FPSGAMEData/ArtProduction/DrownedNun/20261222-CloseoutR15/Read.json) · [安装后](F:/FPSGAMEData/ArtProduction/DrownedNun/20261222-CloseoutR15/Published.json) · [渲染数据](F:/FPSGAMEData/ArtProduction/DrownedNun/20261222-CloseoutR15/Final.json) |

- 通过独立档案和本机 UDP 运行四组无窗口进程。弱网监听服务器和客户端分别注入 60 ms 延迟与 3% 丢包，远端另设 3 秒时钟偏差。专用服组不注入弱网。每组按相同模块哈希启动主客两端。原始记录已入 [D 盘隔离区](D:/FPS3D/FPSGAME/trash/GarmentLabFinal20261222/Saved/Automation/LordsR15/)。联机断言合计 390/390，其中包括事件个数、次序和每阶段的多项断言。
- 枯枝兜帽按 R6 的第 24 帧和第 22、34、52、64、89 帧结算，帧号从 0 起。弱网下五连逐层过期实测 5.006–5.060 秒，空地冲刺 528 cm。五连与重入场景给目标临时击退豁免，使其留在判定区，验证每剪一次而非强制命中。正常战斗中玩家可脱离范围。
- 修女首轮暴露出目标档案会修正临时生命上限，造成测试误报。修正夹具使用实际最大生命，并在伤害确定时独立记录。护盾自然结束时也发现 HUD 比水面先隐藏一帧，已同步修正。最终两组都读到盾量 300 → 180 → 0，破盾只结算一次水环，第二次开盾 5 秒到期无水环。修女专服不取动态水缓存和音效。测试用已确认的枪击输入启动水盾，再做真实轨迹和服务器回溯相交及扣盾。没有从持枪背包重演所有枪族开火与扣弹，穿透账本改动仅做代码核对和编译。
- 运行器使用 NullRHI 和禁声音，覆盖动画时钟、骨点或片段和音效派发，未验收画面和听感。T3 房间锚点、注册、预加载与打包目录走源码核对。未跑公网、完整地牢或 GPU 帧耗时。最后对修女尸体的冻结布料加了 LOD 保持，已构建，四组网络数据采于此项之前。

## 修复与性能取舍

- 园艺剪冲刺使用 [实体接触限制](../../Source/FPSGAME/Monsters/BriarHoodAttacks.cpp)，玩家侧闪时仍可通过，避免把身体重叠当作有效位移。攻击选择和伤害标准不变。
- [服务器射击结算](../../Source/FPSGAME/Multiplayer/ColdSteelPlayerHitSettlement.cpp) 按先接触的水盾消耗剩余穿透次数，保护穿透武器和副手授权记录。修复水盾时钟先后到达、盾面与数值到期不一致。独立飞行水弹停止后及时释放。攻击水流可在角色离开镜头时继续显示，待机滴水仍受可见性控制。专服死后停止动作更新。
- 两个角色均使用蒙皮，修女还有 Chaos 和单层水。剪刀与石盆均在各自骨骼网格中。水弹为受光半透明。上述网格保留 Non-Nanite，采用普通三级 LOD，关闭网格硬件光追支持。水效组件禁用光追、距离场影响与贴花，46 米剔除。动态水面预留顶点和三角形提交空间。盾面沿用引擎球体，不改共享基础包。两份制作用布料代理不直接在游戏中绘制，保留单级。
- 角色近景与导入版保持一致。枯枝兜帽 79 骨、20 个刚体、18 个约束。修女 95 骨、19 个刚体、18 个约束、11 个活动分段，LOD0 六块布料有效，异常映射 0。仅在布料实际更新、淡出和最终固定褶皱需要时保留修女 LOD0。中远景以骨骼形态呈现。

| 网格三角面 | 原始 LOD0 | LOD1 | LOD2 |
|---|---:|---:|---:|
| 枯枝兜帽含园艺剪 | 197,705 | 104,783 | 52,391 |
| 溺亡修女含盆水 | 198,076 | 104,979 | 52,489 |
| 水弹 | 8,102 | 3,970 | 1,782 |

[几何和纹理预算](F:/FPSGAMEData/ArtProduction/DrownedNun/20261222-CloseoutR15/budget.json) 记录了涌泉 60,384 三角面和横扫 43,838 三角面的单帧峰值。DNW2 约 62 MB，26 张 4K 贴图允许流送。多个修女并场时，半透明覆盖面积、布料和动态水形仍有成本。源文件大小不等于显存，面数下降也不代表相同比例的帧率提升。

## 落盘与恢复

[Editor 最终构建](F:/FPSGAMEData/trash/GarmentLabFinal20261222/ArtProduction/DrownedNun/20261222-CloseoutR15/Build-181819.log) · [安装清单](F:/FPSGAMEData/ArtProduction/DrownedNun/20261222-CloseoutR15/installed.json) · [正式进程读回](F:/FPSGAMEData/trash/GarmentLabFinal20261222/ArtProduction/DrownedNun/20261222-CloseoutR15/Published-181457.log) · [变更前清单](F:/FPSGAMEData/trash/GarmentLabFinal20261222/ArtProduction/DrownedNun/20261222-CloseoutR15/Previous/manifest.json)。

- [工程 Content](../../Content/Monsters/) 联接 [F 盘正式包](F:/FPSGAMEData/Content/Monsters/)。发布文件合计 111,326,622 字节，包括三份网格和两份距离策略。独立宿主在两次后台 Python 脚本结束清理时出现访问异常，已保留 [制作日志](F:/FPSGAMEData/trash/GarmentLabFinal20261222/ArtProduction/DrownedNun/20261222-CloseoutR15/Fit-180522.log) 与 [重载日志](F:/FPSGAMEData/trash/GarmentLabFinal20261222/ArtProduction/DrownedNun/20261222-CloseoutR15/Final-180728.log)。两次均在完成标记后退出异常。正式工程随后以独立进程成功读回，安装哈希与宿主相符。
- 回到 R14/R6 前先保护当前版本。仅按 Previous 清单恢复对应的三份原网格和本批涉及的代码段，配套处理新增的 LOD 策略及 DrownedNunWire.cpp。共享文件不要整份回写。重新构建 FPSGAMEEditor。没有改动原始 Blender 母版、角色动画或原图。未进行 NAS 发布。
- 后续按用户要求把旧批次日志、宿主与修改前快照移入同盘 trash。实际目录、复作输入及恢复方法见[最终交接](Final_R16.md)。
