# 魔眼菌丝树精（`RootseerLord` · LORD 首领级）跨盘源索引

本目录登记「魔眼菌丝树精（`ARootseerLordMonster` / `URootseerLordAnimInstance`）」的 D 盘代码/工具入口与 F 盘可编辑源/输出/审片映射。

## 1. D 盘工程入口（代码、脚本与配置）
- **C++ 主体与状态机**：`D:/FPS3D/FPSGAME/Source/FPSGAME/Monsters/RootseerLordMonster.{h,cpp}`（V2 体积 +40%，物理胶囊 `70×200` + 导航复用 `50×312`，15 体物理缩放；AI 寻路与索敌调优：`Aggro=2600 / Leash=4600 / Stop=760 / Memory=22s / BaseEyeHeight=50 / GetPawnViewLocation` 魔眼同源）
- **C++ 技能一「虚空菌眼紫色激光」**：`D:/FPS3D/FPSGAME/Source/FPSGAME/Monsters/RootseerLordLaserAttack.cpp`（`1.45s` 5 冠枝干贝塞尔聚能到魔眼 → `3.0s` 持续紫色激光每 `0.25s` 权威 `UStatusMagicDamage` 魔法伤害判定×12 → `0.45s` 收束；`FRootseerLaserState` 服务器时钟同步、起手即扣 **`10.0s` CD**、引入统一提前量 `MonsterSpellAim::PredictTargetPosition` + 三级掩体防撞回退〔蓄力提前量至 `320 cm`、扫射提前量至 `210 cm`〕、客户端单 DrawCall 96 实例流光/空间 3 段激光音/近距镜头微震、专服零渲染音频开销）
- **C++ 技能二「左右抖动 · 30m×10s 紫色孢子尘领域」**：`D:/FPS3D/FPSGAME/Source/FPSGAME/Monsters/RootseerSporeDomain.h` + `RootseerLordSporeDomain.cpp`（统一三技能 AI 调度器 `ERootseerLordAttackKind` + 复制体 `FRootseerSporeCastState` / `ARootseerSporeDomainActor`；起手即扣 **`40.0s` CD**；引入 `MonsterSpellAim::PredictTargetPosition` 提前量门控、前摇预判朝向与领域释放漂移提前量〔限幅 `420 cm` 含墙体扫掠〕；`1.15s` 剧烈左右甩动抖落 144 枚细腻紫尘微粒 → `t=1.15s` 生成独立复制持续 **`10.0s` / 半径 `3000 cm (30 m)`** 的紫色孢子尘领域 + `0.55s` 收势；领域每 **`1.0s`** 权威结算一次〔共 10 跳〕：对范围内存活敌对单位造成 `UStatusMagicDamage` 纯魔法伤害 `14/s`、扣除 **`-2%` 最大 SAN**〔`UFPSSurvivalComponent::ApplySanityDamage`〕并叠加 **`+1` 层醉酒**〔`UFPSSurvivalComponent::AddIntoxication`〕，尊重闪避无敌帧与友军豁免；客户端仅 5 DrawCall〔30m 地表边界圈与微浪 + 30m 边界紫雾幕 + 初爆冲击环 + 单 DrawCall 36 团贴地烟雾 ISM + 单 DrawCall 280 枚细腻浮游紫尘微粒 ISM〕+ 无影柔光与空间音效，专服零渲染音频开销）
- **C++ 技能三「左右对称召唤魔眼（一阶段 2 枚 → 二阶段 4 枚 · 独立模型/血量 · 1.5s 次级紫光 CD 7s）」**：`D:/FPS3D/FPSGAME/Source/FPSGAME/Monsters/RootseerSummonedEye.{h,cpp}`（起手即扣 **`28.0s` CD**，树精上浮展开 5 冠枝干施法 `1.35s`；一阶段左右对称召唤 2 枚、二阶段扎根形态扩张至 **4 枚对称半圆冠冕**随 `GetUpperAimYaw()` 环绕；与中央魔眼等大 `Ø 59 cm`，独立血量 **`380 × HealthMultiplier`**、支持全武器击碎；每枚独立发射 **`1.50 s` 次级紫色激光（`CD 7.0 s`**, 错峰首发 `0.85/1.55/2.25/2.95 s`），统一接入 `MonsterSpellAim::PredictTargetPosition` 提前量 + 三级掩体回退）
- **C++ 技能四「二阶段永久扎根树形态（`≤50% HP`）」与技能五「紫荆魔眼法阵 · 根系缠绕」**：`D:/FPS3D/FPSGAME/Source/FPSGAME/Monsters/RootseerRootEntangle.{h,cpp}` + `RootseerLordMonster.{h,cpp}` + `RootseerLordAnimInstance.{h,cpp}`（血量 `≤50%` 不可打断降落 `2.20 s`〔`body_hover` 下沉 `-56.0 cm`、6 根须扎入地下 + 8 柱根系底座 `SM_RootseerLord_AnchoredRoots` 涌出〕并保持至击杀；回血前 `20 s` 每秒 `+2.0%`、后续永久每秒 `+0.5%`；完全不可移动且免疫一切位移/击退；下盘 6 根须经 `InvMidQ` 反向锁死于 `RootedBaseYaw`〔实测 `±90°` 漂移 `0.03–0.15 cm`〕，上半身 360° 旋转瞄准射击；二阶段强化本体激光 `+1.0 s → 4.0 s`、孢子领域 `+5.0 s → 15.0 s`、召唤眼球上限 `2 → 4`；专属技能五 CD `14.0 s` 生成纯水平 2K 紫荆法阵 `M_RootseerLord_RootEntangleSigil`〔提前量追踪 `1.05 s` + 提前 `0.45 s` 锁定闪光 = `1.50 s`〕后爆发 16 根焦黑带紫菌裂纹根刺，命中施加 `UCombatStatusFormula::AddBind(3.0f)` 禁锢 `3.0 s` + 脚下 3D 根笼 `SM_RootseerLord_RootCage` + 每秒 `24` 点 `UEnemyMeleeDamage` 物理伤害×3 跳）
- **C++ 原生动画状态机（零蓝图 NodeData）**：`D:/FPS3D/FPSGAME/Source/FPSGAME/Monsters/RootseerLordAnimInstance.{h,cpp}`（含技能一多频非谐波主体抖动、技能二 `SetSporeShakeState` 剧烈左右横向甩动、技能三 `SetSummonCastState` 仪式上浮展冠、技能四 `SetRootedTreeState` `-56 cm` 降落 + 6 根下盘反向锁死 + 360° 上半身旋转与扎根姿态阻尼）
- **C++ 死亡双阶段爆裂特效与残骸散落**：`D:/FPS3D/FPSGAME/Source/FPSGAME/Monsters/RootseerLordDeathFX.{h,cpp}`（客户端专属 `ARootseerDeathDebrisChunk` 重木阻尼 + 3.2s 自动休眠冻结、`ARootseerDeathBurstVFX` 空中爆裂闪光 + 坠地孢子云/单 DrawCall 浮尘粒子）
- **弱点必暴接入（魔眼 `eye_ball` / `eye_socket`）**：`D:/FPS3D/FPSGAME/Source/FPSGAME/Skills/ColdSteelSkillCombat.cpp`
- **数值/韧性/特性/预载/F6 刷怪注册**：
  - `Source/FPSGAME/Monsters/MonsterCoreStats.cpp`（Lv9 LORD，Def=56 / Mdef=68 / CritRes=28）
  - `Source/FPSGAME/Monsters/MonsterToughnessProfiles.cpp` + `Content/ColdSteelData/monster-toughness.json`（`rootseer_lord`, LORD=600, `Trait.LargeBody`×2）
  - `Source/FPSGAME/Monsters/MonsterTraits.cpp`（`EMonsterTrait::LargeBody`）
  - `Source/FPSGAME/Monsters/MonsterPreloadRegistry.cpp`
  - `Source/FPSGAME/Development/DevelopmentSpawnComponent.cpp`（F6 调试刷怪：`魔眼菌丝树精（首领）`）
  - `Config/DefaultGame.ini`（`+DirectoriesToAlwaysCook=(Path="/Game/Monsters/RootseerLord")`）
