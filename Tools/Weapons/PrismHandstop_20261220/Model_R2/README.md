# 棱镜阻手器（`prism_handstop` · PRX-7H）— Model R2（4K PBR 成品模型与贴图套件）

## 正式制作源与输出（F 盘 `F:\FPSGAMEData\`）
- **3 档 LOD 4K PBR 母版工程**：`F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\PrismHandstop_20261220\Model_R2\PRX7H_Master.blend`
- **高模烘焙源**：`F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\PrismHandstop_20261220\Model_R2\PRX7H_High.blend`（37 件 / 46,324 tris）
- **全 19 变体装配库与 57 份 3 档 FBX**：`PRX7H_Fitted.blend`、`FBX_Fitted/<Key>/SM_PRX7H_<Key>_LOD{0,1,2}.fbx`、`PrismHandstop_manifest.json`
- **10 张 4096×4096 PBR 全流程贴图**：`Textures/T_PRX7H_PrismHandstop_*_4K.png`（`BaseColor`, `NormalGL`, `NormalDX`, `ORM`, `AO`, `Roughness`, `Metallic`, `Height16`, `ShellMask`, `MaterialID`）
- **棚拍与 UV 质检板**：`F:\FPSGAMEData\ArtReviews\Weapons\PrismHandstop_20261220\Model_R2_4K\PRX_R2_00_PBR_Overview.png`、`PRX_R2_01_UV_PBR_Atlas.png`

## 关键技术指标
- **外形尺寸**：`64.80 × 27.20 × 76.50 mm`（低矮一体 7075-T6 八角夹座 + 严格同轴双不锈钢螺纹穿轨栓 + 61.9 mm 拉长弧形握体 + 贯穿烟熏钛棱镜背脊与上下双平齐锁销 + 曲面共形 3 槽钛合金掩体防滑鞋头）。
- **单材质槽 3 档显式 LOD（Non-Nanite）**：主件 `LOD0 = 7,692 / LOD1 = 3,538 / LOD2 = 1,922` tris（较旧版 `16,000` 面 Meshy 减面 `-51.9%` 且细节量跃升数倍），全数绕序 `aligned = 1.0000`。
- **UV 压榨与 4K 烘焙**：有效填充率 **`77.75%`**（`4096×3840` 主区，**`21.77 px/mm`**，294 孤岛零重叠），顶部预留 `256 px`（`y ≥ 3840`）暗色阳极 CNC 带供各枪护木/皮轨适配器零额外 Draw Call 复贴；下握体经解析雅可比切空间直接从 2K 16-bit 高度/凹谷图烘焙 4K 有机迷宫激光防滑法线与糙度。

## 重建顺序（D 盘 `Tools/Weapons/PrismHandstop_20261220/Model_R2/`）
1. `prx_high_low.py`（Blender 5.1）→ 高模与低模 LOD0
2. `prx_uv.py`（Python 3.11）→ `4096×3840` 紧致排版 + `256 px` 适配器带
3. `prx_tangents.py`（Blender 5.1）→ MikkTSpace 切线基
4. `prx_bake.py`（Python 3.11 + `F:/FPSGAMEData/Caches/Authoring/Weapons/RedLaser_20261219/py` embreex）→ 10 张 4K PBR 全量烘焙
5. `prx_master.py`（Blender 5.1）→ 3 档 LOD 母版 `.blend` 与基准 FBX
6. `prx_render_qa.py` + `prx_compose_qa.py` → 6 视图 4K PBR 棚拍板与 UV/贴图总板
