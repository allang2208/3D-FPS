# 2K 矢量魔法阵、写实寒冰晶柱与 Niagara 避坑规范（2026-11-27）

**第一条（FPSGAME）　文件落盘与引用路径。** 先查[制作目录与功能索引](../../../Docs/Production/README.md)与[存储规则第 4.1 节](../../../WORKFLOW.md#41-存储分配与文件操作边界)。工程资产引用使用 `/Game/...`，制作脚本从工程根或已配置制作源拼接相对路径；交付时在同一功能条目登记制作源、正式包、发布回执与备份位置。

---

## 1. 2K 4 通道矢量法阵规范（`ArcaneCirclesV3` 范式）

纯极坐标数学（`abs(r-const)` + `pow(cos, N)`）在近景贴脸或大半径贴地时线条粗糙、重复感强，且环形背景雾极易发糊。高精细法阵统一采用 **4K 超采 → Lanczos 2048×2048 4 通道线性 BC7 矢量贴图 + 分带随层辉光**：

- **贴图导入铁律**：
  - `srgb = False`、`compression_settings = TC_BC7`、`address_x/y = TA_CLAMP`（防旋转采样边沿漏色）、`filter = TF_TRILINEAR`、`mip_gen_settings = TMGS_SHARPEN2`、`lod_group = TEXTUREGROUP_EFFECTS`、`max_texture_size = 2048`。
  - **必须开启 `never_stream = True`**：雷枪蓄力（`0.5–1.5 s`）与绝对零度蓄寒（`1.1–1.5 s`）持续时间短，默认流送会导致首帧从低级 mip 渐进加载、前 `0.3–0.6 s` 糊掉；开启 `never_stream = True`（单张 2K BC7 约 `4 MB` 显存）确保第 0 帧满清锐利。
- **4 通道径向分带与零重影辉光**：
  - `R`：外圈星盘刻度、主几何星冠与角饰勋章（顺转）；跨过符文带的几何连弦压细降亮，避免与符文打架。
  - `G`：独立手绘互不重复符文带（`24–32` 枚精雕古符文 + 装饰分隔符，逆转）。
  - `B`：内圈净空边沿微雕花边与瞄准/方位括弧（微旋或呼吸缩放）。
  - `A`：**按径向分带隔离的贴线紧致高斯微辉 + 勋章星点**（清除一切大范围均匀糊雾）。HLSL 仅需 `3` 次 `Texture2DSample`（外/符文/内三组旋转 UV），每层同时读取自身通道与对应径向段的 `.a`，实现正反三层独立旋转时辉光严格随层、**零重影**。
- **严格中心净空与动态表现**：
  - 2K 下采样后对中心净空半径内（如雷枪 `r < 0.565`、绝对零度 `r < 0.485`）二次硬清零，消除 Lanczos 振铃渗漏；HLSL 外沿乘 `step(r, 0.994)` 防旋转裁角。
  - 加入蓄力/进度逐字顺序点亮、双螺旋能量电流脉动、白热核心描边与 `(Time + ColorSeed)` 驱动的蓝/紫/青无重复随机色游走（联机通过复制种子如 `NetSigilColorSeed` 同步，地面点光与发射激波 `MuzzleIrisMID` 同写 `ColorSeed` 避免色相跳变）。
- **3D 全息双层视差实测缩放**：
  - 复用既有网格（如 `SM_ThunderLanceIris`）作纵深副阵前，必须先读 `get_bounds()` 实测单位半径（`SM_ThunderLanceIris` 为 `1.0 cm`，而 `/Engine/BasicShapes/Plane` 半宽 `50 cm`）。按距镜头深度比（`82 / 66 cm`）放大约 `1.07×`（`46.5→52.0 cm`），才能让副阵净空口严格留在主阵瞄准窗之外，同时获得真实 3D 视差。
- **贴地大半径法阵细分**：
  - `FrostSurfaceMesh::BuildConformingDisc` 半径达 `5.2 m` 时，细分需至少 `64×9`（函数内部限幅 `NumAngles ∈ [16, 72]`、`NumRings ∈ [3, 20]`）以消除地形折线感。
- **高空云幕悬挂法阵定位与无头 D3D12 捕获（`BlizzardSpec20261128` 台风眼法阵）**：
  - 高空体积云（如暴风雪 `TyphoonV6` 台风眼云幕）内嵌 `ArcaneV3` 4 通道矢量法阵（`T_BlizzardEyeArcaneV3` / `M_BlizzardEyeSigil`）时，法阵平面必须悬置于云底下方（`CloudHeight - 1.02 * CloudThickness`，半径约 `0.62 R`，`TranslucentSortPriority = 2`），避免被厚云下沿完全遮挡导致第一人称仰视不可见，同时保持高空斜视与风眼同心对齐。
  - 运行 `BlizzardVisualCapture` / `MeteorVisualCapture` 等含 `ReadPixels` 的渲染 Commandlet 时必须传入 `-AllowCommandletRendering -RenderOffScreen -d3d12`；缺少该组参数会回退 NullRHI 并在 `ReadPixels` 崩溃。

入口参考：`Tools/Skills/generate_arcane_circle_textures_v3.py`、`Tools/Skills/author_arcane_circles_v3_20261127.py`、`Tools/Skills/generate_blizzard_eye_arcane_v3.py`、`Tools/Skills/author_blizzard_eye_arcane_v3.py`、`Tools/Skills/build_blizzard_typhoon_v6.py`、`SourceAssets/BlizzardSpec20261128/BlizzardEyeSigil.hlsl`、`SourceAssets/AbsoluteZeroV2_20261126/AbsoluteZeroSigil.hlsl`、`SourceAssets/ThunderLanceRay20261005/Authoring/LanceIris.hlsl`。

---

## 2. UE 5.8 寒冰/粒子 VFX 与 ISM 材质避坑（`AbsoluteZero V4` / `IceWall V5` / `IceSpike V3`）

- **`DepthFade` 引脚名陷阱（方块粒子根因）**：
  - UE 5.8 `MaterialExpressionDepthFade` 的输入引脚名是 **`'Opacity'`**（不是 `'InOpacity'`）；使用错引脚名静默断连后，粒子材质会退化成全幅不透明灰方块。连接引脚优先按 `get_material_expression_input_names(node)[0]` 取名并校验返回值为 `True`。
- **ISM 标志与无锁新建版本**：
  - 任何供 `UInstancedStaticMeshComponent` 使用的冰柱/冰锥/碎冰材质必须显式开启 `MATUSAGE_INSTANCED_STATIC_MESHES`；否则回退默认材质或发灰土褐。
  - 不要直接覆写已被旧蓝图/怪物 CDO（如 `M07MagicAttack`）引用的历史坏材质或旧粒子，保留旧包并新建独立版本资产（`M_IceSpikeHeartV3`、`M_AbsoluteZeroIceDust`、`NS_FrostCrystalsV2`）。
- **写实解理冰晶造型与双层材质**：
  - 雕冰体不要套体素重网格或大面积平滑（会发圆发塑）；使用平面解理切割 + `~4 mm` 微倒角 + `20°–28°` 锐边分离法线 + 底面归零（`Z=0`）与 `-15 cm` 贴坡裙边，烘焙 `R/G/B/A` 曲率/积霜/凹谷/高度顶点色并以 `VertexColorImportOption.REPLACE` 导入，顺手生成 3 级静态网格 LOD（`100% / 50% / 22%`）。
  - 主体冰柱采用「世界空间三向投影不透明深寒冰芯（`IOR=1.31` 折射 + 3 层视差裂纹，避免暮光自发光发粉洗白）+ 略外扩 `1.012–1.032×` 半透光泽外晶壳（`TLM_SURFACE_PER_PIXEL_LIGHTING`，`42 m` 裁剪）」；碎冰爆散用真实 3D 翻滚 `InstancedStaticMesh` 替代 2D 纸片。
- **贴地建网与联机性能边界**：
  - 静止驻场或坍塌结束后的 ISM 停止每帧重传实例缓冲；伴生副刺复用主柱地面射线高度可省 ~60% 首帧射线；`FrostSurfaceMesh` 在 `Caster == nullptr` 时仍走世界射线贴地挡墙，保证远端或晚入场副本正确贴合地形。
  - `NM_DedicatedServer` 拦截纯表现组件（冰墙冷雾、绝对零度蓄寒法阵/点光等）；蓄寒组件按需开关 Tick 并缓存脚下地面射线结果。

入口参考：`Tools/Skills/author_absolute_zero_v3_meshes.py`、`Tools/Skills/author_absolute_zero_v3_assets.py`、`Tools/Skills/author_ice_wall_glacial_v5_meshes.py`、`Tools/Skills/author_ice_wall_v5_and_spike_color_fix_20261127.py`、`Tools/Skills/author_frost_polish_and_lods_20261127.py`。

---

## 3. 写实火焰体积云、热油同源火海与洁净 1P 龙息（2026-11-28）

- **龙息 3D 体积火焰（`VolumeV8R8`）与洁净第一人称**：密度/色温/消光/卷曲采用真随机 3D FBM HLSL（`SourceAssets/DragonBreath20261013/VolumeV8R8_20261128/*.hlsl`），保持 `Strength = 0` 后台非阻塞材质预热契约不变；1P 近镜头喷焰剥离贴脸烟片与大密度遮挡火星，仅保留洁净边缘余烬。
- **陨星天灾级火海与热油同源（`MeteorCataclysmR8/R9`）**：陨星持续火海复用热油火场写实火焰着色与地面燃烧层，避免卡通橙色发光球；离线调整并固化于 `Tools/Skills/author_meteor_cataclysm_r8.py`。
- **火龙卷程序化漏斗与分层音频（`FireTornado20261128`）**：程序化漏斗/热浪双网格（`SM_FireTornadoFunnel / SM_FireTornadoHeatHaze`）配分频分层 48kHz/24-bit 单声道空间音效（`S_FireTornado_{Cast,Loop,End}`），作者入口见 `Tools/Skills/author_fire_tornado_assets.py` 与 `SourceAssets/FireTornado20261128/`。

---

## 4. 终极雷狱 4K SDF 符文、顶口云眼衔接与流式显存规范（`ThunderJudgment V2 R5–R10`，2026-11-30）

- **4K 精确欧氏 SDF 雕刻符文与贴图流式红线**：
  - 碑体雕刻发光符文使用 4K 精确欧氏距离场（`T_TJ_PylonRunes_4K`）配合 HLSL `Texture2DSampleGrad` + 解析 `fwidth()` 抗锯齿，远近视距均无锯齿糊边；**严禁对 SDF 或法线贴图应用 `TMGS_SHARPEN*` 锐化 mip**（会畸变距离场阈值），统一使用 `TMGS_SIMPLE_AVERAGE`。
  - **4K PBR 与大场景 VFX 贴图禁止常驻 `never_stream = True`**：`never_stream = True` 仅限第 0 帧即需满清的短时蓄力 2K 矢量法阵（~4 MB）；天罚神雷 7×4K 大理石/黄金/符文 + 3×2K 地印/漩涡贴图统一 `never_stream = False`（实测离场释放约 `165 MB` 显存，近景仍流式满清 4K），并同步固化在离线导入脚本（`Tools/Skills/author_thunder_judgment_v2_assets.py`）防重导回退。
- **天空漩涡与垂直终结天柱顶口无缝衔接（`NetKind = 2`）**：
  - 垂直天柱顶部**禁止叠加水平虹膜光环**（`RayIrisTail` 会在高空云眼下方形成浮空青环穿帮），也**禁止覆盖大面积泛白 3D 漏斗罩**（会洗白深蓝风暴暗眼层次）。
  - 正确做法：保留 2 层错角纯净白蓝交叉条片（`0°/30°`、`1.0×/0.72×`）并由世界高度 `TopZ/BotZ` 驱动顶部 `4%` 严零圆顶羽化（`M_TJ_VerdictBeam`），配合 `M_TJ_SkyVortex` 深暗旋云封眼 + 落雷瞬间 `r < 0.15` 紧致入口电浆核 + 6 道云眼馈电根弧；所有二次坍缩柱（如永劫磁核二爆）统一走 `SpawnReplicatedJudgmentColumn`，彻底消除平切三角 V 缺口与废弃旧柱槽位。
- **专用服短路与冗余资产清理**：
  - 终极技能组件 `BeginPlay()` 在 `NM_DedicatedServer` 直接置 `bAssetsReady = true; return;`，区域 `InitializeZone()` 仅在 `ShouldRenderCosmetics()` 为真时校验表现资产；复演电弧/天柱通过 `AFPSLightningArc` 复制纯几何参数由客户端自载表现。废弃资产（如移除的烟雾团/漏斗材质）须同步移出 `AssetPaths()`、`PlayerSkillAssets` 并经 AssetRegistry 零引用确认后删除孤立包。

入口参考：`Tools/Skills/author_thunder_judgment_v2_meshes.py`、`generate_thunder_judgment_marble_textures.py`、`generate_thunder_judgment_gold_textures.py`、`author_thunder_judgment_v2_assets.py`、`apply_thunder_judgment_gold_r6.py`、`author_thunder_judgment_verdict_seam_r9.py`、`SourceAssets/ThunderJudgmentPrisonV2_20261129/`。

---

## 5. 魔法阵恒速防甩尾、UE 5.8 Substrate 加法预乘与动态 VFX 组件卫生（2026-12-05）

- **魔法阵着色器恒速防甩尾铁律（严禁 `Time * varying`）**：
  - 全局 `MaterialExpressionTime`（`T`）绝不可直接乘以脉冲、充能、阶段热度或阶梯转速等时变参数（如 `T * (1 + pulse)` 或 `T * SpinSpeed`）；参数突变会产生瞬时相位甩尾角速度 $T \cdot k \cdot \frac{dp}{dt}$，运行数分钟后即可飙至数十至上百圈/秒，造成肉眼明显的突发加速与闪动。
  - 所有地面法阵与高空漩涡（圣辉领域、天罚神雷、暴风雪、雷枪、绝对零度）的角速度必须全部为**严格常数**（推荐庄重区间 `0.09–0.26 rad/s`），脉冲/充能/阶段参数仅驱动亮度、扩散波与色彩；扩散波末段用 `smoothstep(1.0, 0.84, prog)` 替代硬 `step(prog, 0.99)` 防闪灭。全 `Content/Skills/` 材质经 `Tools/Skills/fix_magic_circle_rotation_20261205.py` 无头重烘焙并二进制校验零残留。
- **UE 5.8 Substrate 贴花与加法预乘**：
  - 贴地魔法阵（如 `M_Sanctuary_MagicCircleDecal`、`M_TJ_PrisonSigil` R11）采用 `MD_DEFERRED_DECAL` + `SubstrateConvertToDecal.Coverage` + `ddx/ddy` 世界法线剔除墙面/台阶立面拉丝 + 高度羽化，兼顾斜坡/台阶贴合与零浮空穿模。
  - `r.Substrate = 1` 下 `BLEND_ADDITIVE` 材质**不会**自动用 `MP_OPACITY` 乘 `MP_EMISSIVE_COLOR`；光幕、悬浮外环、冲击波、光柱与粒子均须显式 `Emissive * DepthFade(Opacity)` 后再乘 `EyeAdaptationInverse`。
- **动态网格 VFX 性能与联机预测收口**：
  - 运行时程序化 `UDynamicMeshComponent` 特效必须设 `SetReceivesDecals(false)`、`SetVisibleInRayTracing(false)`、`SetCanEverAffectNavigation(false)`，避免每帧触发贴花投射、光追 BLAS 与导航体更新。
  - 资产预载的 `TStrongObjectPtr` 缓存不得在单次施法结束的 `ClearVisuals()` 里清空（仅在 `EndPlay()` 释放 `RemoveVisualRig`），防重复施法触发同步重加载；移动光环/领域贴地射线按位移或间隔节流（`XY ≥ 8 cm / Z ≥ 4 cm / 0.12 s`）。
  - 客机 `OnRep_State()` 必须识别 `bConfirmedPrediction`（同源预测确认不重播施法音效、不拆建运行中 3D VFX 防闪烁）；任何新增法术组件均须同步接入 `UFPSFireballComponent::InterruptForPriority()` 防止被打断时客机 `PendingCastSkill` 卡死；新增 `/Game/Skills/<Name>` 包目录同步补入 `Config/DefaultGame.ini` `DirectoriesToAlwaysCook`。

入口参考：`Tools/Skills/generate_sanctuary_domain_textures.py`、`Tools/Skills/author_sanctuary_domain_vfx.py`、`Tools/Skills/fix_magic_circle_rotation_20261205.py`、`SourceAssets/SanctuaryDomainVFX_20261205/HLSL/`、`Source/FPSGAME/Skills/FPSSanctuaryDomainComponent.cpp`。
