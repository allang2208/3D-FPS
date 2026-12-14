# M4A1 传说级枪身结构改造 ·「霜穹秘仪枪身系统」（`M4FrostArcane_20261213`）

当前状态：**V4.2 复用枪口烟雾 V15 寒气自然扩散上线（原 V4 6-Way 液氮流体方案完整隐藏保留，零删除）**，同步覆盖 V3.3 蓝光校色/冰片双态碎裂/全后握把后托零缝衔接/M4A1+AKM 背包目录图标并经 UE 5.8 D3D12 实拍验收（`runtime_tested=false`，待实机试玩与联机复测）。

- **V4.2 复用枪口烟雾寒气方案（当前默认开启 `UM4FrostArcaneComponent::bUseMuzzleSmokeCryoVFX = true`）**：
  - 独立复制自 `/Game/Weapons/GunplayFX/NS_FPS_MuzzleSmokeStreamV15` 与 `M_MuzzleSmokeLayeredV15`（原枪口烟雾零改动），生成 `/Game/Weapons/M4/FrostArcane_20261213/VFX/NS_M4Frost_CryoSmokeStream` 与 `M_M4Frost_CryoSmokeV15`（脚本：`Tools/M4FrostArcane_20261213/step3d_build_cryo_smoke_from_muzzle_ue.py`）；
  - **表现与色彩**：匹配枪身冰青灯带同源色相（`User.Smoke Color = (0.28, 0.84, 1.00)` + 材质同源冰青微散射 `(0.34, 0.88, 1.06)`），单粒子不透明度压薄至 `0.13–0.20`；全部 4 处喷口移至枪身下半部（护木底腹前/中左/中右与下机匣弹匣井 `Z=0.036..0.051 m`），喷射方向严格向下/向外（`Z=-0.83..-0.98`）配强负浮力 `Gravity Z=-28` 与下沉漂移 `-18.5 cm/s`（移动速度继承严格限制 `CarryVel.Z <= 0`），彻底杜绝上飘遮挡瞄准；
  - **连片密集生成与广域加速扩散**：1P 4 喷口 + 纵轴微幅扫频（`±2.4 cm`）+ 速度补偿生成率（静止 `11.5–18/s/口`，奔跑随移速平滑拉升至 `~30/s/口` 同时做光学厚度归一化与 `58%` 水平惯性拖曳），移动时连成薄透连续雾幕、彻底消除分团球；降低阻力 `Drag=1.05`、加宽锥角 `88°`、加速膨胀曲线 `pow(Age, 0.64)` + `SmokeSpreadScale=2.95`、`ForwardSpeed=24–42 cm/s`，显著增强扩散范围与扩散速度；3P 仅启 2 口降频、远距剔除、专用服零开销；
  - 原 V4 6-Way 资产（`T_M4Frost_CryoMist_6WayA/B`、`SM_M4Frost_MistCard`、`M_M4Frost_VentMist`）与 `MistISM` 代码均完整保留隐藏，一键切换 `bUseMuzzleSmokeCryoVFX = false` 即可回退对比；D3D12 实拍验收：`F:/FPSGAMEData/ArtReviews/M4FrostArcane_20261213/Sheet9_UE58_D3D12_ReusedMuzzleSmoke_CryoMist.png`。

## 1. D / F 双盘文件落盘与引用约定（遵循 `WORKFLOW.md §4.1`）

