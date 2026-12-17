# COD 快速投掷物系统（XM-108 / M-440 / M-84X）扩展、弹道一致与 3A 特效契约

> 覆盖路径：`Source/FPSGAME/Weapons/Throwables/`、`Content/ColdSteelData/items.json`、`Config/DefaultGame.ini`（`/Game/Weapons/Throwables` AlwaysCook）、`Tools/Weapons/Throwables/`。

## 1. 多弹种统一扩展清单（新增第 N 种投掷物零遗漏）
1. **枚举与资产注册**：在 `ThrowableTypes.h` 扩展 `EThrowableKind`、`IsThrowableDefinition`、`ResolveThrowableKind`、`GatherAssetPaths` 与对应 3-LOD 网格/VFX/音效常量。
2. **物品表与图标**：在 `Content/ColdSteelData/items.json` 注册 `grid_w=1, grid_h=2, stack_max=3` 及 `ue_icon=Icons/<id>.png`；Cycles OptiX `AgX - Base Contrast` 渲染标准 `320×640` RGBA 透明通道 1×2 图标。
3. **跨子系统联动（6 处）**：
   - `ColdSteelConsumablePresentation.cpp`：新增专属浮窗参数段与实时公式预览（数值遵循 `暴击率+10%` 规范）。
   - `ColdSteelPickupConsumable.cpp`：登记世界实体掉落静态网格（`SM_*_Full`）。
   - `CombatFormulaRuntime.cpp`：若为魔法/火伤通道，登记 `UDamageType` 至 `IsMagic` / `IsFire`。
   - `ExplosiveWarningSubsystem.cpp`：统一跟踪飞行中的 `AXM108FragProjectile` 进行危险预警。
   - `DungeonRandomEventNode.cpp`：`藏宝库裂痕 (treasureVault)` 通过 `ThrowableAssets::IsThrowableDefinition` 自动识别所有随身投掷物（`Place 0/5`），无需硬编码单款 ID。
   - F6 物品搜索框（`DevelopmentPanelWidget` / `DevelopmentItemPicker`）：自动读取目录实时过滤。

## 2. 双模式操作与交互互斥契约
- **快捷栏（1–0）**：点按 = 速投；长按 = 显示 `FPSMagicPreview` 同款红色虚线抛物线 + 落点准星环 + 首次反弹轨迹（碰炸类如 M-440 在首次硬表面撞击点截断红线并画双环）。
- **背包右键手持（`EquipHandheld`）**：先拷贝 `PendingItemId` 防关闭背包清空引用；进入未拔销手持待机（`HeldDraw / HeldIdle / HeldWalk / HeldSprint / HeldHolster`）；左键点按速投、长按左键出红线松手投出、右键插销取消回手持待机（零损弹）。
- **自动放下与设备隐藏**：滚轮切枪或触发任意占手动作（技能/魔法/喝药/进食/换弹/快速近战/提油）均调用 `DropHandheldForOtherAction(Pawn)` 立刻放下手雷恢复原装备；`TacticalDeviceComponent` 通过 `UFPSThrowableComponent::IsStowingEquipment(Pawn)` 同步隐藏 1P/3P 枪械镭射与战术手电。
- **准星下倒计时**：拔销后**不在上方提示栏刷屏**，仅在 `ColdSteelCrosshair.cpp` 准星下方绘制倒计时与进度条，并复用 `ColdSteelUI::ActionProgressColor` 随剩余引信同步变色。

## 3. 预览与实弹 1:1 弹道一致（防凭空近距被挡）
- **根治坑点**：严禁在弹道预测或手雷飞行步进中使用 `SweepSingleByObjectType`（会撞上空气中隐形 `OverlapAllDynamic` 触发体或飞出的拉环/握片导致近距凭空弹回）。
- **标准方案**：红线预览（`SweepGrenadeSolidStep`）与权威飞行（`AXM108FragProjectile`）统一使用 `FFPSAttackQuery + RangedAttackQuery::SweepSingle(..., ECC_Visibility)`，跳过 `bOnlyOwnerSee`、死尸与瞬态件；脱手拉环/握片 `AXM108DetachedPart` 设为 `PhysicsOnly` 碰撞。

## 4. 碰炸类持续地面特效防悬空贴落（M-440 基准）
- **解耦引爆点与火海落点**：`AXM108FragProjectile::ServerDetonate` 分离 `IgnitionOrigin`（撞墙/半空/手中过煮闪爆点）与 `GroundOrigin`（若撞垂直墙先沿法线外推 `26 cm`，再向下射线检测最远 `900 cm` 锁定硬地表并设 `bHasGroundedFireZone`；真悬崖/无底洞仅播空中爆闪绝不生成悬空火海）。
- **火焰与烟雾分层基线**：火焰主体保持单套全半径统一 `NS_MeteorGroundFireR8` + 整片 `SM_M440_MoltenDisc / M_M440_MoltenPool` + `ADemolisherScorchMark` + V1 3 瓣瞬时镁热闪爆 + 单 DrawCall 48 枚 ISM 火星（优于碎片化旋转体积火球）；烟雾沿用 XM-108 级贴地径向烟幕环 + 8 团外卷贴地烟浪 + 10 柱黑炭浓烟 + 6 柱末段焖烧缓散烟柱（`Dissolve 0.05→0.92`）。

## 5. Non-Nanite 3-LOD、贴图显存与渲染/音频预算
- **网格预算**：所有手雷主体/分件属 1P/3P 动态挂载与自旋投射物（E/F 类），**严格关闭 Nanite**；`Full / Body` 标配 3 级手工 LOD 并显式写入屏占比 `[1.0, 0.34, 0.14]` + 单图元简单碰撞（`CTF_USE_DEFAULT`）；VFX 网格（C/H 类）关闭碰撞、阴影、RT、DF、Decal。
- **贴图预算**：源图在 F 盘保留 4K PNG，UE 导入通过无损 `MaxTextureSize` 收敛为 **`BaseColor=2048 / Normal=2048 / ORM=1024`**（`NeverStream=False`），单雷峰值显存 `~8.7 MiB`（较全 4K 省 `~76%`）。
- **飞行与特效轻量门禁**：飞行手雷关闭 `CastShadow` 防 5 cm 小体每帧脏化 VSM 页；非权威客户端飞行期关闭 `SetActorTickEnabled(false)`；FX 光源严格单盏无影 `k=7.2`；动态创建组件全部调用 `AddInstanceComponent` 且 MID 收录于 `UPROPERTY() OwnedMIDs`；所有 3D `PlaySoundAtLocation` 必传 GC 根常驻 `ThrowableAudio::GetBlastAttenuation()` / `GetFoleyAttenuation()`。
