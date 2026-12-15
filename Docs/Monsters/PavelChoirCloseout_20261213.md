# 深渊鸣母与侵蚀魔法师 · 2026-12-13 收尾 R1，12 月 15 日复核 R2

本次覆盖两只首领及对话中直接接入的动作、装备、特效和软体。制作入口为 [鸣母](../../Tools/Monsters/AbyssalChoirMatriarch/) 和 [法师](../../Tools/Monsters/ScorchedFireMage/)。工程 `Content` 联接到 `F:/FPSGAMEData/Content`，运行时仍用 `/Game` 包名。

## 战斗与联机

- [鸣母](../../Source/FPSGAME/Monsters/AbyssalChoirMatriarch.cpp)由服务器选招、选爪和结算。撕咬 470 / 510 cm，横扫 530 / 570 cm，左右共用 5 秒冷却。横扫按有效伤害击退 350 cm，玩家沿用权威位移和拥有者校正。尖啸从口部向前 25 m，提前量在锁向前计算。晶翼风暴固定 120°、15 m，每轮每目标至多一次物理伤害及 5 层流血。移动速度 154.8 / 408 cm/s，按速度采样步态。
- [尖啸](../../Source/FPSGAME/Monsters/AbyssalChoirSonic.cpp)和[晶翼风暴](../../Source/FPSGAME/Monsters/AbyssalChoirVolley.cpp)沿用服务器起始时间、动作序号和锁定原点。重新进入相关范围时，即使漏收中间待机也清空上一招的声音和遮挡缓存。同一次动作的锁向更新保留缓存。混合进度按动作时间还原，未见过活体姿势的客机根据死亡时钟取样倒伏动画，避免站姿重摔。
- 权威端持续更新命中骨骼，客机活体启用 URO 及按可见性更新。专用服死亡后关闭纯表现用的软体与动画更新，保留死亡复制、经验和回收计时。可见端仍各自模拟软体，落地细节可能不同。声波和飞行碎片关闭阴影、光追、距离场与贴花，喉灯无投影或雾散射，带距离渐隐。
- [法师](../../Source/FPSGAME/Monsters/ScorchedFireMage.cpp)两款重拳均使用复制动作时钟，移除单独的蓄力广播，晚进按已过时间重建 76 条光丝，单批更新。起手 362.5 cm，结算 418.75 cm，统一遮挡查询，击退和眩晕分别尊重免疫。复用被侵蚀的左手拳风和命中声。命中音与瞬时火花仍依赖非可靠广播。去掉配置阶段的重复属性初始化。
- [阈值爆破](../../Source/FPSGAME/Monsters/ScorchedFireMageNova.cpp)在敌对常规战斗按 75%、50%、25% 逐段锁血，5 秒保护包含伤害、状态和外力位移，爆破结算后解除。75 m 由施法者中心到目标躯干，石柱遮挡生效。相邻阶段连续触发时保留上一波的原点和扩散时间，仅重叠时才另建一组表现组件。普通法术成功释放后共用 2 秒冷却，重拳和强制阶段不受其限制。法术书试炼原有投降和友军规则保留。

## 资产与性能

下表单位为每级三角面数。活体、衣物和软体使用蒙皮，声波、光丝、护罩和冲击波使用加法或半透明材质，飞行碎片是低面动态实例。以上网格均保留非 Nanite。材质支持 Nanite 不代表网格启用了 Nanite。

| 运行时模型 | LOD 三角面 | 用途及碰撞 |
|---|---|---|
| SK_Choir_V2 | 190043 / 87419 / 34207 | 25 个查询体，24 个约束 |
| SK_Choir_Grounded | 190043 / 87419 / 43709 | 636 个节点，要求接地后休眠。沿用软体约束，不另加骨骼刚体 |
| SM_Choir_Sonic | 43120 / 24124 / 12856 | 单波，按声波配方减少环向采样，保留 UV 亮度和径向剖面 |
| SM_Choir_ShardFlight | 725 / 377 / 167 | 120 个 ISM 实例，飞行专用晶石材质，无实体碰撞 |
| SK_Jason_Base | 60816 / 30406 / 12162 | 共享法师身体，17 个物理体、16 个约束 |
| SK_ScorchedFireMage_Head | 65340 / 31362 / 15680 / 7840 | 同步主骨架，无附加碰撞 |
| SK_Pavel_ScholarRobe_A | 62097 / 23999 / 10499 | 法师独立坎肩和长袍，沿用衣料解算 |
| 观星手套、裤、靴 | 21999 / 11439 / 5719；17999 / 8639 / 4319；24000 / 10798 / 6020 | 共享衣物，无独立碰撞 |
| NovaDome / NovaWake / NovaScale / EnergyLine | 7504、2304、64、64，均为单级 | 短时半透明罩、波面、方片和光丝。移除了光丝自带的简单碰撞 |

