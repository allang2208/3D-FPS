# 树篱迷宫构装体（提灯/持烛魔偶）：V3 破布法袍、长柄武器动力学、方案 C 布娃娃与冰墙破障规范（`2026-12-16`）

> 适用范围：类人构装体与穿长袍/双持/长柄武器怪物的网格法袍布料、长柄攻距与冰墙/城防触发、方案 C 衰减 SLERP 布娃娃与掉落武器、以及多火苗/法球光源性能。源码真源：[ALanternHuskMonster](../../../Source/FPSGAME/Monsters/LanternHuskMonster.cpp)、[LanternHuskClothAuthoring](../../../Source/FPSGAME/Monsters/LanternHuskClothAuthoring.cpp)、[ALanternHuskArcaneOrb](../../../Source/FPSGAME/Monsters/LanternHuskArcaneOrb.cpp)、[ACandleHuskMonster](../../../Source/FPSGAME/Monsters/CandleHuskMonster.cpp)。

## 1. 构装体破布长袍（V3.7b 方案 A Chaos Cloth + 零穿模腿）

1. **五瓣破布裙 + 收束内侧遮蔽**：禁止整筒无缝死圆裙或暴露腿裆截断悬空；以连续焊接腿部+躯干底模为骨架，配 5 瓣不规则残破外裙与锯齿破洞裆舌，确保腰部贴合不外扩。
2. **方案 A 低抖动 Chaos Cloth 权重与 `MaxBounds` 门禁**：
   - `SimulationProxy` 仅保留裙摆模拟区；腰带、上衣、肩袖及腿裆上沿严格归零（`MaxDistance = 0`）刚性蒙皮跟随骨骼；
   - 裙摆下沿渐变开放 `MaxDistance`，同时把裙底内侧碰撞体与 `AnimPhys`/`PA_LanternHusk` 大腿/小腿双胶囊（`Sphyl`）对齐，在攻击大跨步时杜绝腿部反向穿透裙面或裙摆拉出针状尖刺；
   - 离线/运行时仅在 `FindNearestLocalViewerLocation` 视距滞回窗内（进入 `< 2600 cm`、退出 `> 3200 cm`）启用布料模拟，超出视距立刻冻结以节省 CPU。
3. **无头独立运行库生成**：通过 `ULanternHuskClothAuthoringLibrary` 在无头 UE5 导入期自动把 `SK_LanternHusk_ClothBuildSource` 烘焙为正式布料资产并挂载至 `SK_LanternHusk` / `SK_CandleHusk`，参考脚本：`Tools/Monsters/LanternHusk/V3_ScratchRobe/{step2_build_lantern_husk_v3_blender.py,step3_ue5_import_lantern_husk_v3.py}`。

## 2. 长柄武器（180 cm 烛台）双手抓握、旋转胸框避胸与矿工标准攻距

1. **旋转胸框清障方程（防长柄挥击穿胸/穿头）**：
   - 长柄双手握持（左手导引 + 右手主握）做大横扫或双连突刺时，不得使用固定世界轴手位偏移；须在胸部局部坐标系以当前柄杆转角求解手点避障约束 `cl * cos(theta) - cf * sin(theta) >= 0.215`（m），保证杆身全程擦胸外绕、不切入躯干或灯笼头。
   - 所有 8 组动作（待机/走/追/横扫/二连突刺/5 段冲刺戳刺/奥术球/死亡）在 Blender 端按固定长柄参考轴精确反解双臂 IK，实现左右手与杆身 `0 mm` 脱手与零穿模。参考脚本：`Tools/Monsters/CandleHusk/{step2_build_candelabra_v2_polearm_blender.py,step6b_polish_candlehusk_full_suite.py,step6c_rebuild_burst_double_thrust.py}`。
