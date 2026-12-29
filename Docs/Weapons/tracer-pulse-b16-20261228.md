# 普通枪械短光柱 B16

机枪塔最新实现与实测见 [B16.2 多塔压力测试与联机终点](turret-flight-stress-20261228.md)。下方 B16.1 的本地重算落点和未实测说明保留为历史记录。

## B16.1 联机与多塔齐射修订

恢复标识 `TracerPulseB16_1-20261228`。本节更新下方 B16 的旁观回放、机枪塔和容量说明。工程目录目前有 23 款枪，[可装塔清单](../../Source/FPSGAME/Weapons/WeaponStatEvaluation.cpp)中有 17 款长枪。按枪型共用飞行光柱，投射物开始显示时优先使用开火时的武器定义。换枪后不会把仍在飞行的旧弹套用成新枪型。

| 路径 | 本次处理 |
|---|---|
| 主手、双持、第三人称 | [开火事件](../../Source/FPSGAME/Characters/FPSGunPresentationTypes.h)携带可选的黄金弹类型和星图联射数量。[旁观回放](../../Source/FPSGAME/Characters/FPSPlayerBodyGunEffects.cpp)按武器实例和手别绑定，声音未加载时允许先画一次，稍后只补声音。 |
| Super90、M870、725 | [服务器确认的霰弹](../../Source/FPSGAME/Multiplayer/ColdSteelSuper90Authority.cpp)随已有事件传递汇聚标记。旁观端等对应枪械就绪再显示逐粒飞行。监听服已有实体弹时不再生成第二轮。当前附魔目录将汇聚限定为狙击枪，此处仅补齐回放兼容性。 |
| 机枪塔 | [服务器开火与本地呈现](../../Source/FPSGAME/WorldGeneration/VillageSmartTurret.cpp)传递首粒实际方向、量化弹速和距离、开火时间和表现类型。装枪信息晚到时暂存最近一次开火，超过 220 ms 放弃补播。塔用霰弹每次扳机显示一条代表轨迹，权威端所有弹丸照常结算。旁观端从本地枪口显示，沿服务器射线按本地掩体裁剪，沿用友军和挂载物过滤。 |
| 专用服 | 保留扣弹、射线、命中、伤害、网络消息和音效变体选择。跳过本地曳光、弹壳、弹道水花和灯光渲染。观察者的纯表现弹不读本地装备与附魔，也不触发攻击提交。 |

### 特殊弹道

- AKM 火长矛、A762 电磁与紫晶、QBZ 高热沿用专属光束优先级。机枪塔 M4 半自动放电异步加载玩家同款轨道网格和材质，按零个人蓄能层数播放，不加随弹灯。流送完成前沿用青色光束。
- 沙鹰黄金弹补上客机开火时的旁观尾迹。监听服本机开火沿用原多播。M16 星图联射按实际发数重建中心与四角，前 50 m 平行，远端超过 50 m 后用同一公式的标准扩散率近似，不重放射手的随机微扰。该观察效果最远 180 m。
- 复查了 HK416 重穿、M4 冰片、M1911 裂栓、ASH-12 蔷薇线、碎裂子弹、汇聚的专用入口。保留原有生成条件和独立效果。同枪型参数统一不改变塔的射击规则，不额外赋予塔玩家主动技、个人层数、额外追踪弹或连锁伤害。

### 多塔性能边界

[每个世界的机枪塔特效预算](../../Source/FPSGAME/WorldGeneration/TurretShotBudget.cpp)只管理本地显示。每座塔最多 8 个槽，每个观看世界最多 96 条同时活动的塔用轨迹，普通轨迹达到 80 条后保留余量给特殊光束与汇聚。每帧最多放行 24 条新轨迹、12 次枪口闪光、4 次烟雾脉冲。轨迹额度按每秒 300 条补充，远处普通弹错峰，密集齐射时轮换。按相机到射击线段的最近距离判定，保留近处掠过和朝玩家飞来的远射。

这些数字是代码上限，不代表实测帧率。弹道槽数不等于绘制调用数，预算不限制权威碰撞和网络事件总量。多人需使用相同版本。源码位于 D 盘，[改前副本（归档）](../Publication/ViperShieldTracer_20261229/README.md)保留工程相对路径。恢复时仅反向合入本批差异，撤回新增的 `WorldGeneration/TurretShotBudget.h/.cpp`，保留并行改动。未改 F 盘资产、武器表或存档。

2026-12-28 13:01，[FPSGAMEEditor Win64 Development 构建（归档）](../Publication/ViperShieldTracer_20261229/README.md)返回 0，UE 反射头生成完成，目标已是最新。[主模块](../../Binaries/Win64/UnrealEditor-FPSGAME.dll)时间 13:01:18，本批 17 个源码与头文件均未晚于该产物。未运行游戏、真实联机、专服或多塔压力测试。

## B16 原始制作记录

恢复标识 `TracerPulseB16-20261228`。接续 V15.6，沿用 `/Game/Weapons/GunplayFX/SM_BallisticTracerCapsule` 的圆头网格、深度淡出、端帽 WPO 和材质响应设置。原版两份材质继续保留。

