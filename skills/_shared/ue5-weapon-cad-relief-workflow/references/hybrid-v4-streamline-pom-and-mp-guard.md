# 子章节三：混合 V4 工艺（CAD 流线轻薄外壳 × v3.2 烘焙 AI 微浮雕 POM）与联机/审片防雷

本参考页沉淀晶牙匕首通用符文 **Hybrid V4 / V4.3**（`CrystalDaggerUniversal_HybridV4_CADxV32`）从概念还原、几何重设计到 UE 5.8 无头导入、双趟 D3D12 实拍与联机隔离的实战铁律。传说级纯 3D 珠宝工艺见 [cad-geometry-and-ao-baking.md](cad-geometry-and-ao-baking.md) 与 [ue5-import-shader-and-wiring.md](ue5-import-shader-and-wiring.md)。

---

## 1. 混合 V4 工艺定位与 V5 分流边界

| 维度 | 混合 V4（`CAD 流线轻薄外壳 × v3.2 AI 微浮雕 POM`） | 传说 V5（纯 3D `CAD 贴面珠宝浮雕`） |
| --- | --- | --- |
| 适用场景 | **通用符文多刃型量产**（细密羽毛、凯尔特金丝银线、玄黑熔岩纹理需靠 AI + POM 还原微刻） | **传说独占符文**（高浮雕爪镶宝石、双阶 CNC 斜棱、星辉粒子） |
| 厚度高度 | 轻薄贴面 **`0.06–0.15 cm`**（含护手底座渐增） | 高浮雕 **`0.18–0.40 cm`**（高脊刃型按实际脊高抬升） |
| 材质槽与贴图 | `3` 槽：`Metal`（顶点色）+ `MI_CrystalRuneV4_*`（SM6 4 贴图微 POM）+ `Emissive` | `3` 槽：全 `VertexColor` 零贴图 SM6 材质 |
| 网格配置 | `Nanite=False` · `NoCollision` · **`4 LODs (100%/38%/14%/5%)`** | `Nanite=False` · `NoCollision` · `3 LODs (100%/45%/18%)` |

---

## 2. 1:1 概念定版、`BladeStreamlineFrame` 与双侧对称 / 尖角闭环铁律

1. **1:1 正交裸刃定版先行**：量产任何多刀身通用符文前，先以 `01_ortho` 同比例导出全部刀身（如 `6` 款裸刃正交拼图），锁定真实护手起点（`z0 = 7.65`）、脊线弯弧与镂空坐标再绘概念图。
2. **多孔/镂空刀身双侧对称轴铁律（`_swift_sym_helpers`）**：
   - 若刀身本身存在非对称切刃与中轴镂空（如 `swift_blade` 三枚镂空中心 `xc=-0.028..+0.018`，而外轮廓中点却向右漂移 `+0.157 cm`），**严禁用外轮廓左右中点做对称基准**。
   - **必须以全部镂空中心连线构建镜像对称轴 `x_sym(z)`**，外侧包络取 `hw_sym(z) = min(x_sym(z) - x_L(z), x_R(z) - x_sym(z))`，孔洞避让按 `hole_safe_dx(z)` 对称外扩，确保实模导出网格左右镜像误差 **`<= 0.02 mm`**（`0.0003–0.0016 cm`）且 `hole_intrusion_verts == 0`（斜接角防触孔需预留 `>= 0.20 cm` 孔环裕度 + `0.148 cm` 面板安全余量）。
3. **顶部尖角闭环铁律（`z_ogive` + 单条连续外框，V4.3）**：
   - 当刀身在前段仍有较大残余宽度（如 `swift_blade` 在 `z=25.6` 仍宽 `2.34 cm`）时，若半翼底板直接截断且左右各自 `taper_tips=True` 并拆分左右外框，会在顶部形成平切断面或 M 形双齿缺口。
   - **正法**：
     1. 将对称锚点延伸至真实刃尖区（如 `27.35 cm`），启用高次幂收尖函数 `hw *= max(0, 1 - t_og^1.45)` 使 `hw(z1) -> 0`；
     2. 左右半翼内侧取消硬钳位 `min(xo - 0.12, xi)`，改用 `min(hw_o, hole_safe_dx)`，让双侧底板在 `(x_sym(z1 - 0.06), z1 - 0.06)` 无缝合拢；
     3. **用单条从左护手 → 顶部尖点 `(x_sym(z1), z1)` → 右护手的连续 `add_bevel_rail_xz` 闭环导轨**完成斜接尖角封闭，中心脊筋收止于 `z1 - 0.28`，杜绝刺尖穿模。
4. **高脊与宽区防穿刺**：宽底板横向至少 `13` 节点采样，护手高厚区施加线性渐消高度补偿 `_base_boost`；人字玄甲/多边形平板（`_add_slim_obsidian_uv_plate`）所有外轮廓长边按 **`<= 0.20 cm` 细分**后再按柱面/脊面投射，且确保多边形相对内环质心呈星形可剖分，杜绝折角刀脊（如 `HeavyBack`、`CrystalStrata`）穿出底面。

---

## 3. v3.2 AI 浮雕烘焙 × UE 5.8 武器微 POM 落地规范

