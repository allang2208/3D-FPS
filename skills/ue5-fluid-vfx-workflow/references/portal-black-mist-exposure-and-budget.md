# 洞口纯黑雾幕：抗夜间曝光泛白、入口集中覆盖与低过绘预算规范

沉淀自 `IronMineR10_AditBlackMistRock_20261206`（赤岭铁矿场矿洞入口纯黑烟雾修复与过绘优化），适用于所有半透明纯黑/深暗烟雾、深渊门洞雾幕及暗夜场景无光烟效。

## 1. 根治夜间自动曝光把黑烟拉爆成纯白

- **根因**：`BLEND_TRANSLUCENT + MSM_UNLIT` 黑烟若直接向 `MP_EMISSIVE_COLOR` 输出微小线性值（哪怕 `0.012..0.135`）且保留 `use_translucency_vertex_fog = True`，在夜晚低曝光（`EV -4..-5`，Auto-Exposure 增益 `30×–60×`）及高度雾叠加下会被放大至 `>1.5`，呈现发光纯白烟。
- **硬规则**：
  1. **1:1 曝光逆补偿**：将黑烟自发光 RGB（烟核 `0.000`、褶皱 `0.0022..0.0048` 线性空间）经 `MaterialExpressionEyeAdaptationInverse`（引脚 0 `LightValue`）后再连入 `MP_EMISSIVE_COLOR`，保证正午强光与午夜 `EV -5` 自动曝光下均恒定呈现纯黑（`sRGB ≤ 18`、`white>180 = 0.0%`）。
  2. **彻底禁雾冲淡**：显式关闭 `use_translucency_vertex_fog = False` 与 `apply_cloud_fogging = False`，防止高度雾/体积雾把纯黑半透明面片染白。
  3. **零新增显存**：复用常驻噪声/烟雾灰度贴图（如 `T_VFX_Noise_01` + `T_VFX_Smoke_01`），附加 `DepthFade(26 cm)` 消除地面与门框硬裁切线，开启 `MATUSAGE_INSTANCED_STATIC_MESHES`。

## 2. 入口集中浓密化与半透明过绘预算

- **避免大半径外溢浪费过绘**：洞口雾效严禁把大量宽面片撒向门框外侧山壁与空地。采用 **分层网格紧缩排布**（参考 `AIronMineAditMistVFX`，总实例 `48` 枚、较旧 `78` 枚 `-38.5%`，单面片最大直径 `273 → 192 cm`，综合半透明像素过绘约 **`-70%`**）：
  - **入口核心幕（~54%，如 `26` 枚）**：`6×4` 分层网格 + 正中锚点，紧锁在门洞平面内（`Depth -36..+88 cm`），实测白天正面覆盖率 `≥96%`、无穿透空洞。
  - **门框涡流（~29%，如 `14` 枚）**：紧贴内门柱与横梁内沿（`RadiusY 0.42–0.78×HalfWidth`），不污染外侧石柱与悬崖。
  - **门槛低溢（~17%，如 `8` 枚）**：低位沿轨面短距溢出（`≤1.7 m`），着色器收紧径向透明留白（`smoothstep(0.10, 0.88)`）减少无效透明边缘像素。
- **渲染状态与 4 档自适应 Tick LOD**：
  - 全部关闭 `CastShadow / bCastDynamicShadow / bCastStaticShadow / bAffectDynamicIndirectLighting / bAffectDistanceFieldLighting / bVisibleInRayTracing / bReceivesDecals`（跳过 Lumen 卡片更新与光追/阴影开销）。
  - 4 档距离/视锥 Tick LOD：近距（`<22 m`）`24 Hz`；中距（`22–50 m`）`15 Hz`；视锥外（`!WasRecentlyRendered(0.5f)`）降频至 `4 Hz` 并跳过实例刷新；超距（`>50 m`）硬关闭 `SetVisibility(false)`（零 DrawCall）并降至 `2 Hz`，回到可见瞬间立即补算 1 次朝向防闪烁。
  - 联机边界：`bReplicates = false` 仅客机/房主本地生成，`NM_DedicatedServer` 构造/初始化直接跳过并销毁。

## 3. 参考实现

- `Source/FPSGAME/WorldGeneration/IronMineAditMistVFX.{h,cpp}`
- `Tools/WorldGeneration/ForestVillage/fix_iron_mine_adit_mist_and_rock_r10.py`
