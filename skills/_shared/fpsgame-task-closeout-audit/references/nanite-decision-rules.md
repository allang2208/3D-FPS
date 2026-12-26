# FPSGAME UE 5.8 Nanite 与多级 LOD 决策规范

> 适用范围：FPSGAME 中所有新导入或修改的 `StaticMesh`、`SkeletalMesh`、关卡/建筑/地牢模块、道具、武器、装备、植被与特效网格的 Nanite 决策与收尾审计。
> 工程渲染基线：`UE 5.8` · `D3D12 SM6` · `Lumen` · `VSM` · `r.RayTracing=True` · `r.GenerateMeshDistanceFields=True` · `r.Nanite.Foliage=1` · `r.Nanite.Streaming.StreamingPoolSize=640 MiB`（大型主建筑如酒馆外墙已吃掉显著流送页池，小件不可无序浪费 Nanite 页池）。

---

## 1. 核心原则：按资产形态与运行语义决策，严禁机械一刀切

Nanite 在 UE 5.8 中以 **128 三角面簇（Cluster）** 和 **流送页池（Streaming Pool）** 运作，其最大收益来自**中高面数、不透明/遮罩、大范围或高实例密度的静态刚体几何**。反之，对低面数高频移动挂件、半透明/POM/实镜材质或蒙皮布娃娃强开 Nanite，不仅几乎没有簇剔除收益，还会白占 `StreamingPoolSize`、触发材质回退棋盘格或破坏碰撞/渲染效果。

**智能体自主权衡口诀**：
> **先看材质兼容与运行语义（能不能开）→ 再看面数与实例规模（值不值得开）→ 不开 Nanite 必有合规替代（3~4 级 LOD + 剔除距离 + RT/DF 隔离）→ 开了 Nanite 必做回退/材质/碰撞三检。**

---

## 2. 分类决策矩阵

