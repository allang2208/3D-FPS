# M16A2 传说枪身改造 · 「星陨仪轨 · 精密星图枪身系统」（`M16AstralOrrery_20261215`）

本目录为跨盘制作源索引入口（遵循 `FPSGAME/WORKFLOW.md` §4.1 存储分配与文件操作边界）。

## 正式 UE 5.8 包（F 盘 `Content`）
- 骨骼网格（4 级安全 Non-Nanite LOD，共享 `SK_M16_Manny_Skeleton` 与现役 `BareSkinV9` 裸臂槽 `[7, 8]`）：
  - `/Game/Weapons/M16A2/AstralOrrery_20261215/SK_M16_AstralOrrery_Manny`
  - `/Game/Weapons/M16A2/AstralOrrery_20261215/DA_M16_AstralOrrery_LODSettings`
- 6 件零碰撞 Non-Nanite 可拆卸球核与三轴动态旋转陀螺环/全息流光弧子网格 + 1 件地面掉落核心弹药网格（Non-Nanite 3-LOD `11,616/5,228/2,090` tris、球形简单碰撞、复用现有 3 套 SM6 材质 `+0 MB` 显存）：
  - `/Game/Weapons/M16A2/AstralOrrery_20261215/Rings/SM_M16Astral_OrbCore`（可拆卸过热/新核心奇点球核）
  - `/Game/Weapons/M16A2/AstralOrrery_20261215/Rings/SM_M16Astral_Ring1_InnerGold`
  - `/Game/Weapons/M16A2/AstralOrrery_20261215/Rings/SM_M16Astral_Ring2_MidPlatinum`
  - `/Game/Weapons/M16A2/AstralOrrery_20261215/Rings/SM_M16Astral_Ring3_OuterHalo`
  - `/Game/Weapons/M16A2/AstralOrrery_20261215/Rings/SM_M16Astral_SpinTrail_Inner`
  - `/Game/Weapons/M16A2/AstralOrrery_20261215/Rings/SM_M16Astral_SpinTrail_Mid`
  - `/Game/Weapons/M16A2/AstralOrrery_20261215/Rings/SM_M16Astral_CoreAmmo`（星陨核心 `astral_orrery_core` 地面掉落模型，`9.4×9.0×8.0 cm`）
- 6 张 4K PBR 流送贴图与 8 套 SM6+HWRT 零报错枪身材质（已升级蓄力高能闪耀/过热暗熄/ADS 护眼参数）：
  - `/Game/Weapons/M16A2/AstralOrrery_20261215/Textures/T_M16Astral_{Chassis,Barrel}_{BC,ORM,N}`
  - `/Game/Weapons/M16A2/AstralOrrery_20261215/Materials/{M_M16Astral_SteelMaster,MI_M16Astral_Chassis,MI_M16Astral_Barrel,M_M16Astral_StarCore,M_M16Astral_Waveguide,M_M16Astral_RingGold,M_M16Astral_RingPlatinum,M_M16Astral_SpinTrail}`
- 「星陨超载电浆炮」V2 8 件 Non-Nanite 零碰撞 3D 体积特效网格、3 张 2K 特效贴图、11 套 SM6+HWRT 材质与 4 发射器 UE 5.8 Niagara 爆炸系统：
  - `/Game/Weapons/M16A2/AstralOrrery_20261215/VFX/Textures/T_M16Astral_{PlasmaNoise,BlastSigil,PlasmaPyro}_2K`
  - `/Game/Weapons/M16A2/AstralOrrery_20261215/VFX/Meshes/SM_M16Astral_{PlasmaBeam,MuzzleCharge,BlastCore,BlastDome,BlastRing,BlastArcs,BlastScorch,CoreVentPlume}`
  - `/Game/Weapons/M16A2/AstralOrrery_20261215/VFX/Materials/M_M16Astral_{PlasmaBeam,MuzzleCharge,BlastCore,BlastDome,BlastRing,BlastArcs,BlastScorch,CoreVentPlume,NiagaraSmoke,NiagaraSparks,NiagaraShards}`
  - `/Game/Weapons/M16A2/AstralOrrery_20261215/VFX/NS_M16Astral_PlasmaExplosion`（4 发射器：黑蓝体积火山烟 + 抛物线离子火花 + 翻滚炭化蓝边碎屑 + 贴地冲击烟尘）
- V2 军工科幻重低音能量音频套件（16 条 48kHz/24-bit WAV，8 条 1P 立体声 + 8 条 3P 空间单声道 `_3D` + 衰减与并发控制，零卡通高频扫频，融合工程实录母带与 38–92Hz 重低频核反应堆律动）：
  - `/Game/Weapons/M16A2/AstralOrrery_20261215/Audio/SW_M16Astral_{Charge_Start,Charge_Mid,Charge_End,DischargeFire,PlasmaBlast,CoreEject,CoreInsert,CoreIgnite}[_3D]`
  - `/Game/Weapons/M16A2/AstralOrrery_20261215/Audio/{ATT_M16Astral_Plasma_3D,CON_M16Astral_Plasma}`