- **自动化制作脚本（Blender 5.1 & UE 5.8）**：
  - `Tools/Monsters/RootseerLord/step0_inspect_glb.py`（原件拓扑与尺寸检测）
  - `Tools/Monsters/RootseerLord/step1_rig_and_animate_rootseer_blender.py`（V2 +40% 体积 `388.6 cm` 29 骨绑定、平滑解剖权重、4K PBR + 2K 3D 空间自发光掩码、4 级骨架 LOD 与 7 条 60fps 动画含 `2.25s` 断冠坠地死亡）
  - `Tools/Monsters/RootseerLord/step1b_author_rootseer_death_debris_blender.py`（原模切割 7 件暗心材实心封口 3D 断裂残骸 + 2 套低面特效网格）
  - `Tools/Monsters/RootseerLord/step2_import_rootseer_lord_ue5.py`（UE 5.8 `-NullRHI` 全套资产/物理/7 残骸 KBoxElem/3 套 SM6 死亡特效导入）
  - `Tools/Monsters/RootseerLord/step3_qa_rootseer_d3d12.py`（UE 5.8 `-d3d12` 多姿态与光照实拍验收）
  - `Tools/Monsters/RootseerLord/step4_author_rootseer_laser_vfx_ue5.py`（UE 5.8 `-NullRHI` 生成 3 套 SM6 紫色激光特效材质 `M_RootseerLord_{VoidLaser,VoidOrb,VoidTendril}`）
  - `Tools/Monsters/RootseerLord/step5_qa_rootseer_laser_d3d12.py` + `step5b_compose_laser_sheet.py`（UE 5.8 `-d3d12` 离屏 6 视角实拍与骨骼后坐/抖动定量审计）
  - `Tools/Monsters/RootseerLord/step6_author_rootseer_spore_domain_vfx_ue5.py`（UE 5.8 `-NullRHI` 生成 4 套 SM6 孢子尘领域材质 `M_RootseerLord_{SporeDomainField,SporeDomainCurtain,SporeDomainPlume,SporeDustMote}`）
  - `Tools/Monsters/RootseerLord/step7_qa_rootseer_spore_domain_d3d12.py` + `step7b_compose_spore_sheet.py`（UE 5.8 `-d3d12` 离屏 6 视角实拍、左右抖动定量审计与参数契约校验）
  - `Tools/Monsters/RootseerLord/step8_author_rootseer_summon_eye_blender.py` + `step8b_import_rootseer_summon_eye_ue5.py`（Blender 5.1 独立魔眼模型 `SM_RootseerLord_SummonEye` 3 级 LOD + 2K PBR 与 UE 5.8 焦黑古木/骨白红瞳校色紫尘消融材质 `M_RootseerLord_SummonEye` 入库）
  - `Tools/Monsters/RootseerLord/step9_qa_rootseer_summon_eyes_d3d12.py` + `step9b_compose_summon_eyes_sheet.py`（UE 5.8 `-d3d12` 技能三紫尘凝聚淡入、独立模型细节与双次级激光 6 视角实拍 → `Sheet_05`）
  - `Tools/Monsters/RootseerLord/step10_author_root_entangle_sigil_2k.py` + `RootEntangleSigil.hlsl`（2K 4 通道线性 BC7 紫荆魔眼法阵纹理与 ArcaneCirclesV3 3 层反旋着色器）
  - `Tools/Monsters/RootseerLord/step10b_author_rootseer_phase2_meshes_blender.py` + `step10c_import_rootseer_phase2_ue5.py`（Blender 5.1 雕塑 3 套 2-LOD 根系网格 `SM_RootseerLord_{AnchoredRoots,EntangleRoot,RootCage}` + 焦黑古木紫菌材质 `M_RootseerLord_RootWood` 与紫阵材质入库）
  - `Tools/Monsters/RootseerLord/step11_qa_rootseer_phase2_d3d12.py` + `step11b_compose_phase2_sheet.py`（UE 5.8 `-d3d12` 二阶段扎根/360° 转向/4 眼/+1s 激光/紫阵/16 根刺/盘根囚笼 6 视角实拍与骨骼定量审计 → `Sheet_06`）
  - `Tools/Monsters/RootseerLord/step13_author_v7_eye_and_sculpted_roots_blender.py` + `step13b_import_v7_eye_and_roots_ue5.py`（V7.3 纯浮空魔眼零木帽精确重心 4K→2K 纹素转移 + 根系基础与 UE 5.8 3-LOD 正式入库）
  - `Tools/Monsters/RootseerLord/step14_author_v8_slender_anchored_roots_blender.py` + `step14b_import_v8_anchored_roots_ue5.py`（V8.3 1:1 冷炭灰/银灰风化高光 2K PBR 与纤细盘根迭代）
  - `Tools/Monsters/RootseerLord/step15_author_v9_crooked_roots_and_growth_blender.py` + `step15b_import_v9_crooked_roots_ue5.py`（V9.2 深扎地底 `Z=-38.1 cm` 曲折三代 Y 分叉盘根 + 正圆同轴腰套 + `UV1 GrowUV` 自上而下 WPO 活体生长 + 弹性扭力）
  - `Tools/Monsters/RootseerLord/step16_author_v10_waist_and_skill5_blender.py` + `step16b_import_v10_all_ue5.py` + `step16c_import_and_qa_v10_d3d12.py` + `step16d_compose_v10_sheets.py`（V10 现行终版：14 根向上渐细腰藤抱合 + 6 根内收交织支撑根 + `WaistJitterVec` 同频同向抖动 WPO + 技能五 3 变体畸形荆棘 `EntangleRoot{,_B,_C}` + 径向 `UV1` 地上缠绕根须网 `EntangleGroundWeb` + 高曲率活体盘升 `RootCage` + 单 DrawCall 56 尘粒 + 12 帧 D3D12 定量自检）