## 显示规则

普通弹弹头跟随实际飞行段末端。根据弹速乘以固定时长取得世界长度，受已经飞过的距离、枪型和近裁剪距离限制。射击方向、速度、命中、穿透和伤害仍由原弹道系统决定。

| 枪型 | 主体长度 | 光芯目标宽度 | 第一人称投影目标 |
|---|---:|---:|---:|
| 普通步枪 | 90–160 cm | 4.2 px | 24 px |
| 手枪 | 48–90 cm | 4.0 px | 18 px |
| 轻机枪 | 115–160 cm | 4.3 px | 27 px |
| 霰弹 | 38–65 cm | 2.65 px | 13 px |
| SVD、SVCh、M24 | 150–200 cm | 3.6 px | 30 px |

第一人称只沿投影回指枪口的方向调整光柱朝向，保持弹头位置。补偿受实际投影路径和主体长度 32% 的横向偏移上限限制。视线完全重合时不强造方向，转为突出尾部亮芯。表中是目标值，超远、贴墙、近轴和开镜时允许缩短。瞄镜下目标宽度与长度分别缩至 72% 和 68%。光芯中心尾端发光系数为弹头的 70%，实际屏幕亮度还受曝光、光晕与色调映射影响。普通飞行弹结束后在 60 ms 内缩短并淡出。

## 入口与联机

- [枪口与对象池](../../Source/FPSGAME/Weapons/FPSWeaponFXComponent.cpp)、[光柱参数和投影](../../Source/FPSGAME/Weapons/FPSWeaponTracers.cpp)、[弹丸显示入口](../../Source/FPSGAME/Weapons/FPSBallisticsComponent.cpp)。复用每个特效组件的 32 个槽位，枪型参数随弹保存，每帧每组件取一次视口宽度，同帧已放置的普通光柱不再二次更新。随弹光源限本地持枪特效，不为远端枪和炮塔新建点光。
- [机枪塔](../../Source/FPSGAME/WorldGeneration/VillageSmartTurret.cpp) 使用同枪型参数和实际发射方向。主机使用真实飞行段，远端复用已有炮塔事件，以首粒方向表现多弹丸散射。QBZ 高热时优先使用特殊光束。
- [本地开火](../../Source/FPSGAME/FPSGAMECharacterFiring.cpp)、[双持](../../Source/FPSGAME/Weapons/PistolDualWieldCombat.cpp)、[开火消息](../../Source/FPSGAME/Characters/FPSGunPresentationTypes.h) 与 [旁观回放](../../Source/FPSGAME/Characters/FPSPlayerBodyGunEffects.cpp)。普通弹随现有开火事件附带可选量化终点、速度与汇聚标记。观察端从第三人称枪口按本地遮挡裁剪，每次扳机最多回放一条，超过 220 ms 的过期事件跳过普通光柱。专用服不绘制，拥有者不重复回放。管式霰弹枪保留已确认逐粒路径。网络字段已改变，服务端与客户端需同版。
- 保留传说枪身光束、汇聚螺旋和拖尾、裂栓追踪、黄金弹、碎裂与蔷薇线的独立表现。控制项 `fps.Tracer.LengthScale` 调整显示长度，`fps.Tracer.CapsuleAspect` 调整第一人称投影补偿，`fps.Tracer.PixelWidth` 调整宽度。均未改变弹速配置。

## 材质与恢复

光芯 [TracerPulseB16.hlsl](../../SourceAssets/GunplayVFX20260914/TracerPulseB16.hlsl) 与光晕 [TracerPulseB16Halo.hlsl](../../SourceAssets/GunplayVFX20260914/TracerPulseB16Halo.hlsl) 存放在 D 盘。用 [独立宿主发布脚本](../../Tools/AssetPipeline/publish_tracer_pulse_b16.ps1) 和 [材质脚本](../../Tools/AssetPipeline/build_tracer_pulse_b16.py) 复制 V15 的两张材质图并替换形状着色器。发布脚本只新增不存在的正式包。

正式材质为 `/Game/Weapons/GunplayFX/M_BallisticPulseB16` 及 `M_BallisticPulseB16Halo`，实际位于 F 盘 Content。[制作批次与发布回执](F:/FPSGAMEData/ArtProduction/BallisticTracerCapsule/PulseB16-20261228-120039/published.json)。[改前源文件（归档）](../Publication/ViperShieldTracer_20261229/README.md)按工程相对路径保存。回退须按本批差异恢复相关源码和事件格式，再构建同版客户端与服务端，避免覆盖并行工作。未创建 NAS 快照。

主工程首次无界面材质制作在保存前退出，改用 F 盘独立宿主成功发布。2026-12-28 主工程 `FPSGAMEEditor Win64 Development` 共享构建已链接 [UnrealEditor-FPSGAME.dll](../../Binaries/Win64/UnrealEditor-FPSGAME.dll)，[B16 最终增量构建（归档）](../Publication/ViperShieldTracer_20261229/README.md) 返回 0，目标已是最新。本次没有启动交互式编辑器、游戏或 PIE。未进行实机视觉、联机和性能验收。