| 用途 | 实际位置 | 说明 |
| --- | --- | --- |
| D 盘逻辑入口与全流程脚本 | `D:/FPS3D/FPSGAME/SourceAssets/M4FrostArcane_20261213/`<br>`D:/FPS3D/FPSGAME/Tools/M4FrostArcane_20261213/` | `step0_probe_m4_ue_contracts.py`、`step0b_probe_m4_grip_stock_seams.py`、`step1_author_m4_frost_blender.py`、`step1b_author_ice_shard_vfx_blender.py`、`step1c_bake_cryo_fluid_6way_blender.py`（V4 Mantaflow 184³ 液氮流体 + 64 帧 6-Way Cycles OptiX 烘焙 + `SM_M4Frost_MistCard` 八边形片导出）、`step2_synthesize_m4_frost_pbr.py`、`step2b_pack_cryo_6way_optflow.py`（OpenCV Farneback 光流计算 + 双 `2048×2048` 6-Way 图集打包）、`step3_import_m4_frost_ue.py`、`step3b_import_ice_shard_vfx_ue.py`、`step3c_import_cryo_fluid_6way_ue.py`（V4 6-Way 光流 SM6 着色器与资产导入）、`step4_qa_m4_frost_d3d12.py`、`step4d_qa_v33_seams_mist_shatter_d3d12.py`、`step4e_qa_v4_6way_fluid_mist_d3d12.py`（V4 液氮寒气 4 格实拍）、`step4b_compose_m4_frost_qa.py`、`step4c_qa_ice_shard_d3d12.py`、`render_framed_icon.py` |
| F 盘概念原件 | `F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/M4FrostArcane_20261213/Concept/` | `V2/` 存放用户拍板的 4 视角概念原图；根目录留档现行 M4A1 实模基准与 V1 初稿 |
| F 盘制作母版、烘焙、导出与贴图源 | `F:/FPSGAMEData/ArtProduction/M4FrostArcane_20261213/` | `Contracts/`（`m4_exact_contracts.json`、`ue_m4_contracts.json`、`m4_grip_stock_seams.json`）、`Source/M4_FrostArcane_Master.blend`、`VFX/{M4Frost_IceShard_Master.blend,SM_M4Frost_IceShard.fbx,SM_M4Frost_IceShardTrail.fbx,M4Frost_CryoFluid6Way_Master.blend,SM_M4Frost_MistCard.fbx,CryoFluid6Way/}`、`Bake/`、`Exports/`、`Textures/`（含 `T_M4Frost_CryoMist_6WayA.png`、`T_M4Frost_CryoMist_6WayB.png`、`cryo_fluid_6way_meta.json`）、`stage3_ue_import_receipt.json` |
| F 盘审查图板 | `F:/FPSGAMEData/ArtReviews/M4FrostArcane_20261213/` | `Sheet1/2`（V2 概念图板）、`Sheet3`（主视图与微距）、`Sheet4`（1P 液氮寒气/右侧机匣/夜景）、`Sheet5`（寒冰飞片与弹道尾迹）、`Sheet6`（V2 设计图 vs D3D12 对照）、`Sheet7`（V3.3 衔接 + 硬表面碎裂）、`Sheet8_UE58_D3D12_V4_6WayFluidMist_QA.png`（V4 6-Way 液氮寒气 4 格专项验收）、`CryoFluid_6Way_Preview.png`（64 帧 6-Way 通道与光流预览） |
| 正式 UE 5.8 包（F 盘 `Content` 联接） | `/Game/Weapons/M4/FrostArcane_20261213/` | `SK_M4_FrostArcane_HK416`、`Materials/{M_M4Frost_ArmorPOM,MI_M4Frost_Body,MI_M4Frost_Handguard,M_M4Frost_Crystal,M_M4Frost_Emissive}`、`VFX/{SM_M4Frost_MistCard,M_M4Frost_VentMist,SM_M4Frost_IceShard,M_M4Frost_IceShard,SM_M4Frost_IceShardTrail,M_M4Frost_IceShardTrail,M_M4Frost_ImpactBurst}`、`Textures/T_M4Frost_{Body,Handguard}_{BC,R,N,Mask,H}`、`Textures/T_M4Frost_Crystal_Fracture`、`Textures/T_M4Frost_CryoMist_6Way{A,B}`（已写入 `Config/DefaultGame.ini` 常驻 Cook） |

## 2. 成品几何、材质与性能规格

