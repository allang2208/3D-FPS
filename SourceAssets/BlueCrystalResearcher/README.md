# 蓝晶受控研究员（`BlueCrystalResearcher`）制作源与交付索引

> **当前版本**：`V11.1_LeadAim_20261209`（在 `V11_WalkStateTransitions_20261208` 移动状态机平滑过渡与 V10 蓝晶特效/音效/减益/42 体软刚布娃娃基础上，全技能接入共享 `MonsterSpellAim` 提前量判定：**悬浮晶针齐射**升级为蓄力预瞄 + `0.08g` 二次弹道提前量解算 + 掩体回退 + `94%/100%/86%` 封走位三连发；**地脉晶刺突涌**升级为蓄力预瞄 + `0.86s` 爆发点预判 + `#2/#3` 刺跨预判位微弧封锁；**晶冠谐振波**补充前摇预瞄，**`FPSGAMEEditor` 编链通过（`BUILD_EXIT=0`, `STALE=False`）**，`runtime_tested=false`）。
> **所属功能**：白崖深窟矿洞地牢（`QuarryCavern`）蓝色晶石异变系第二款精英怪物（Lv6 Elite 施法者，暂未入地牢随机刷怪池，待实测验收后放开）。

## D / F 盘路径映射（遵循 `WORKFLOW.md §4.1`）

| 类别 | 路径 |
|---|---|
| 正式 UE 5.8 包（F 盘 `Content`） | `/Game/Monsters/MineZombies/BlueCrystalResearcher/`（`F:/FPSGAMEData/Content/Monsters/MineZombies/BlueCrystalResearcher/`，已由 `DefaultGame.ini` `/Game/Monsters/MineZombies` 常驻 Cook 覆盖） |
| Blender 主工程与导出源（F 盘） | `F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/BlueCrystalResearcher/{BlenderMaster,Textures,Exports,MotionsColabV1,Audio,Concept}/` |
| 当批导入/动作/物理审计回执（F 盘） | `F:/FPSGAMEData/ArtProduction/BlueCrystalResearcher/V1_20261208/{assets_import_receipt.json,anim_audit_ue5.json,physics_and_refs_receipt.json}` · `F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/BlueCrystalResearcher/{anims_v6_import_receipt.json,MotionsColabV1/retarget_v6_report.json}` |
| 实拍与概念审查图 / GIF（F 盘） | `F:/FPSGAMEData/ArtReviews/BlueCrystalResearcher/V6_ColabMotion_20261208/{ue5_d3d12_v8_death_chaos_ragdoll_qa.png,ue5_d3d12_v6_colab_anims_qa.png,d3d12_v8_chaos_death_qa/chaos_ragdoll_telemetry.json,GIFs/GIF_ALL_BlueCrystalResearcher_V6.gif,GIFs/GIF_01..08_*.gif}` · `V1_20261208/{ue5_d3d12_v5_model_qa.png,ue5_d3d12_v5_all8_anims_qa.png}` |
| D 盘制作脚本 | `D:/FPS3D/FPSGAME/Tools/Monsters/BlueCrystalResearcher/{generate_researcher_textures.py,author_researcher_master.py,author_researcher_anims.py,retarget_researcher_colab_anims.py,fix_walk_and_restore_needle_v8.py,export_death_soft_anim.py,author_researcher_audio.py,import_resonance_pulse_audio_ue5.py,import_researcher_ue5.py,import_v8_three_anims_ue5.py,audit_researcher_ue5.py,render_v8_walk_needle_d3d12.py,render_researcher_death_chaos_d3d12.py,stitch_d3d12_v6_gifs.py,bake_physics_and_audit_ue5.py}` |
| D 盘 C++ 战斗与接线 | `D:/FPS3D/FPSGAME/Source/FPSGAME/Monsters/{BlueCrystalResearcher.h,BlueCrystalResearcher.cpp,BlueCrystalResearcherAttacks.h,BlueCrystalResearcherAttacks.cpp,HumanoidRagdollBudget.cpp}` |

## 核心规格与验收指标（V5_20261208）
- **下摆防穿模、零尖刺/零悬空与材质升级**：
  - **下摆穿模彻底清零**：修复此前 `bmesh.verts.index_update()` 缺失导致的跨腿权重污染，将上衣下缘齐腰截入腰带内部（`Z≥97.6 cm`），下摆重构为基于 `TROUSERS_AAA` 裤腿包络采样（`+2.2..6.0 cm` 净空）的左右分片风衣裙摆，采用严格同侧裤腿 KD 权重绑定（`Left→pelvis+thigh_l+calf_l`、`Right→pelvis+thigh_r+calf_r`，零对侧渗漏），步态与极端深蹲砸地下摆穿模清零；
  - **清零尖刺、穿模与悬空隐患**：裁剪边自动剔除双边界耳状尖刺三角与 `<30` 面微碎块，风衣下摆与衬衣下缘平滑有机收口；垂地长腰带尾改为贴腰穿袢短尾、右侧挎包上移外扩至腰后（深蹲零穿大腿）、左侧三试剂瓶底座实贴腰带（`0.005 cm` 零悬空）；
  - **布料与皮革 PBR 升级**：外套/长裤/衬衣/皮革升级 3x 高密实拍微织纹 + 褶皱法线与矿盐灰尘做旧，UE 5.8 材质加入 SM6 零新增贴图菲涅尔绒感（`Coat`/`Trousers`/`Shirt`），全部 36 张贴图 `NeverStream=False`，显式 3 级 LOD（`LOD0=102,906 tris` / `LOD1=56,597` / `LOD2=28,813`）。
