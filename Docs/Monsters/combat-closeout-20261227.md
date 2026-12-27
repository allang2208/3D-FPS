# 手脑、赤角飞蛾与秘陵祭卫 · 战斗收尾记录

## 正式内容

- [手脑 R10](handbrain-blood-sigil-r10-20261227.md) 读取正式蓝图，身体为 `SK_HandBrain_R2`，冠手为 `SK_HB_Crown_R3`。掌心材质指向 R10 单个红色法阵。近景沿用 R9 双手版，命中和闪避轨迹各有 257 个采样点。服务器给出 0.50 秒反应期，原有伤害和 0.8 秒基础禁锢不变。左右横扫和砸击没有地面红圈。
- [飞蛾 R7](crimson-antler-moth-combat-r7-20261227.md) 使用统一近战距离、曲线预判和实体接触系统。R6 的五招和 R5 的击倒、挣扎、复飞、死亡沿用原包。开发菜单、预载、怪物属性、韧性、弱点及 Cook 目录已接入。代码与数据检索未发现明确的自然刷怪池条目。本次没有调整刷怪表。
- [祭卫死亡](priestess-guard-death-r1-20261227.md) 按站立或倒地分支移交长戟。长戟只有表现，不进拾取物清单。真实击杀的[重铠套装图纸](../UI/equipment-plans-20261212.md#秘陵祭卫掉落-armordrop1)走权威共享掉落。叶穴生还者的剧情奖励独立结算。

## 实际模型与性能

[正式资源回读](F:/FPSGAMEData/ArtProduction/Monsters/CombatCloseout_20261227/Checks/20261227-155336-assets/assets.json)按蓝图、特效集和运行时加载路径取样。下表单位是顶点数，不是三角面数。10 个网格均为 Non-Nanite。当前工程使用骨骼多级 LOD、移动武器 LOD 及少量特效代理，未发现应补开 Nanite 的不透明高模静态场景件。

| 网格用途 | LOD0 | LOD1 | LOD2 |
|---|---:|---:|---:|
| 手脑本体 | 175195 | 102960 | 49831 |
| 头冠手 | 42804 | 26703 | 14675 |
| 软体尸体 | 142630 | 77476 | 34612 |
| 鬼手 | 18275 | 9129 | 4091 |
| 飞蛾 | 108464 | 33001 | 18320 |
| 祭卫 | 177628 | 119501 | 70321 |
| 脱手长戟 | 6671 | 3561 | 1539 |
| 加法旋风拖尾 | 23448 | — | — |
| 碎屑 | 240 | — | — |
| 特效平面 | 4 | — | — |

旋风拖尾仅在旋风斩期间可见，7,816 个三角形、一个绘制分段，50 米剔除，关碰撞与阴影。另两个代理分别为 80 和 2 个三角形。手脑身体保留四张可流送的 4K 源纹理。近景鬼手保留高精度，世界鬼手强制使用次一级细节。祭卫近景有 14 个分段，布料只在最高细节启用。多只近景怪物、软体尸体和半透明效果叠加仍需考虑 GPU/CPU 预算。本次无窗口检查不能替代 GPU 帧耗时测试。

## 本轮修复

1. 施法原点为回推的时间，不能用正负号判断锁喉是否有效。改用结束时间判断，并保留另一个来源施加的独立束缚。客机只在收到自己的新禁锢时计算一次本地到期时间。发生极端时钟差时以上限时长保护，服务器提前解除仍然有效。通用状态和 HUD 只在截止时间匹配时使用这份校正。
2. 飞蛾特效复用渲染线程已放手的帧缓存，收紧纯近战特效的剔除包围范围。攻击结束后回收缓冲，等待特效激活时不再逐帧重复开 Tick。
3. 手脑和祭卫禁用无用的光追可见性及距离场光照贡献。祭卫死亡动作、落戟与最后一帧对齐后停掉角色和骨骼更新，保留原有 18 秒尸体清理时间。专用服不生成长戟、法阵或第一人称手部。

## 检查结果

| 项目 | 范围与证据 |
|---|---|
| 手脑单场景 | [初次检查](F:/FPSGAMEData/ArtProduction/Monsters/CombatCloseout_20261227/Checks/20261227-155555-brain/audit.log)出现 2 项解除失败。[复测](F:/FPSGAMEData/ArtProduction/Monsters/CombatCloseout_20261227/Checks/20261227-160840-brain/audit.log) 77 项通过 |
| 手脑联机 | 模拟 65 ms 延迟、3% 丢包。[初次客机](F:/FPSGAMEData/ArtProduction/Monsters/CombatCloseout_20261227/Checks/20261227-155952-hbwire/summary.json)有 5 项失败。[监听服 12 场景](F:/FPSGAMEData/ArtProduction/Monsters/CombatCloseout_20261227/Checks/20261227-161026-hbwire/summary.json)与[专用服 11 场景](F:/FPSGAMEData/ArtProduction/Monsters/CombatCloseout_20261227/Checks/20261227-162615-hbwire/summary.json)复测通过，包含躲出、圈内移动、打断、净化、重新进入相关范围、两侧横扫、砸击、嚎叫和死亡 |
| 祭卫单场景 | [72 项通过](F:/FPSGAMEData/ArtProduction/Monsters/CombatCloseout_20261227/Checks/20261227-162945-guard/audit.log)，含两种死亡动作、受击代理和叶穴生还者结算 |
| 祭卫联机 | [监听服](F:/FPSGAMEData/ArtProduction/Monsters/CombatCloseout_20261227/Checks/20261227-163531-guardwire/server.log)和[专用服](F:/FPSGAMEData/ArtProduction/Monsters/CombatCloseout_20261227/Checks/20261227-162853-guardwire/server.log)均在 55 ms 延迟、2% 丢包下通过。专用服检查模块使用同一批运行时编译产物，监听服另用正式编译模块复测。每端观察到两只守卫、两卷不同实例的图纸。服务端以客机库存提交同一拾取两次，仅第一次成功。双方地面数量同步回到一卷。清场移除存活怪物不产生掉落。另核对正式数据表的 5 个部位各有对应配方 |
| 飞蛾单场景 | [95 项通过](F:/FPSGAMEData/ArtProduction/Monsters/CombatCloseout_20261227/Checks/20261227-163004-moth/audit.log)，含攻距、四档帧率、遮挡、低顶、断崖、门洞和同伴避让 |
| 飞蛾联机 | [监听服](F:/FPSGAMEData/ArtProduction/Monsters/CombatCloseout_20261227/Checks/20261227-163037-mothwire/server.log)与[专用服](F:/FPSGAMEData/ArtProduction/Monsters/CombatCloseout_20261227/Checks/20261227-163418-mothwire/server.log)均使用 55 ms 延迟和 2% 丢包。客机看到了五种动作、突进、三道波前与眠雾生灭。服务端按 1、2、1、6、1 结算，客机本地伤害调用为零 |

[收尾回执](F:/FPSGAMEData/ArtProduction/Monsters/CombatCloseout_20261227/review.json) · [本轮工作文件去向](F:/FPSGAMEData/ArtProduction/Monsters/CombatCloseout_20261227/retired.json)

所有网络检查均使用本机独立进程和临时测试档，未走公网或打包 EXE。测试宿主在部分运行结束后等待异步编译，工具在取得结果后只关闭本轮对应的超时进程。专用服日志中另有练习靶字体加载错误，文件在正式目录存在。飞蛾的测试地板未参与网络复制，也有组件未映射警告。两者均未使本轮战斗检查失败，未顺带修改练习靶或其他系统。

## 检查与恢复

[运行工具](../../Tools/Monsters/CombatCloseout20261227/UE/)在本轮独立宿主读取原版资产。主客机各用独立的临时测试档，联网只连接本机。新增的[图纸检查](../../Source/FPSGAME/Development/GuardDropWireAudit.cpp)验证重复致命伤、重复死亡通知、非击杀清场、晚进入相关范围、地面实例一致性和同一拾取物的重复请求。

恢复依据见[修改前清单](F:/FPSGAMEData/ArtProduction/Monsters/CombatCloseout_20261227/Before/manifest.json)和[状态同步备份](F:/FPSGAMEData/ArtProduction/Monsters/CombatCloseout_20261227/Before/network.json)。按前后版本差异还原本轮涉及的行，保留并行编辑。撤下新增检查类需要同步移出 GuardDropWireAudit.h、GuardDropWireAudit.cpp 并重新编译 FPSGAMEEditor，模型和动画无需回退。