## 2. F 盘可编辑源、正式包与审片路径
- **原始重拓扑 GLB 归档**：`F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/RootseerLord/Raw/Meshy_AI_Rootseer_20261215_texture_remesh_quad.glb`
  - `SHA-256`: `435CC6623D2E435A9F5C3AE31DC06888831F0EB54DA04303F638F0E68E5C1CD4`
- **Blender 5.1 绑定与技能主工程**：`RootseerLord_Master_CM.blend` · `RootseerLord_V10_WaistSyncAndSkill5Briars_CM.blend`（V10 现行终版腰部抱合盘根与技能五 3 变体/地上缠绕网/活体根笼）· `RootseerLord_V9_CrookedRootsAndGrowth_CM.blend`（V9.2 历史）· `RootseerLord_V8_SlenderAnchoredRoots_CM.blend`（V8.3 历史）· `RootseerLord_V7_PureEyeAndSculptedRoots_CM.blend`（V7.3 现行纯魔眼）· `RootseerLord_ExtractedEyeAndRoots_V6_CM.blend`（历史）· `RootseerLord_SummonEye_CM.blend` · `RootseerLord_Phase2Roots_CM.blend`（均位于 `F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/RootseerLord/`）
- **4K/2K 原始贴图源**：`F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/RootseerLord/Textures/T_RootseerLord_{BC,ORM,N,EmissiveMask,SummonEye_*,RootWood_*,RootEntangleSigil_2K}.png`
- **FBX 导出源（4-LOD 骨架 + 7×60fps 动画 + 7 件 2-LOD 断裂残骸 + 2 特效网格 + 3-LOD 独立魔眼 + 3 套 3-LOD 二阶段根系网格）**：
  - `F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/RootseerLord/Exports/Mesh/SK_RootseerLord_LOD{0,1,2,3}.fbx`
  - `F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/RootseerLord/Exports/Animations/A_RootseerLord_{Idle,DriftWalk,DriftChase,AlertAwaken,HitReact,StunLoop,Death}.fbx`
  - `F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/RootseerLord/Exports/DeathDebris/SM_RootseerLord_Debris_*_LOD{0,1}.fbx`
  - `F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/RootseerLord/Exports/VFX/SM_RootseerLord_{ImpactRing,SporePlume}.fbx`
  - `F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/RootseerLord/Exports/SummonEye/SM_RootseerLord_SummonEye_LOD{0,1,2}.fbx`
  - `F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/RootseerLord/Exports/Phase2Roots/SM_RootseerLord_{AnchoredRoots,EntangleRoot,EntangleRoot_B,EntangleRoot_C,EntangleGroundWeb,RootCage}_LOD{0,1,2}.fbx`