| 资产类别 | 默认策略 | 推荐配置与硬门禁 | 典型案例 / 依据 |
| --- | :---: | --- | --- |
| **A. 大中型静态建筑 / 地牢岩壳 / 地形壳体 / 雕像 / 重面静态场景道具**（`StaticMesh`，不透明或 Masked，`≥ 5,000` 面） | **开启 Nanite** | `enabled=True`、`explicit_tangents=True`、`generate_fallback=ENABLED`；可行走地面/斜坡/墙体设 `fallback_target=PERCENT_TRIANGLES`、`fallback_percent_triangles=1.0` 防碰撞塌陷 | 矿洞岩壳 `SM_CAV_*`、村庄房屋外墙、高模事件道具（详见 [大规模 Nanite 规范](../../../ue5-performance-packaging/references/nanite-rollout-collision-and-commandlet-qa.md)） |
| **B. 静态树木 / Megaplants 乔木树冠 / 密集静态植被** | **开启 Nanite**（按树种/组件形态） | 遵循 `r.Nanite.Foliage=1` 与可砍伐树木标准，保留 Nanite Assembly 树冠装配；**但注意**动态截断倒树后转物理刚体的低面树桩/树干须保留精准简单碰撞 | `SM_CutUpper_*` 保留树冠装配，见 [可砍伐树木标准](../../../ue5-landscape-authoring/references/harvestable-tree-truncation-standard.md) |
| **C. 使用 POM 视差凹凸 / 半透明玻璃 / 水体 / 实时反射镜面 / 特殊自定义 WPO 的静态网格** | **禁止 Nanite（Non-Nanite）** | `enabled=False`；按体量配置 1~3 级合理 LOD；若为大型可行走地面（如全地牢 POM 地面），保留完整网格拓扑不降级行走面 | 矿洞全地牢 `M_CAV_R10_MineFloor`（3.2 cm SM6 POM）、裁缝铺实镜与玻璃柜、提灯玻璃 `SM_MinerLantern`、水体 |
| **D. 角色/怪物/NPC 骨骼体与带 MorphTarget 穿戴件**（`SkeletalMesh`） | **不使用 Nanite** | 走 **3~4 级骨骼 LOD** + **URO** + 非权威端 `OnlyTickPoseWhenRendered`；高精捏脸/穿戴骨骼件按需设 `ESkinCacheUsage::Enabled` | `SK_MinerZombie_Base`（4 LODs）、`SK_SupportBeamBrute`（4 LODs）、`SKM_TS01_Helmet_*`（3 LODs + 12 Morphs） |
| **E. 角色/怪物手持武器、头盔、挂件、物理掉落件**（`Movable`，附着骨骼且常转 Chaos 物理刚体，`≤ 15,000` 面） | **默认 Non-Nanite + 3 级 LOD** | `enabled=False`；补齐 **3 级自动 LOD**（约 `100% / 48–50% / 20–24%`，`auto_compute_lod_screen_size=True`）；保留拟合简单碰撞/凸包；组件侧关 `VisibleInRayTracing`、`AffectDistanceFieldLighting`、`ReceivesDecals`，设 `CullDistance=4500~5000 cm` | `SM_MinerShortHammer`（4.7k）、`SM_MinerPickaxe`（5.1k）、`SM_MinerHelmet`（3.6k）、`SM_SupportBeam_*`（1.1k~2.8k） |
| **F. 玩家 1P/3P 超高模模块化枪械、盾牌、传说配件**（`Movable` / 模块化换装，常 `15k ~ 150k+` 面） | **默认 Non-Nanite + 3~4 级 LOD** | 1P 贴脸需零变形保真且支持单面绕序/POM/动态覆写材质/3P 隐藏阴影降档，走 **3~4 级 LOD**（如 `100%/45%/18%/8%` 或 `100%/55%/25%`）并锁 LOD0 法线切线精度；3P 隐藏态屏蔽 HWRT/DF | 传说 AKM 枪身（4 LODs）、木质小圆盾改造件 `SM_WoodenBuckler_*`（3 LODs，部分带 POM 材质） |
| **G. 中低面静态室内摆件 / 家具 / 装饰小件**（`StaticMesh`，不透明，`1,000 ~ 5,000` 面） | **自主研判（灰区）** | 默认 **3 级自动 LOD + 紧致 `CullDistance`** 即可；仅当**同屏实例极多（如上百件重复）或局部细节极密（`> 5,000` 面）且材质完全不透明**时转 Nanite | 室内桌椅/瓶罐/书架/装饰品 |
| **H. 超低面特效碎屑 / 弹壳 / 粒子代理网格**（`< 500` 面，ISM/Niagara 驱动） | **禁止 Nanite，保持 1 LOD** | `enabled=False`、`1 LOD`、`NoCollision`、组件侧关阴影/RT/DF/Decal、设 `CullDistance` | `SM_SupportBeam_WoodSplinter`（80 面）、`SM_SupportBeam_RockChunk`（80 面） |

---

## 3. 灰区自主判断指引（给智能体的决策空间）

遇到上述表格未穷举或处于边界的资产（例如 `5,000 ~ 15,000` 面的静态道具、可破坏家具、大型可交互装置、建筑附属装饰）时，智能体按以下 4 个问题综合权衡，不做死板阈值机械判决：

1. **是否绝对静态且大面积/多实例复用？**
   - 静态 + 场景复用多 + 不透明 → **偏向 Nanite**。
   - 高频随骨骼移动 / 物理模拟抛飞 / 玩家 1P 贴脸动态装配 → **偏向 3~4 级 LOD**。
2. **材质与渲染特性是否与 Nanite 冲突？**
   - 含 `BLEND_Translucent`、`BLEND_Additive`、SM6 POM、自定义镜面捕获、复杂双面薄片 → **保持 Non-Nanite**。
   - 含运行时 `SetMaterial()` 覆盖材质或关卡 `OverrideMaterials` → 若开 Nanite，**必须把全部潜在覆写主材质的 `used_with_nanite` 一并置 `True` 并保存**，否则宁可暂缓并在报告标注风险。
3. **面数与 Nanite 页池性价比如何？**
   - `< 5,000` 面的独立资产通常只有 8~40 个 Nanite 簇，开 Nanite 省不了多少光栅化反而增加页池常驻与回退网格包体 → **优先 3 级 LOD**。
   - `≥ 15,000` 面的静态不透明模型（尤其 Meshy 50k~200k 扫描/生成件）→ **强烈建议 Nanite + 4 凸包 `CTF_USE_DEFAULT` 碰撞收敛**（严禁保留 100k 复杂三角网格碰撞 `CTF_USE_COMPLEX_AS_SIMPLE`）。
