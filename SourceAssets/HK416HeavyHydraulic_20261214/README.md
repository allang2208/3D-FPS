# HK416 传说枪身改造：液压重锤重工系统（HK416HeavyHydraulic_20261214）

## 1. 资产入口与路径索引
- **改枪 ID / 槽位 / 档位**：`ue_hk416` / `body` / `hk416_heavy_hydraulic_system`（`EGunsmithModificationTier::Legendary`）
- **设计图物品 ID**：`mod_plan_ue_hk416_body_hk416_heavy_hydraulic_system`
- **UE 正式资产包**：`/Game/Weapons/HK416/HeavyHydraulic_20261214/`
  - 骨骼网格：`SK_HK416_HeavyHydraulic_Manny`（共享 `SK_HK416_Manny_Skeleton`，4 级远距安全 LOD `DA_HK416_HeavyHydraulic_LODSettings`，16-bit 切线，全精度 UV，Non-Nanite Class F）
  - 重穿高动能光束静态网格：`SM_HK416_HeavyHydraulic_Beam`（Non-Nanite，Additive Unlit）
  - 材质目录：`Materials/M_HK416_HeavyHydraulic_{Armor,Pistons,ThermalBarrel,ThermalCore,Beam,UpperBillet,LowerBlack,Stock,RearGrip,Magazine}`
  - 贴图目录：`Textures/T_HK416_HeavyHydraulic_{BC,ORM,N}`（4K）与 `Textures/T_HK416_HeavyHydraulic_Thermal_{BC,ORM,N,Mask}`（2K，`NeverStream=False`）
- **图标输出**：
  - 改枪台奖章：`Content/ColdSteelData/AttachmentIcons20260913/FramedFirearms/ue_hk416_receiver_hk416_heavy_hydraulic_system.png`（`1254×1254`）与 `512×512` 透明图标
  - G 键冷钢技能图标：`Content/ColdSteelData/Skills/hk416_heavy_pierce_cold_steel.png`（`1254×1254` RGBA 银边冷钢徽章）
  - 背包武器目录图鉴：`Content/ColdSteelData/WeaponIcons/ue_hk416_hk416_heavy_hydraulic_system.png`
- **F 盘外置制作源与回执**：`F:/FPSGAMEData/ArtProduction/HK416HeavyHydraulic_20261214/`
- **F 盘渲染验收与审阅图**：`F:/FPSGAMEData/ArtReviews/HK416HeavyHydraulic_20261214/`
- **制作脚本**：`D:/FPS3D/FPSGAME/Tools/HK416HeavyHydraulic_20261214/`

## 2. 玩法数值与机制摘要
- **基础数值**：物理伤害 `+30%`（`physical_damage_mult: 1.30`）、护甲穿透 `+15%`（`physical_armor_penetration: 0.15`）、换弹速度 `+15%`（`reload_mult/empty_reload_mult: 0.869565`）。
- **槽位兼容性**：锁定并隐藏护木侧挂件槽位（`tactical`、`tactical_secondary`）；**保留枪口槽位开放**（裸枪默认 CNC 双腔重型制退器绑定 `M_HK416_FactoryMuzzle`，装配任意消音器/制退器自动隐藏替换）；复用无衔接块直连可调式战术后托 `SM_HK416_SH_LegendaryTacticalStock`，全系瞄具、前握把、后握把、弹匣/弹鼓完全兼容。
- **核心被动 · 液压稳压（`hk416HydraulicStabilize`）**：每连续发射 5 发叠加 1 层（上限 6 层，停火 5 秒逐层衰减），每层后坐力 `-5%`、护甲穿透 `+5%`（满层后坐力 `-30%`、护甲穿透 `+30%`）；枪管内芯随层数升温发光，4 根独立镀铬液压杆逐发产生 WPO 后坐冲程动画。
- **专属 G 键 · 重穿模式（`hk416HeavyPierce`，持续 15 秒，结束后冷却 15 秒）**：
  - 期间「液压稳压」不衰减；双联液压杆切换高冲程重击拍击（`-3.55 cm`）；
  - 射速锁定 `300` 发/分钟（`0.20 s`）；伤害 `+500%`（`6.0×`）；
  - 高动能穿甲热弹：加粗熔金光束特效（1P + 3P 联机同步）、穿透 `5` 名目标（客户端弹道 + 服务端命中速率桶全同步）、每发造成武器伤害 `50%` 韧性伤害、命中已破韧目标暴击伤害 `+50%`、命中目标触发近战重击音效反馈（2D 本机 + 3D 联机广播）。

## 3. 联机与性能边界
- 权威状态由 `UHK416HeavyHydraulicComponent` 与 `AColdSteelPlayerState`（`FGenericLaunch::bHK416HeavyPierce`）服务端托管，客户端 0ms 预测 + 失败回滚；
- 专用服（DS）零 Tick 视觉/材质/光束/音频开销；所有光束与非投影点光均对象池复用且零阴影。