- **骨骼与兼容**：严格复用 `SK_M4_HK416_Skeleton`（100 根骨骼），100% 兼容 M4A1 全部 8 槽配件、原厂折叠前后机瞄（`M4FoldingSights.cpp`）、原厂枪托/后握把/弹匣/消焰器及 1P/3P 动画；UE 蒙皮包围盒 `68.964 × 25.774 cm` 与原厂 M4A1 误差 `0.000 cm`。
- **面数与 LOD**：V3.3 重构精雕枪身与分叉尖爪护木共 `28,110` tris（含缓冲管对接套筒与收窄握把舌；含原厂可替换枪械件 `7,576` tris，整枪 `35,686` tris；含 Manny 手臂总 `72,772` tris），严格 `2` 套 UV、`4` 级 Non-Nanite LOD、全单面 `TwoSided=False`、全流送 `NeverStream=False`。
- **V3.3 后握把 / 后托全改装零缝衔接校准**：
  - 缓冲管座轴心对齐至 `Z=72.0 mm`（`+4.5 mm`）、城垛螺母后端延至 `Y=45.2 mm`（`+7.0 mm`）并新增 `M4F_BufferTube_Coupler`（`Y=43.0..48.5 mm, r=12.0 mm`）平滑插入全部 6 款改装后托与原厂托；
  - 下机匣底缘抬升至 `Z=19.5 mm`、新增与原厂轮廓一致的收窄握把舌 `M4F_Lower_GripTang`（`X=±11.2 mm`）嵌套进 `balanced_reargrip` 弧形海狸尾，紧凑枪带环上移至 `Z=55.5 mm`（`r=6.6 mm`），兼容全部 4 款后握把零缝零穿插。
- **V3.2 写实质感与枪口精修要点（1:1 对齐概念图 V2）**：
  - **枪口与护木**：前延 `4.3 cm` 锐利斜切分叉尖爪护罩 + 顶部 A 字斜桥镂空槽，完整露出深 6 槽重型暗钢枪管/阶梯轴肩/抛光压碎垫圈；底部导轨齐平嵌入八角护木底面零悬空；双色护木顶轨 + 沉孔 QD 枪带座 + 底部双 Torx 夹紧螺栓；前颊平面微雕双层嵌套三角 CNC 徽记。
  - **右侧机匣与质感校准**：锻造冷钛钢基底校准为中深冷枪钢 `sRGB(82,92,104)` / `Rough=0.39` / `Metal=0.85` + 锐利亮钢倒角磨痕，根除偏白塑料感；防尘盖改为深阳极枪钢双槽冲压件配小钢柱卡扣、抛壳偏导块改为暗烟熏青铜钛钢、辅助推机柄改为与机匣一体融合的圆润切削凸台配暗钢圆顶推杆、3 格后肩微孔与 3 格弹匣井寒流鳃大幅内凹。
  - **CNC 细刻符文（零卡通涂鸦）**：彻底移除旧版弹匣井大雪花与眼/箭头涂鸦，改为 `0.25 mm` 抗锯齿微雕钢槽（左侧 3D 倒角 `M` 徽章 + 流畅双股交织冰波与四芒星；右侧弹匣井内敛细长北欧霜矛棱纹；左侧弹匣井与下机匣保留纯净切削装甲质感）。
- **10 材质槽顺序（0..7 与原厂严格对齐）**：
  - `0: Flash_Hider_001`、`1: Grip_Default_001`、`4: Magazine_Light_001`、`5: Classic_Stock_001`、`6: MI_Manny_01`、`7: MI_Manny_02` —— 100% 原样保留原厂几何与材质；`modular_outfits.json`（Jason/Kaitlin）同步登记 `hide_source_materials: [6, 7]`。
  - `2: Keymod_material_001` → `MI_M4Frost_Handguard`（2K PBR + v3.2 Micro-POM 符文 + 蓝光导能槽）
  - `3: Body_001` → `MI_M4Frost_Body`（4K PBR + v3.2 Micro-POM 符文 + 蓝光导能槽，覆盖 `WPN_root/bolt/ChargingHandle/BoltCatch/Trigger`）
  - `8: M_M4Frost_Crystal`（左侧 24 切面平嵌冰核，SM6 3 层切线空间宝石视差折射 + `EyeAdaptationInverse` 防过曝）
  - `9: M_M4Frost_Emissive`（护木内嵌发光导能芯、顶轨下冰缝、后肩 3 格微孔、弹匣井前 3 格寒流鳃，分区亮度分级 + `FrostSurge` 射击脉动 + `EyeAdaptationInverse` 防过曝）
