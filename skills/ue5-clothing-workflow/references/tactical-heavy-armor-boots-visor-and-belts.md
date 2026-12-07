# 重装战术五件套、Meshy 重甲法线、瘦身作战靴/塞靴、透明防爆面罩与腰带分衣路由规范

**第一条（FPSGAME）　文件位置与引用路径。** 从当前工程的[制作目录与功能索引](../../../Docs/Production/README.md)和[存储规则第 4.1 节](../../../WORKFLOW.md#41-存储分配与文件操作边界)查找对应功能。先确定制作源、正式资产和输出目录，再创建或引入文件。工程 Content 资产用 `/Game/...` 包名引用，制作脚本从工程根或已配置的制作源根解析相对路径。交付时在同一功能条目登记实际位置、引用及备份状态。

> 沉淀自现代战术套 V2 头盔（`ModernTacticalSet20261113/HelmetV2_20261206`）、全 4 条 3P 腰带防穿模重适配（`BeltOutfitFit20261206`）与暗影重装战术五件套（`HeavyTacticalSet20261207` V1–V6.5）全链路制作与收尾审计。

---

## 1. Meshy 高模重甲减面、UE5 左手系法线与反照率校准

1. **左手系法线朝向强门禁**：
   - Meshy 导出的 GLB/FBX（右手系）在导入 UE 5.8 前，必须在离线脚本校验顶点法线与外向几何参考点积（要求 `mean_dot > 0.90`，如实测 `+0.951..+0.980`），翻转反向面并保持 UV 连续不撕裂，杜绝户外直晒出现“局部漆黑或反向高光块”。
2. **暗色写实反照率防过曝白斑**：
   - 暗影石墨/哑光深色重甲 4K PBR 贴图需校准 BaseColor 均值（如 `sRGB ≈ 47`）并压制异常高反照率噪点，护颈/高领采用外张闭合螺纹结构确保与头盔下缘及胸挂无镂空露缝。
3. **1P/3P 双套绑定与显存纪律**：
   - 重装防弹甲保留独立 `World` 与 `Owner`（1P 低头可见胸腹）双网格及全 24 把武器 1P 衣袖；**严禁对 3P 4K/2K 服装贴图批量设 `NeverStream=True`**（实测 36 张贴图可永久钉死 `164.9 MB` 显存），统一 `NeverStream=False` + `TMGS_SHARPEN2` 保持近景锐度与 `0 MB` 常驻显存。

---

## 2. 透明防爆面罩头盔、12 通道自适应下巴带与 1P 三角洲透明玻璃层

1. **常驻放下透明聚碳酸酯面罩（3P 可见五官）**：
   - 在 `player_body.json` 中对非封闭透明面罩头盔设 `hide_head_mesh: false` 与 `hat_hair_mode: "deep_helmet"`；面罩材质 `M_H1_BlastVisor` 使用 `BLEND_TRANSLUCENT` 菲涅尔透明塑料，保证 3P 清晰透出角色五官且无硬遮挡。
2. **方案 A：12 通道 `MFC_*` 自适应下巴带烘焙**：
   - 针对 `MFC_Face_1..6` 与 `MFC_Sculpt_{CheekFullness,CheekHeight,CheekWidth,ChinLength,ChinShape,JawWidth}` 12 个脸型形变通道离线烘焙下巴带 MorphTarget 并开启材质 `UsedWithMorphTargets=True`，确保所有男女预设与极值捏脸 0 穿模。
3. **1P 零贴图透明防爆玻璃叠加层（`HelmetVisor20261203`）**：
   - 相比全封闭金属窄缝（`M_HelmetVisor_Master`），透明防爆面罩使用纯数学 0 贴图 UI 材质 `M_HelmetVisor_BlastGlass`（`Tools/HelmetVisor/helmet_visor_blast_glass.hlsl`）+ `MI_HelmetVisor_HeavyTactical`：中央约 84% 视野完全通透，仅在边缘呈现微弱防爆玻璃厚度/色散/框边提示，并复用 `UFPSHelmetVisorWidget` 高倍镜 ADS 实时目镜挖空；严格限定 `IsLocallyControlled()` 且 `NM_DedicatedServer` 跳过。

---

## 3. 现实瘦身作战靴、精干塞靴裤与显式作者安全 LOD 门禁

1. **现实作战靴轮廓（Lowa Zephyr / Salomon Monowrap 准则）**：
   - 去除突兀摩托车式横向外箍带与方盒叠加块；对后跟腱凸起做单调 C1 削平（减少 2–4 cm 后凸）并掐出跟腱凹弧与足弓腰线，使 Jason/Kaitlin 靴筒前后径收至约 `13.2–13.9 cm`、横宽 `10.6–11.2 cm`。
   - 削瘦时必须保留内外壁厚度安全偏移，避免内衬与外层 Z-fighting；导出前剔除面积退化细条面。
2. **精干塞靴裤（`_tactical`）与嵌入式硬护膝**：
   - 全部靴类统一映射到塞靴变体：小腿段较基准微收约 5.5%，仅保留单道极薄自然微坠折（`+0.16 cm`）利落接入 7 英寸靴口，严禁堆叠米其林膨大环、脚踝双箍带或重复贴合的立体口袋方盒。
   - 护膝优先做零穿模嵌入式硬壳（如 Crye AirFlex 样式 `H1_FT_KneeShell`），避免浮空大块贴片。
3. **显式安全 LOD 与 `BBOX_GATE <= 0.60 cm`（防 3.8 m 炸面 / 42 cm 尖刺）**：
   - 多缝片裤装与高密薄壁作战靴直接走 UE 自动二次减面易导致边界缝撕裂或顶点飞出（历史实测裤装 LOD2 炸出 3.8 m、靴筒出现 42 cm 尖刺）。
   - 标准做法：建模端按 `separate_sewn_sheets` 0 丢面导出并显式生成保顶点位置 LOD1/LOD2，导入后自动跑 `verify_lod_bboxes(..., max_drift_cm=0.60)` 门禁，超限直接阻断发布。
   - **UE 5.8 Commandlet 避坑**：`-run=pythonscript` 下 `unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)` 返回 `None`；脚本须回退 `unreal.StaticMeshEditorSubsystem()` 直接实例化，才能令 `set_lods` 与 `add_simple_collisions(BOX)` 真实生效（旧 `EditorStaticMeshLibrary` 在 Commandlet 下会静默空操作）。

---

## 4. 3P 独立腰带分衣路由与掉落物/装备大类统一

1. **腰带按上衣/裤装自动贴合（`FPSModularOutfitComponent.cpp`）**：
   - 槽 10 腰带（战术弹匣/箭袋/近战/奥术）按 `shirt_fit_meshes[ShirtId] → pants_fit_meshes[PantsId] → 默认网格` 优先级自动切换预拟合 3-LOD 骨骼网（共 48 套变体覆盖男女双体型与轻重甲），并在选中的 Fit 块支持独立 `quiver_motion` 覆写，保证轻装与重甲胸挂下零穿模、零浮空。
2. **穿戴装备占格与大类槽位 1:1 统一**：
   - 全部 62 件穿戴装备按 `equipSlot` 统一 `type` 与背包占格（`helmet 2×2 头部装备`、`armor 3×3 上身装备`、`pants 2×3 下身装备`、`gloves 2×2 手部装备`、`boots 2×3 鞋靴装备`、`belt 3×2 腰带装备`、`backpack 背包装备`），F6 开发生成器（`ColdSteelDevelopmentTools.cpp`）同步按 `equipSlot` 归为单一子大类，避免上衣/铠甲/轻甲/长袍碎片化拆分。
3. **掉落物静态网格标准**：
   - 地面掉落物为短生命周期 `Movable` 物理体，遵循 [Nanite 决策规范](../../_shared/fpsgame-task-closeout-audit/references/nanite-decision-rules.md) 保持 Non-Nanite（含透明面罩的头盔掉落物更是强制 Non-Nanite），收紧 3 级 LOD（LOD2 压至 `5.5%–10%`）并配 `1 Box` 简单碰撞（`CTF_USE_DEFAULT`）。