- **正式 UE 5.8 包（F 盘 `Content`）**：`/Game/Monsters/RootseerLord/{Textures/*(13),Materials/*(15),Meshes/{SK_RootseerLord*,SM_RootseerLord_SummonEye,SM_RootseerLord_AnchoredRoots,SM_RootseerLord_EntangleRoot,SM_RootseerLord_EntangleRoot_B,SM_RootseerLord_EntangleRoot_C,SM_RootseerLord_EntangleGroundWeb,SM_RootseerLord_RootCage},Animations,DeathDebris,VFX}`
- **生产回执**：`F:/FPSGAMEData/ArtProduction/RootseerLord/V10_WaistSyncAndSkill5Briars/{v10_blender_receipt,v10_ue5_import_receipt,v10_d3d12_qa_receipt}.json` · `V9_CrookedRootsAndGrowth/` · `V8_SlenderAnchoredRoots/` · `V7_PureEyeAndSculptedRoots/` · `V6_ExtractedEyeAndRoots/` · `V5_Phase2Rooted/` · `V4_SummonEyes/` · `V3_SporeDomain/` · `V2_LaserAndAI/` · `V1_RigAndBaseMotion/`
- **审片图板与归档**：V1–V10 审片图板、旧草稿 `.blend`/脚本与一次性日志已随 [HedgeMazeHiddenPassageAndRootseerCloseout20261216 发布与归档清单](../../Docs/Publication/HedgeMazeHiddenPassageAndRootseerCloseout20261216/README.md) 按 SHA-256 零误差归档至 `trash/HedgeMazeHiddenPassageAndRootseerCloseout20261216/`（保留全部原 GLB、Master/V7/V10 `.blend`、全套 FBX/PBR 与各版 `*_receipt.json`）。