- **V4 照片级 6-Way 液氮寒气与性能优化门禁**：
  - **离线流体与着色**：Blender 5.1 Mantaflow（`184³` 涡丝、4 次体积散射）双通道烘焙 `64` 帧 6-Way 方向光散射 + OpenCV Farneback 稠密光流向量，仅打包为 **2 张 `2048×2048`（`8×8`）Linear BC7 流送贴图**（`T_M4Frost_CryoMist_6WayA/B`，`NeverStream=False`）；`M_M4Frost_VentMist` 采用 Unlit SM6 6-Way 解析光照 + `Texture2DSampleGrad` 零接缝硬件 Mipmap + 双向光流插帧 + `DepthFade 3.5 cm` + 相机近距渐隐 `7–16 cm`，主体为写实冷白干冰水汽配内部自阴影，仅孔口底面（`mapBottom`）受蓝光导能芯透射映蓝。
  - **运行时极致性能优化**：`UM4FrostArcaneComponent`（16 实例）与 `AM4FrostIceShatterEffect`（4 实例）均收敛为 **单 Draw Call `UInstancedStaticMeshComponent` + 1 共享 MID + `PerInstanceCustomData[0..3]`**（Draw Call `-93.8%` / MID `-93.8%`），挂接 `8` 顶 `6` 三角八边形剪裁片 `SM_M4Frost_MistCard`（减少空角过绘 `-28%`，Non-Nanite、0 阴影/DF/RT/碰撞）；具备真实液氮微沉负浮力与枪身惯性拖尾；ADS 自动淡化至 `18%`；3P 分级降频（`<10 m` `8` 实例@30Hz、`10–20 m` `4` 实例@15Hz 渐隐、`>20 m` 或离屏自动休眠 `0.25 s`）；专用服 `NM_DedicatedServer` 零 Tick、零 ISM、零贴图预载。

- **被动属性与 10% 寒冰飞片机制（V3.3 双态碎裂强化）**：
  - **被动数值**：`后坐力-20%`（`recoil_mult: 0.8`）、`物理攻击+5%`（`physical_attack_mult: 1.05`，扩展 `UGunsmithSystem::FirearmPhysicalAttackMultiplier` 接入角色 `Derived("atk")`、状态面板提示、物品浮窗与改枪台对比）、`物理穿透+15%`（`physical_armor_penetration: 0.15`）。
  - **主动触发与双态碎裂 VFX（服务器权威 + 客机瞬态解耦）**：M4A1 装备「霜穹秘仪枪身系统」射击时，每发有 `10%` 概率在权威端发射 `AM4FrostIceShardProjectile`（主机 `FPSGAMECharacterFiring.cpp` / 专用服客机 `ColdSteelGenericLaunch.cpp`）；定制多面体晶簇冰片静模 `SM_M4Frost_IceShard`（`25 cm`、`290` tris、Non-Nanite、NoCollision）+ 6 翼 360° 弹道尾迹 `SM_M4Frost_IceShardTrail`（动态拉伸至 `185 cm`），复用既有 `T_M4Frost_Crystal_Fracture`（`+0 MB` 显存，`SAMPLERTYPE_LINEAR_COLOR` 零警告）驱动 `M_M4Frost_IceShard` / `M_M4Frost_IceShardTrail` / `M_M4Frost_ImpactBurst`；命中后在客户端独立生成非复制瞬态 `AM4FrostIceShatterEffect`（避免专用服销毁投射物截断远端客机演出，且专用服零开销）：
    - **命中敌方目标**：360° **18 枚 ISM 飞溅冰晶** + 双层径向霜爆冲击波星裂环（`M_M4Frost_ImpactBurst`）+ **4 团冰蓝蒸汽羽流** + 冰蓝瞬闪点光，结算 **M4A1 纯物理伤害 × 300%**（继承物理穿透与暴击、零递归）并对存活目标施加 **5 层寒冷（`AddChill(5, 5.0f, true)`）**；
    - **命中墙面/地面/岩石等硬表面**：沿命中法线反射的 **18 枚 ISM 弹跳碎晶**（至多 2 次解析表面弹跳，0 Chaos 刚体）+ **4 尖发光嵌入冰簇（钉入表面驻留 `2.45 s` 后晶化消融）** + 贴合表面法线的径向霜爆冲击波星裂环 + 4 团蒸汽羽流 + 冰蓝瞬闪。