- **全 8 套 60fps 动作 V5 精修**：
  - **地刺施法（`A_CrystalResearcher_VeinErupt`, 1.75s / 105f, `peak=2496.1°/s / 13.07×`）**：彻底去除线性匀速，重编为「慢蓄右臂高举过顶（`192.8 cm`）→ 11 帧悬停震颤 → 9 帧爆发全身深蹲（骨盆下沉 `-60 cm`）右拳掌解析式贴地砸击（`0.90s`，手腕 `14.3 cm` / 拳掌贴地 `Z=0`）+ 左晶臂高扬平衡 → 17 帧落地顿帧 → 逐椎沉重起身」；
  - **水晶环爆开（`A_CrystalResearcher_ResonancePulse`, 1.45s / 87f, `peak=944.1°/s / 10.53×`）**：深度缩身抱胸蓄压 → 5 帧极限顿停 → 6 帧爆发挺胸双臂高扬全展（锁骨自然外展后收，双臂越过水平线大幅张开、肘近伸展、十指全张、晶冠昂扬可见）；
  - **移动（`A_CrystalResearcher_Walk`, 1.87s / 112f, `150.0 cm/s`）**：延续矿工僵尸 `Walk_C` 重定向僵硬诡异步态与贴地靴底 IK，正/侧/背全视角下摆零穿模。
- **死亡后软刚混合布娃娃系统（V8 42 体 / 22 解剖软约束 `SK_BlueCrystalResearcher_PhysicsAsset` + `HumanoidRagdollBudget` 白名单注册）**：
  - **软体躯干主体（23 体 + 22 显式 `MakeFromXZ` 解剖软约束，`PM_CrystalResearcher_SoftBody`）**：含 5 段柔顺脊柱（`pelvis→spine_01..05→neck_01→head`，累计 `230°` 弯曲）、解剖中位偏置膝铰（`0..120°`）与肘铰（`0..112°`）、软限位缓冲（`Stiffness=65/55`）、关闭 `ShockPropagation`、下落后前 `0.95s` 极低阻尼（`0.03/0.06`；下摆 `0.08/0.16`）配合断线木偶差分塌陷初速，`0.95..1.90s` 渐进抬升落地阻尼平稳贴地；实拍 Chaos 物理验证双膝弯折 `165.3°..170.2°`、脊柱蜷曲 `115.6°`、骨盆 `11.8 cm` / 头 `4.7 cm` 彻底软塌；
  - **刚体碎裂水晶（19 块无约束独立刚体，`PM_CrystalResearcher_RigidCrystal`）**：晶头 4 块 + 左晶甲/手掌/5 晶指 + 胸核 + 3 背翼 + 右臂/腿碎刺全部零关节约束（且与皮肤/衣物零共享顶点），`Restitution=0.48`、`Density=2.65`、低阻尼（`0.04/0.07`），`0.34s` 交接瞬间施加径向抛射初速与自旋，真实撞击矿洞地面弹跳四散；稳定后统一由 `MonsterRagdollPhysics::CapturePose` → `UMonsterCorpsePoseAnimInstance` 冻结定格并退役 Tick（专用服全跳过零开销，迟入客户端直接持停最终碎裂帧）。
- **徒手三技能数值与 V10 蓝晶特效/音效/减益（Lv6 Elite：`HP=520`、`ATK=34`、`WalkSpeed=205`、`AnimationWalkSpeed=150`，`+0 MB` 新增显存，无寒冷）**：
  1. **悬浮晶针齐射（`NeedleVolley`, 1.60s, CD 4.8s）**：左手晶甲举臂召唤 3 根实体悬浮蓝晶针，于 `0.72/0.92/1.12s` 依次直射 `ABlueCrystalNeedleProjectile`（`1780 cm/s`, `0.78× ATK`）；发射与命中统一使用魔法冰锥碎裂音效 `S_IceImpact`，命中触发 `EmitColdImpact` + `P_IceSpikeImpact` + 12 片蓝晶 `AFPSIceSpikeFragments`。
  2. **地脉晶刺突涌（`VeinErupt`, 1.75s, CD 7.2s，绝对零度模型 + 深蓝水晶材质）**：右腐臂重捶地面（`0.90s`，`S_IceImpact` + 砸地冰爆），沿目标方向链式生成 4 簇 `ABlueCrystalVeinSpike`（`R=135 cm`, `1.35× ATK`）：蓄力期呈现预警圈 + 地形贴合 `M_AbsoluteZeroSigil` 法阵 + `NS_AbsoluteZeroInwardMist` 内吸；爆发期破土 5 尖雕塑蓝晶簇（`SM_AZ_GlacierSpire_01..03` + `SM_AZ_IceFangCluster` + 18 片 `SM_IceShard`，统一使用 `M_BlueCrystalSpider_Crystal` 蓝晶材质并驱动 `EmissiveStrength` 破土/预碎闪光）+ 冰面 `M_FrostSurfaceSheet` + 3D 冲击环 + `S_IceImpact`，停留结束后 `0.16s` 碎裂坍塌；命中击飞并施加 **`5s` 减速（`35%`）**，对冰墙 `1.65×` 强破。
  3. **晶冠低频谐振波（`ResonancePulse`, 1.45s, CD 7.5s, 触发 ≤360 cm）**：蓄力期伴随 `NS_AbsoluteZeroInwardMist` 内吸，`0.70s` 播放用户自定义并母带化导入的 `S_CrystalResearcher_ResonancePulse`（`3.364s`），释放 `ABlueCrystalPulseBurstVFX`（360° 3D 冲击环 + 7 处 `P_IceSpikeImpact` + 24 根高速径向飞射蓝晶刃 + 28 片弹跳碎晶 + 镜头震动），造成 `R=380 cm`, `1.15× ATK` 敌对专属强击退 + **`5s` 减速（`40%`）+ `5` 层流血（`AddBleedingHit`）**（零友军误伤）。