- 专属 1P 60fps 球核与三环替换动画 V3（`V3_PalmCenter_ForcefulSlap`，121 帧 / `2.000 s`，掌心正中锚定 `(7.4, -5.6, -0.3) cm` + 腕抖自然拔取 + `100 ms` 爆发 `236 cm/s` 强力掌拍入槽 + CoD 刚体枪身/无滞后镜头/FOV 抖动 + `-65 ms` 音频峰值对齐，BVHTree 全程 24 帧 `0` 重叠三角 / `0.0016 mm` 零跳变，120 Hz 导入 + `BC_M4Viewmodel`）：
  - `/Game/Weapons/M16A2/AstralOrrery_20261215/Animations/A_M16_Astral_CoreSwap`
- 改枪台与背包 UI 图标（PNG + Texture2D）：
  - `/Game/ColdSteelData/AttachmentIcons20260913/ue_m16a2_receiver_m16a2_astral_orrery_system`（512×512）
  - `/Game/ColdSteelData/AttachmentIcons20260913/FramedFirearms/ue_m16a2_receiver_m16a2_astral_orrery_system`（1254×1254）
  - `/Game/ColdSteelData/Icons/ue_m16a2_m16a2_astral_orrery_system`（800×320）
  - `Content/ColdSteelData/Icons/astral_orrery_core.png`（512×512 透明底 1×1 背包图标）

## 外置可编辑制作源与审片板（F 盘）
- 概念定稿 V4：`F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/M16AstralOrrery_20261215/Concept_V4/`
- 特效网格/2K 纹理源与 48kHz 音频母带/溯源：`F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/M16AstralOrrery_20261215/{VFX/Meshes,VFX/Textures,Audio/Masters}/`
- Blender 5.1 主源、绑定工程、CoreSwap 动画工程与星陨核心弹药工程：`F:/FPSGAMEData/ArtProduction/M16AstralOrrery_20261215/Source/`（`M16_AstralOrrery_V4_Master.blend`、`M16_AstralOrrery_RiggedExport.blend`、`M16_AstralOrrery_CoreSwap_Author.blend`、`SM_M16Astral_CoreAmmo.blend`）
- 4K OptiX 烘焙源、PBR 合成贴图与 FBX 导出：`F:/FPSGAMEData/ArtProduction/M16AstralOrrery_20261215/{Bake,Textures,Exports,Exports/AnimRings}/`
- 构建、导入与验收回执：`F:/FPSGAMEData/ArtProduction/M16AstralOrrery_20261215/{blender_build_receipt.json,ue_import_receipt.json,d3d12_qa_receipt.json,coreswap_anim_receipt.json,vfx_audio_anim_import_receipt.json,qa_astral_plasma_d3d12_receipt.json,astral_core_ammo_blender_receipt.json,astral_core_ammo_ue_receipt.json}`
- 审片板与预览 GIF：`F:/FPSGAMEData/ArtReviews/M16AstralOrrery_20261215/`（含 `Sheet_AstralCoreAmmo_BlenderQA.png`、`Sheet_AstralCoreAmmo_UE5_D3D12.png`）

## 工程脚本与核心代码（D 盘）
- 制作、导入与 D3D12 验证脚本：`D:/FPS3D/FPSGAME/Tools/M16AstralOrrery_20261215/`（含 `step8a_author_coreswap_anim_blender.py`、`step8a_author_plasma_vfx_and_audio.py`、`step8b_import_plasma_vfx_audio_anim_ue.py`、`step9_qa_astral_plasma_and_coreswap_d3d12.py`、`step10a_build_astral_core_ammo_blender.py`、`step10b_import_astral_core_ammo_ue.py`）
- 核心 C++：`Source/FPSGAME/Weapons/M16AstralOrrery.{h,cpp}`、`Source/FPSGAME/Weapons/M16AstralCoreSwapPresentation.h`、`Source/FPSGAME/Weapons/M16AstralOrreryComponent.{h,cpp}`、`Source/FPSGAME/Weapons/FPSBallisticsComponent.{h,cpp}`、`Source/FPSGAME/FPSGAMECharacter.{cpp,Input.cpp,Firing.cpp,Viewmodel.cpp,Camera.cpp,ActionPriority.cpp,ActionPose.cpp,WeaponState.cpp,Profile.cpp,ReloadInput.cpp}`、`Source/FPSGAME/Characters/FPSPlayerBody{Equipment,Actions,GunEffects}.cpp`、`Source/FPSGAME/Building/CraftingSystem.cpp`、`Source/FPSGAME/UI/ColdSteel{Crosshair,AmmoReadout,GunAmmoCraft,PickupConsumable}.cpp`、`Source/FPSGAME/Weapons/WeaponOwnershipPreloadSubsystem.cpp`