4. **后续重导会不会把优化冲掉？**
   - 无论选择了 Nanite 还是 3~4 级 LOD，若本次由制作/导入脚本生成该资产，**同步修正导入脚本中的对应参数**，防止下次重导退回 `1 LOD` 或丢掉 `Nanite`。

---

## 4. 开启 Nanite 后的四项强制核验（凡新开 Nanite 必查）

1. **材质用量全覆盖**：遍历网格自身 `static_materials` + 代码/关卡/生成器可能写入的覆盖材质，确认每个 `OPAQUE`/`MASKED` 母材质均已设置并保存 `used_with_nanite = True`（防止真 Nanite 或打包下变 `WorldGridMaterial` 棋盘格）。
2. **回退与碰撞完整**：可行走表面设 `fallback_percent_triangles = 1.0`；高模非行走道具将复杂碰撞收敛为紧致简单/凸包碰撞（`CTF_USE_DEFAULT`），杜绝百万面 Chaos 物理碰撞。
3. **法线与显式切线**：带精细法线/硬边倒角的模型保留 `explicit_tangents = True`，避免切线重算引发着色黑缝。
4. **资产与依赖材质已真正落盘保存**：不能只改内存属性或只改脚本；必须确认 `.uasset` 与被自动标脏的材质均已 `save_loaded_asset` 落盘。若需视觉抽检真 Nanite，按 [真 Nanite 无头实拍规范](../../../ue5-performance-packaging/references/nanite-rollout-collision-and-commandlet-qa.md#3-ue-58-无头-d3d12-真-nanite-流式实拍铁律) 使用 `-run=pythonscript -AllowCommandletRendering -d3d12` + `RenderCommandletCamera(28..32)`，避免单帧截图出现根页折纸假象。

## 组合怪物的独立分件及回退面数（2026-12-13）

- 按绘制分件判断。高面、只做刚体变换的不透明底座和晶体可以采用 Nanite。半透明眼部、光幕单独保留普通 LOD；微型实例碎屑无需强开 Nanite。物理交给原有玩法胶囊时，不再加一层高面碰撞。运行时换色或发光用的母材质同样要启用 Nanite 用量。
- 保留已有手工 LOD 时，首次打开 Nanite 后应另起进程读回每一级三角面数。若生成的回退 LOD0 少于手工 LOD1，距离拉远会反向增加面数。提高回退比例或协调手工链，在必须保持接缝的面上保留完整回退首级。重导配方要同步处理。报告分别列出启用前源面数、回退面数和是否有实际 GPU 数据。
- 案例与重导入口见 [矿洞收尾](../../../../Docs/Production/MineCloseout_20261212.md)。

## UE 5.8 Python 无头开启 Nanite 防卡死与手工 LOD 回退倒挂（2026-12-26）

- **禁止双调异步构建**：在 UE 5.8 `-NullRHI` Python 脚本中，严禁对同一 `StaticMesh` 连续执行 `sm.set_editor_property("nanite_settings", ns)` 后紧接 `StaticMeshEditorSubsystem.set_nanite_settings(sm, ns, apply_changes=True)`——二次触发异步网格构建可能导致无头进程死锁挂起；统一仅用 `sm.set_editor_property("nanite_settings", ns)` + `save_loaded_asset` 落盘，再另起独立进程冷重载回读核验。
- **已有手工 LOD1/LOD2 资产必须显式锁 `PERCENT_TRIANGLES=1.0`**：为自带手工 LOD1/LOD2 的高模不透明静态件（如 Meshy 人偶头模 `SM_HM_PTP_GuestHead_*`）开启 Nanite 时，若只写 `fallback_percent_triangles = 1.0` 而漏设 `fallback_target = unreal.NaniteFallbackTarget.PERCENT_TRIANGLES`，UE 5.8 默认 `AUTO` 会把回退 LOD0 压低到小于手工 LOD1，引发远距三角面数反向暴增；必须双字段同时写入并在重导脚本中同步固化。