1. **上游图库**：使用同基底多态 AI 纹理 + `ECC` 对齐（对齐残差 `<= 0.5 px`）语义深度图，在 Blender 5.1 Cycles OPTIX 烘焙 4 张图：`BC`（sRGB）、`N`（Tangent）、`ORM`（`R=AO, G=Roughness, B=Metallic, A=EmissiveMask`）、`H`（线性高度）。
2. **UE 5.8 贴图硬参数**（参考 `import_universal_relief_ue5.py`）：
   - `BC`：`TC_BC7`、`sRGB=True`、`TEXTUREGROUP_WEAPON`、`TMGS_SHARPEN2`、`max_texture_size=2048`；
   - `N`：`TC_NORMALMAP`、`sRGB=False`、`TEXTUREGROUP_WEAPON_NORMAL_MAP`、`TMGS_SHARPEN2`、`max_texture_size=2048`；
   - `ORM`：`TC_BC7`、`sRGB=False`、**`compression_no_alpha=False`**（保留 `A` 通道自发光蒙版）、`TEXTUREGROUP_WEAPON_SPECULAR`、`max_texture_size=1024`；
   - `H`：**`TC_DEFAULT` + `TCQ_HIGHEST`**（**严禁 `TC_Grayscale`** 防阶梯条带与 BC4/BC7 误压）、`sRGB=False`、`TEXTUREGROUP_WEAPON_SPECULAR`、`max_texture_size=1024`；
   - **流送规则**：全部 `never_stream = False`（由 `TEXTUREGROUP_WEAPON*` 正常分级流送，避免近景小贴图长期锁定显存）。
3. **SM6 单采微视差材质**：
   - `M_CrystalRuneRelief_Bed` 仅用单个 `TexHSampler`（Shared Clamp/Wrap）配合 `POM_DepthCm = 0.090–0.105 cm`、`1.40×` Mip 抑刺（根除近景微粒噪点）、12 步 + 4 二分、4-Tap 接触阴影、140–280 cm 距离淡出，通过 `MI_CrystalRuneV4_{Wing,Knot,Peaks}` 差异化 `TintRGB / MetallicScale / SheenBoost`。

---

## 4. UE 5.8 无头导入、审片避坑与联机/Nanite 收尾红线

1. **UE 5.8 无头 CLI 参数铁律**：
   - 执行 `-ExecutePythonScript=...` 或 `-run=...Audit` 时，使用 **`-NullRHI -Multiprocess`**（加 `-Multiprocess` 防 Zen/TurnkeySupport 互锁死机；禁用 `-d3d12` 执行 Python 退出前可规避 `SemanticSearch.dll` 析构崩溃）。
   - 执行 `-run=...VisualReview -d3d12 -RenderOffscreen -AllowCommandletRendering` 同样加 **`-Multiprocess`**，且**必须连续跑两趟**：Pass 1 编译全新 SM6 材质入 DDC，Pass 2 在暖 DDC 下抓图彻底消除 UI 工坊 3D 预览白棋盘格。
   - **安全红线**：操作 `.uasset` 或编译前先检测 `UnrealEditor*` 进程，严禁强杀用户交互式编辑器。
2. **联机、专用服与 3P 渲染隔离**（P0 清单）：
   - `UpdateWorldWeaponPresentation()` 刷新 3P 武器显隐时，必须对 `SwordSlot=blade_2` 屏蔽阴影重开（保持 `CastShadow=false`），并在收刀隐藏时同步调用 `AstralEclipseRune::MatchVisibility(Mesh)`，防止 14 枚 `AstralBladeMotesFX` 粒子悬空残留。
   - `Apply()` 与 `FPSPlayerBodyWeaponAssembly` 两侧统一给 `blade_2` 设置 `bVisibleInRayTracing=false`、`bAffectDistanceFieldLighting=false`、`bAffectDynamicIndirectLighting=false`、`ReceivesDecals=false`、`LDMaxDrawDistance=2800.f`；瞬态爆发 VFX 网格同样禁用动态间接光并设 `LDMaxDrawDistance=3500.f`。
   - **Late-Join 幽灵爆破防护**：像 `UAstralCrystalMarkComponent` 依赖 `DetonationRevision` 增量驱动爆炸 VFX 的复制组件，必须同时复制 `LastDetonationServerTime`，客户端仅在 `!(LastDetonationServerTime > 0. && (Clock() - LastDetonationServerTime) > 1.0)` 时触发一次性爆裂粒子，并在 `OnRep_State()` 中先行同步过期版本号以跳过无效资产异步加载；`AColdSteelPlayerState` RPC 内优先用 `GetPlayerController()` 获取所属控制器。
3. **Nanite 与 LOD 收尾决策**：
   - `CommonRunes/Relief3D`（18 件）、`LegendaryAstralEclipse/Relief3D`（6 件）与 `VFX`（6 件）全部保持 **`Nanite = False`**、`NoCollision`（`col = 0`）：通用符文含 SM6 POM 且属骨骼随动 1P/3P 配件（配 `4 LODs`：`100%/38%/14%/5%`）；传说符文含多槽顶点色斜切与近景挂接（配 `3 LODs`：`100%/45%/18%`）；瞬态 VFX 网格单面数 `32–660`（保持 `1 LOD`）。