## 3. 代码、目录与图标接入清单

- **核心模块**：`Source/FPSGAME/Weapons/M4FrostArcane.{h,cpp}`、`M4FrostArcaneComponent.{h,cpp}`、`M4FrostIceShardProjectile.{h,cpp}`
- **属性/联机/预载/图标接线**：`GunsmithSystem.{h,cpp}`、`ColdSteelStatusModel.cpp`、`ColdSteelStatusTooltipData.cpp`、`ColdSteelItemTooltipData.cpp`、`M4GunsmithSelectedDetails.cpp`、`ColdSteelGenericLaunch.cpp`、`FPSGAMECharacter.cpp`、`FPSGAMECharacterFiring.cpp`、`FPSGAMECharacterProfile.cpp`、`FPSPlayerBodyEquipment.cpp`、`FPSPlayerBodyGunEffects.cpp`、`FPSCombatHealthComponent.cpp`、`M4FoldingSights.cpp`、`CasingPortCalibration.h`、`FPSBodyRifleStockContacts.h`、`GunsmithModificationTier.h`、`M4GunsmithLayout.cpp`、`M4StandalonePreview.cpp`、`ColdSteelPickupWeapon.cpp`、`ColdSteelWeaponIcons.cpp`、`ColdSteelWeaponIconCatalogCommandlet.cpp`、`ColdSteelIconResources.cpp`、`ColdSteelHUDWidget.cpp`、`SSmartTurretDrawer.cpp`、`ColdSteelEnhancementWidget.cpp`、`WeaponOwnershipPreloadSubsystem.cpp`
- **配置与目录**：`Content/ColdSteelData/gunsmith.json`（`ue_m4a1` 新增 `body` 槽与 `m4a1_frost_arcane_system`）、`items.json`（`mod_plan_ue_m4a1_body_m4a1_frost_arcane_system` 传说改造设计图）、`modular_outfits.json`、`Config/DefaultGame.ini`
- **双套图标（含补齐 AKM 改造目录图）**：`Content/ColdSteelData/AttachmentIcons20260913/FramedFirearms/ue_m4a1_receiver_m4a1_frost_arcane_system.png`（`1254×1254` V3.3 改枪台传说徽章）+ `Content/ColdSteelData/AttachmentIcons20260913/ue_m4a1_receiver_m4a1_frost_arcane_system.png`（`512×512` 透明件图）+ `Content/ColdSteelData/Icons/ue_m4a1_m4a1_frost_arcane_system.png`（`800×320` M4 霜穹背包目录图）+ 同步补齐 `Content/ColdSteelData/Icons/ue_akm_iron_sturgeon_red_ridge.png` 与 `Content/ColdSteelData/Icons/ue_akm_black_falcon_chassis.png`（`800×320` AKM 改造背包目录图）