共享法杖的头晶、冠部、魔力线各 4 级，符文和尾饰仍为单级 3916 / 4980 面。它们也用于玩家装配，未改共享模型。旧版死亡模型和原矿石碎片保留作重建输入。鸣母 3 张 4096² 贴图，法师头部 4 张及晶格 1 张 2048² 贴图均允许流送。基础色和自发光使用 sRGB，法线和掩码使用线性采样。不能用网格减面数推算帧率，实际 GPU 时间与透明叠绘仍需单独测量。

## 恢复与证据

- 改动前正式资产读回（本机记录） · LOD 保存日志（本机记录） · [备份目录](F:/FPSGAMEData/ArtProduction/AbyssalChoirMatriarch/Closeout_20261213/Before/Content/) · [保存包 SHA-256](F:/FPSGAMEData/ArtProduction/AbyssalChoirMatriarch/Closeout_20261213/saved.json)。备份四个原包，新建 `CorpseV2/DA_Choir_GroundedLOD`。本批待 NAS 备份。
- [声波配方](../../Tools/Monsters/AbyssalChoirMatriarch/sonic_wave.py)在 Blender 后台读取 [SonicV1](F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/AbyssalChoirMatriarch/SonicV1_20261212/)，追加 `FBX/SM_Choir_Sonic_LOD1.fbx` 与 `LOD2.fbx`。[LOD 处理脚本](../../Tools/Monsters/AbyssalChoirMatriarch/closeout_lods.py)使用 `CHOIR_SOURCE` 指向此目录，`CHOIR_BATCH` 指向上述收尾目录。尸体从已完成软体绑定的 LOD0 减面，禁止直接使用活体 LOD。原重导入口也已接入。
- 两只怪物均有属性入口和预加载分支，相关路径由 `DefaultGame.ini` 的 MineZombies、ScorchedFireMage、M10Mawcrawler 等目录覆盖。

## 12 月 15 日复核 R2

- 正式构建（本机记录）编译并链接 `FPSGAMEEditor Win64 Development`，退出码 0。检查时 `Binaries/Win64/UnrealEditor-FPSGAME.dll` 修改时间为 2026-12-15 09:09:36，核对 15 个相关 C++ 文件，`STALE=0`。收尾前后五个正式包的 SHA-256 与上方 12 月 13 日保存清单一致。
- 资产复读（本机记录）由 [UE 命令](../../Source/FPSGAME/Monsters/ChoirBossAssets.cpp)读取，`-run=ChoirReach -BossAssets -nullrhi`。103 个路径无缺包，专用服目标清单 44 条。读回实际 LOD、材质、贴图和软体绑定。碎片每轮 120 枚，全在最高档为 87000 面，全在最远档为 20040 面。三道尖啸同时在场最高档共 129360 面，最远档共 38568 面。这些是几何量，未计屏幕透明叠绘。软体减面工具报告约 0.66% 的边由两个以上三角形共享，保留原始 LOD0，远景形变未做视觉验收。
- 战斗与复制专项（本机记录）通过 84 项，失败 0 项。使用 [临时物理场景](../../Source/FPSGAME/Monsters/ChoirReachCommandlet.cpp)和 `-run=ChoirReach -BossCases -nullrhi`，设置模拟代理角色、调用复制通知并跳过中间状态。触发、结算、遮挡、状态保护与重复命中均按实际回调统计。两次命令均为 0 错误，各有 5 条 ModelingService 的 Python 重名警告。
- 启动高度受发射高度限制，风暴 ±185 cm，尖啸 ±200 cm。首道声波与后两道采用相同的近口判定时段。冰墙按当前可用招式的实际触及距离及朝向选招，横扫冷却时不借用横扫距离撕咬。冰墙分支完成源码与编译检查，临时场景只用实体遮挡物，未实际施放冰墙。
- 当前伤害配置为撕咬 66、横扫 58、风暴 48、尖啸每波 30、法师爆破 240。测试按当前配置核对受伤值，独立限制次数和距离。未回滚后续平衡调整。鸣母 F6 名称、Boss 标签和房间首领身份保留，[战斗品阶](../../Source/FPSGAME/Monsters/AbyssalChoirMatriarch.h)为 Lord，8 级、3600 生命、660 经验。韧性表按 Lord 取 600，若切为 Boss 则为 1000。法师为 Boss，9 级，配置生命下限 7600。
- 全表检查（本机记录）与本批专项分开记录。移除 12 月 14 日已退役的毒液僵尸断言，加入两只怪物的属性分支检查，均匹配。其他 12 个条目与旧六维推算结果不同，全表退出码 1，未更改这些怪物的数值。
- `runtime_tested=false`。未运行 PIE、双端真实连接、独立专用服或 GPU 采样。后续实战重点为延迟下的横扫击退与流血、在两次血线间加入时的爆破和石柱遮挡、多人同屏的晶翼风暴与死亡软体帧耗。

[收尾、归档和恢复](../Publication/PavelChoirMineEyeR10_20261215/README.md)。
