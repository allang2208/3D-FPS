# HK416 传说枪身改造：纯叠加脉冲光带、长枪管扩展契约、Pass-5 4K CNC 烘焙与共享 G 槽主动技

适用对象：HK416 传说枪身系统（`HK416SilentHunter_20261214` 寂静猎手消音一体化系统、`HK416HeavyHydraulic_20261214` 液压重锤重工系统）及后续带机匣-护木一体化重构、动态表面光效/往复机械或共享 G 槽主动技能的现代步枪传说枪身。

---

## 1. 纯叠加脉冲光带与传说后托同轴直连（寂静猎手范式）

1. **去实心灯条，改 3 层无厚度叠加光带**：
   - 在 CNC 凹槽内构建硬边实心发光管易产生穿模塑料感与重影；改用内嵌深黑槽底 + 3 层贴面无厚度叠加载片（总面数约 `600` tris），材质采用 `BLEND_Additive` + `MSM_Unlit`（`~202 PS / 2 samplers`）。
   - 统一动态参数接口：`ShotWavePos`（开火贯通扫波）、`ShotSurge`（开火瞬时冲波）、`AdsDim`（1P ADS 防晃眼压暗至 `~44%`）、`HunterGlowState`（`0.0` 隐身消隐 / `0.24` 无充能或冷却深琥珀余烬 / `1.65` 就绪炽烈橙金脉冲）。
2. **专属传说后托去衔接块同轴直连**：
   - 复用跨枪传说后托（如 `SM_HK416_SH_LegendaryTacticalStock`）出现转接座冗余或缝隙时，在 Blender 中按连通组件剥离前端冗余转接/快锁块，将后托主轴直接平移至机匣尾环同轴坐标（零中间过渡块）。
   - 凡 `> 50k` tris 的非 Nanite 专用后托，导入必须生成 4 级 LOD（`[1.0, 0.30, 0.12, 0.04]`，如 `110.5k → 38.7k → 13.3k → 4.4k`）并经 `-NullRHI` 回读校验非单 LOD、零碰撞，且在挂载组件创建期直设 `bVisibleInRayTracing = false`、`bAffectDistanceFieldLighting = false`、`bAffectDynamicIndirectLighting = false`。
3. **1P/3P 拟态晶体同源折射隐身材质捕获解包**：
   - 隐身材质（如 `M_HK416_SilentHunter_Cloak`）必须启用 `bUsedWithSkeletalMesh`、`bUsedWithMorphTargets`、`bUsedWithClothing`，并同时覆盖 1P 枪械/手臂与 3P 全身/装备网格。
   - 捕获原材质快照时必须通过 `ResolveUncloakedMaterial` 跳过隐身材质本身，避免换装/刷新重叠期把隐身材质误存为“未隐身原材质”导致破隐后永久半透明。
   - 隐身期间同步接入 `MonsterAIController` 的 `IsStealthedActor` 脱战门控；任意攻击/施法先触发破隐结算（授予 `5 s` 可刷新「现身」增益）再执行当次伤害计算。

---

## 2. 长枪管传说枪身的外挂枪口偏移与重装契约（液压重锤范式）

1. **开放枪口槽的长枪管三处必同步偏移**：
   - 若传说枪身相对原厂延伸了枪管长度（如液压重锤 `+85 mm` 护木/枪管），在专属常量中显式声明两项坐标契约：
     - `BarrelExtensionCM = 8.5f`：沿 RefPose 枪口前向轴（HK416 为 `-Y`）平移外挂枪口/消音器，保证消音器锁环贴齐新出管口。
     - `MuzzleForwardOffsetCM = 10.73f`：同步前移裸管枪口焰、曳光弹与技能光束发射点（`FPSWeaponEmission.cpp`）。
2. **禁止同款多口径枪口配件跳过重算（关键防坑）**：
   - 在 `M4MuzzleVisual.cpp` 等枪口视觉挂载器中，当玩家已装通用多口径消音器并在原厂枪身 ↔ 延长枪管传说枪身间切换时，**严禁**因 `LastAppliedVariant == Variant` 提前 return——必须重新计算与当前枪身匹配的 `BarrelExtensionCM` 挂点偏移，否则消音器会缩进长护木内部。
