# M16A2 传说枪身改造、旋转子件防剔除、非弹药带核心弹药与 UE 5.8 无头门禁

> 适用范围：基于活体 M16/AR-15 骨架克隆新传说枪身（如「晨曦裁决 · 圣契枪身系统」`M16DawnVerdict_20261214`、「星陨仪轨 · 精密星图枪身系统」`M16AstralOrrery_20261215`）、枪身动态旋转陀螺环/球核组件、不进弹药带的专属特殊核心弹药（`astral_orrery_core`）、3A 体积电浆爆炸 VFX/重低音音频与 UE 5.8 无头导入/审计脚本。

---

## 1. 活体骨架 RefPose 防 1P 手指拉爆与分壳法线强锁

1. **必须从活体 `SK_*_Manny` 克隆 `RefSkeleton`（严禁混入 A-Pose 臂/指 RefPose）**
   - 仅在 Blender 导出枪身再把手臂骨架回拼时，极易把 58 根臂/指骨骼的 `RefSkeleton` 写成 A-Pose（偏差 `17–91 cm`），在 1P 待机增量叠加上直接引发五指拉爆入镜（镜头上方出现不明条状网格）。
   - **硬门禁**：导入脚本（`step5_import_*_ue.py`）必须直接克隆活体原厂 `SK_M16_Manny` 保留位一致 `RefSkeleton`，仅手术替换枪身与纯净 `BareSkinV9` 裸臂槽，导入后**冷启重载回读断言 `bone_diffs == 0 / 108`**，并验证 `num_lods >= 4` 与显式非零 `ScreenSize`。
2. **薄壁提把/内拱禁分壳 `recalc_face_normals`**
   - Blender 对带开口镂空或分壳拼接的提把/机匣执行 `bmesh.ops.recalc_face_normals` 会翻转内拱面法线导致 1P 背面剔除漏空。
   - **解法**：对机匣/提把壳体禁用分壳自动重算法线，改为以原厂 `SK_M16_Manny` 表面构建 `BVHTree` 做逐面法线同向强锁（`dot(n, ref_n) < 0` 才翻面，验 `0` 翻转面）。
3. **M16 单下方导轨战术位与 5 款去环前握把**
   - M16A2 护木移除副战术位 `tactical_secondary`，仅保留单 `tactical` 槽并由 `TacticalDeviceComponent.cpp` 的 `M16BottomRailMount` 挂接无环平面皮轨战术件至下导轨 `Y=44.5 cm`（全前握把零干涉）；老存档由 `GunsmithSystem::Normalize()` 无损迁移。
   - 5 款 `SM_M16_{angled,vertical,tactical_vertical,canted,prism}` 剥离护木环绕铁圈后，导入期必须统一生成 **3 级 Non-Nanite LOD（`100%/48%/20%`，`ScreenSize=[1.0, 0.28, 0.10]`）**、`NoCollision` 与 `CastShadows=False`。

---

## 2. 骨挂动态旋转子网格防 UE 5.8 视锥剔除与 3P 减面

1. **`bUseAttachParentBound = false` + `SetBoundsScale(14.0f)` 根治子件隐身**
   - 挂在骨骼 Socket 或空 `USceneComponent` 枢轴下的小尺度动态旋转网格（如星陨仪轨的 `SM_M16Astral_OrbCore` 与三轴陀螺环 `Ring1..3`），若保持默认 `bUseAttachParentBound = true`，当父枢轴为 0 范围 `USceneComponent` 时会被 UE 5.8 视锥/遮挡剔除直接裁掉（1P 画面中圆环瞬间消失）。
   - **标准做法**：所有骨挂/枢轴挂动态武器子件创建期统一设 `bUseAttachParentBound = false`、`SetBoundsScale(14.0f)`、`SetCollisionEnabled(NoCollision)`、`SetCastShadow(false)`、`SetVisibleInRayTracing(false)`、`bAffectDistanceFieldLighting = false`、`bAffectDynamicIndirectLighting = false`、`bReceivesDecals = false`，并打上专属隔离标签（如 `DynamicRingTag`）避免枪身切换残留或被通用附件清理误删。
2. **小件高频旋转网格做 3 级 Non-Nanite LOD + 3P 晚进重建**
   - 动态旋转环/球核受 1P 贴脸和 3P 多人共享影响，严禁盲开 Nanite（高频动态变换 + 透明/自发光混合槽位不适用 Nanite），应做 **3 级 Non-Nanite LOD（`100%/45%/18%`）**，在 3P 远距将三环+球核面数压缩 `-82%`；同时在 `FPSPlayerBodyEquipment` 确保 Late-Join 与外观重建路径补齐远端 3P 动态环重建。
3. **死字段陷阱：`physical_damage_mult` 而非 `physical_attack_mult`**
   - `gunsmith.json` 枪身词条只识别 `physical_damage_mult`；误写为 `physical_attack_mult` 会被解析器静默忽略导致实机 +0% 伤害。凡改枪身词条必须同时核对 `GunsmithSystem` 字段解析表与角色面板实时数值。

---

## 3. 非弹药带特殊核心弹药（`astral_orrery_core`）全链路契约

1. **严格隔离于常规弹药带（AmmoPouch）**
   - 专属高价值核心弹药（`1×1` 背包格、`maxStack=100`、枪械工作台制造）**严禁写入 `ammo_types.json`**，只登记于 `items.json`（常规背包道具）与 `ammo-crafting-recipes.json`（工作台弹药制造列表），并在 `ColdSteelGunAmmoCraft.cpp` 增加非 `ammo_types` 配方卡片分支，保证可制作、可丢弃、可堆叠，但绝不进入弹药带。