2. **矿工标准表面攻距 + 冰墙/村庄防御主动破障契约**：
   - 长柄怪近战/长柄命中距离必须按**表面距离**（扣除攻防双方胶囊半径）与模型物理长度 1:1 匹配（如 `LongMeleeRange = 235 cm`、二连突刺走廊 `250 cm`、横扫弧长 `240 cm`、5 段持续冲刺戳刺走廊 `245 cm` 并带击退）；
   - **冰墙/防御栅栏防卡死铁律**：凡重写 `SelectAttackFor(AActor* Target)` 的近战/长柄怪，**绝不可仅靠 `UAttackHitbox::GetActorDist` 或默认近距离才出招**——面对玩家冰墙（`AFPSIceWallActor`）或村庄城防障碍时，若目标非玩家且阻挡前进，必须在长柄/近战可达表面距内主动触发对应近战/破障招式，且 `EvaluatePolearmCorridorHit` / `EvaluatePolearmArcHit` / 冲刺走廊判定须显式包含冰墙与可破坏防御建筑通道，杜绝怪贴墙罚站。

## 3. 方案 C V2 衰减 SLERP 布娃娃与掉落武器性能/防穿地契约

1. **18 刚体 / 17 关节自定义物理资产（`PA_LanternHusk`）**：
   - 覆盖骨盆、脊柱、颈/灯笼头、左右上臂/前臂/手、左右大腿/小腿/脚，避免复用不匹配的通用骨架物理资产导致灯笼头或细腿穿地抖动。
   - **方案 C V2 死亡交接**：死亡起手沿用轻盈倒地动画前半程（约 `0.28–0.35 s` 保留受击方向感），随后平滑衰减 SLERP 驱动刚度切入完整 Chaos 布娃娃，并切换至**无武器版 `SK_*_CorpseFollow`**（双腿跟随、无多余武器骨骼），同步休眠并回收 Tick。参考脚本：`Tools/Monsters/CandleHusk/{step7_author_candlehusk_death_and_corpse.py,step7b_import_death_and_rebuild_pa_ue5.py}`。
2. **掉落长柄武器防卡地与渲染隔离**：
   - 武器掉落物（`SM_CandleHusk_Candelabra`）在客户端异步/启动期预载，死亡瞬间从武器 Socket 世界变换生成并施加轻量地面抬升裕量（防刚体生成即嵌地弹出），短时休眠物理；
   - 掉落静态网格必须关闭 `bAffectDistanceFieldLighting = false`、`bVisibleInRayTracing = false`、`SetCanEverAffectNavigation(false)` 并设 `CullDistance = 4800 cm`；专用服（`NM_DedicatedServer`）严禁生成或加载纯视觉尸体网格与掉落武器。

## 4. 奥术投射物光源与 5 簇克隆火苗（`NS_TorchFlame`）规范

1. **法球光源严守 `ue5-lighting-workflow` 紧缩衰减**：`ALanternHuskArcaneOrb` 伴随点光禁止默认物理平方反比无界过曝，必须设 `ELightUnits::Unitless`、`bUseInverseSquaredFalloff = false`、`LightFalloffExponent = 7.0f`、紧缩衰减半径、`bCastShadows = false`、`bCastVolumetricShadow = false`、`bAffectGlobalIllumination = false`。
2. **5 簇烛台火苗零倒挂与滞回启停**：
   - 从 `NS_TorchFlame` 离线克隆 `NS_CandleHusk_Flame` 缩放至烛芯尺度，挂接 `candle_sockets.json` 导出的 5 根烛芯骨骼 Socket，且**必须设置 `FlameComp->SetUsingAbsoluteRotation(true)`**（世界朝上），防止怪俯身或横扫挥动烛台时火苗朝下倒烧穿蜡；
   - 5 簇火苗与伴生烛光共享同一 `FindNearestLocalViewerLocation` 滞回门禁（`2600 / 3200 cm`），并采用 `13.3 Hz` 脏检查限频更新动态材质 `Emissive` 与点光强度，远离即完整 `Deactivate` + `SetVisibility(false)`。