3. **重导裸臂防坏权重门禁**：
   - 传说枪身合并原厂骨架生成新 `SK_*_Manny` 时，若旧 Blender 模板残留坏权重前臂（如 `37,128` 面旧臂），必须从活体 `SK_HK416_Manny` 精确拷贝洁净 `BareSkinV9` 裸臂槽并重建 4 级 LOD，同步更新 `modular_outfits.json`（Jason + Kaitlin 双角色）并将校验门禁写入重导脚本。

---

## 3. Pass-5 4K Cycles OptiX CNC 铣削硬表面工艺与 D3D12 验收标准

1. **几何与轮廓还原铁律**：
   - 参照概念图建模必须做多视图微距对照（侧视/俯视/斜 45°/4× 局部微距）：斜坡收口前罩用真实 3D 俯倾/仰切斜面与锥环（拒绝生硬方盒端盖）；机匣-护木衔接采用平齐一体夹环 + `0.8 mm` CNC V 槽（拒绝粗厚凸出方柱与下缘三角黑洞）。
2. **抗发黑半金属丝滑微珠喷砂与 DX UV 热区校准**：
   - Cycles OptiX 烘焙 `pid/pos/nrm/ao`（4K/2K，非重叠 UV）驱动程序化倒角亮银磨损与 3D 菱形滚花法线；航空 7075-T6 铝合金平表面保持 `Metallic ≈ 0.56` 防 UE 暗环境死黑，凸棱倒角磨损推至 `0.90`；与原厂深色顶轨（如 `Back_Rail_low`）衔接时通过材质 Lerp 轻度提亮匹配暖枪灰钛色。
   - UE DirectX 纹理坐标 `UV0.y` 与 Blender 垂直翻转：对彩虹烧蓝护套、热红内管芯等轴向梯度材质，必须校验实际 `UV0.y` 方向确保外露螺纹端恒冷、发热段留在镂空护套内部。
3. **WPO 往复机械限位与无头 D3D12 驻留门禁**：
   - 外部液压活塞杆采用 WPO 轴向往复驱动（如常规 `-1.15 cm` / 重穿模式 `-1.95 cm`），最大冲程必须严格校验落在前后钛轭环内部（零脱环、零穿入机匣）。
   - UE 5.8 `-run=pythonscript -d3d12` 实拍脚本必须调用 `finish_loading_before_screenshot()` 并在非物理曝光模式下拍摄，避免流送贴图未驻留或自动曝光过暗造成误判。

---

## 4. 快捷栏共享 G 槽主动武器技（与 `runeBlades` 共存规范）

1. **多武器共享固定 G 槽热切换**：
   - 枪械传说枪身专属 G 键主动技（`silentHunter`、`hk416HeavyPierce`）沿用 `runeBlades` 固定 G 槽链路（`ColdSteelQuickBarModel` / `ColdSteelFireballHUD` / `ColdSteelQuickSlot` / `ColdSteelSkillRules`），随当前手持主武器自动显隐与切换图标，切回普通枪身或他枪自动隐藏。
2. **充能型 vs 计时模式型 UI 统一规范**：
   - 充能型（如寂静猎手击杀储层 `0..3`）：右上角沿用消耗品同款 `12px Bold Noto Sans SC` 单数字（`0` 红暗 / `1..3` 绿亮），冷却仅叠单层 `65%` 黑遮罩与倒计时（禁止双重压暗），激活期金框配 2 字状态标签（如 `隐身`）。
   - 模式型（如液压重锤重穿 `15 s` 持续 / `15 s` 冷却）：开启期显示剩余持续倒计时与激活金框，结束后无缝切换冷却倒计时，图标使用 Blender Cycles 合成的 `1254×1254` Cold Steel 拉丝银边框方章。
3. **切生产工具与双端权威同步**：
   - 枪身主动状态判定统一读取 `!Model->ActiveProductionTool() ? Model->ActiveFirearm() : nullptr`（严禁裸用 `Equipped()`），确保切斧/镐等生产工具时立刻安全退出枪身模式并清理本地/远端特效。
   - 多人权威同步与 5 目标穿透 `Trajectory` 校验规则见 [联机开发规则第 40 条](../../ue5-multiplayer-netcode/SKILL.md)。