2. **禁止继承 `HasInfiniteReserveAmmo()` 免费放行**
   - 凡明确要求“发射必耗 1 颗核心、无核心无法发射”的特殊弹药（如星陨超载电浆炮），权威扣耗与本地预检**严禁**套用 `HasInfiniteReserveAmmo()` 沙盒无限弹药旁路（包括 `DayNight_Lighting` 测试图），确保全图一致消耗；缺失核心时仅播轻机械咔嗒锁止音 + 准星/右下角 HUD `缺少星陨核心 (0)`，**不弹屏幕顶部提示栏通知**，由 `fps.M16Astral.GiveCore` 提供调试发核入口。
3. **服务端客机背包扣核防 2 秒 `TickUpload` 复制刷弹（P0 联机铁律）**
   - 当权威服务器直接修改远端客机影子档背包（扣除 1 颗 `astral_orrery_core` 等武器消耗品）时，必须同步执行：
     - `++Next.CampfireInventoryRevision;`
     - 调用 `PlayerState->NotifyWarehouseUpgradeCommitted()`（或等价权威提交通道立即标脏并强推 Owner 镜像 + `ForceNetUpdate()`）。
   - 否则客机每 2 秒周期上传（`TickUpload`）携带旧 `CampfireInventoryRevision` 与旧背包快照，会立刻把刚扣掉的核心覆写还原，形成零成本无限刷弹漏洞。
   - 同步须对客户端上报的瞄准方向/弹道终点做 `ContainsNaN()` / 零向量长度消毒与单发发射速率门控。
4. **零显存增量复用 3D 掉落核心网格**
   - 地面掉落拾取模型 `SM_M16Astral_CoreAmmo` 直接合并现役核心+三环几何并复用枪身已加载的 3 套 SM6 材质（`+0 MB VRAM`），启用 3 级 Non-Nanite LOD（`11.6k/5.2k/2.1k`）与简单球体碰撞（`ScriptCollisionShapeType.SPHERE`）。

---

## 4. Blender 5.1 导出与 UE 5.8 `-run=pythonscript` 无头陷阱

1. **Blender 5.1 厘米级 StaticMesh FBX 导出铁律**
   - 导出小尺寸零件（如 `9 cm` 核心弹药）时，使用 `apply_scale_options="FBX_SCALE_NONE"`（禁止 `FBX_SCALE_ALL` 将毫米级面缩塌），并在 UE 导入 `FbxStaticMeshImportData` 设 `remove_degenerates = False`，防止细环被误判退化面整片剔除。
   - Blender 5.1 内置 Python 不含 `PIL`；任何需要 `PIL` 拼图/压 GIF/裁剪图标的流程必须拆分为独立 Blender 渲染脚本 + 系统 Python 合成脚本（或 `--compose` 子模式）。
2. **UE 5.8 `-run=pythonscript` 命令列安全 API**
   - `unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)` 在 `-run=pythonscript` 下可能返回 `None`，必须写兜底 `or unreal.new_object(unreal.StaticMeshEditorSubsystem)`；简单碰撞枚举为 `unreal.ScriptCollisionShapeType.SPHERE`，读三角面用 `sm.get_num_triangles(lod_idx)`。
   - 在同一个命令列进程中调用 `save_loaded_asset` 后，**禁止**紧接着调用 `AutomationLibrary.finish_loading_before_screenshot()`（极易死锁卡住命令列）；将离线保存与 D3D12 离屏截图拆成两次调用，截图前用 3 次预热 `cap.capture_scene()` 替代阻塞等待。
   - 并行会话同时运行 `Build.bat` 可能留下过期的 UHT `*.gen.cpp` 引发运行时 ABI 崩溃；交付编译前若检测到并行编译冲突，须 touch 本轮新改动头文件/源文件并确认全部源码相对 `UnrealEditor-FPSGAME.dll` 的 `STALE == 0`。

---

## 5. 3A 日夜可读电浆爆炸 VFX 与军工重低音能量音效标准

1. **告别廉价纯叠加光球：引入遮光暗核 + 体积烟雾 + Niagara 4 发射器**
   - 纯 `BLEND_Additive` 叠加球体在白天白大理石场景下极易过曝发白显廉价。3A 爆炸应组合：**吸积内爆暗核 + 高对比蓝黑体积烟雾/冲击波（带 Translucent/Masked 暗色烟灰基底压住白底）+ 4 发射器 Niagara**（黑蓝体积火山烟 + 抛物线离子火花 + 翻滚炭化蓝边碎屑 + 贴地冲击烟尘），并同时在白天亮底与夜间暗底双环境 D3D12 实拍验收。
   - 贴地魔法阵/净化波特效（如「圣辉净化波」）须用 `ECC_WorldStatic`（`ImpactNormal.Z >= 0.45`）探测地面，保持严格水平（`Pitch=0, Roll=0`）悬浮 `FloorZ + 14..16 cm` 防斜坡穿地。
2. **军工科幻重低音音效（零卡通扫频）**
   - 禁用纯正弦高频上扫（极易显卡通玩具感）；以工程实录母带为机械骨架叠加 `38–92 Hz` 重低频核反应堆律动 + 高瞬态宽带爆震冲击，输出全套 `48 kHz / 24-bit` 1P 立体声 + 3P 单声道 `_3D` + 显式 `USoundAttenuation` 与并发上限 `USoundConcurrency`。
