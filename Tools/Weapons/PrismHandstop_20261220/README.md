# 棱镜阻手器（`prism_handstop` · PRX-7H）外观升级 · Concept R2（拉长与结构精修版）

## 定位与命名核查
- **槽位与覆盖范围**：全工程唯一阻手器条目 `prism_handstop`，覆盖全部 **16 支武器**（`ue_m4a1 / ue_akm / ue_qbz191 / ue_rsh12 / ue_ash12 / ue_m16a2 / ue_a762 / ue_svd / ue_m249 / ue_pkm_lowpoly / ue_lmg201 / ue_hk416 / ue_super90 / ue_m870 / ue_svch / ue_saiga12k`）。
- **命名核查**：`Content/ColdSteelData/gunsmith.json` 中全部 16 支武器均已使用 `"name": "棱镜阻手器"`（C++ 与 `items.json` 无冲突名称）；另有 6 支武器的 `description` 沿用了复制粘贴的旧枪名（`ue_hk416 / ue_super90 / ue_m870 / ue_saiga12k` 写为 M4、`ue_m249` 写为 201、`ue_svch` 写为 SVD），待进入 Game R3 时按用户确认一并修正。

## R1 → R2 拉长与结构重构对比
| 指标 | 旧版 `SM_PrismHandstop` | Concept R1 | **Concept R2（现行方案）** |
|---|---|---|---|
| 外形尺寸（L × W × H） | `58.81 × 18.94 × 64.98 mm` | `58.80 × 27.46 × 65.20 mm` | **`64.80 × 27.26 × 76.50 mm`** |
| 上夹座+过渡颈高度 | `~18.5 mm` | `20.4 mm`（31%，略显头重） | **`15.8 mm`**（20%，低矮贴轨一体收束） |
| 弧形防滑握体有效长度 | `~46.5 mm` | `44.8 mm` | **`61.9 mm`（+38%，比例对齐参考图与 A762 78.7mm 实装包络）** |
| 穿轨锁栓力学结构 | 无 | 侧螺帽与穿轨栓偏置 | **双不锈钢螺纹穿轨栓与侧螺栓 `Z=-5.0mm` 严格同轴（30.0mm = 3 格皮轨节距）** |
| 背部与前端功能件 | 单体灰模（16,000 tris） | 局部装饰钛脊 + 单侧销 | **贯穿式螺栓固定烟熏钛合金棱镜背脊（5 道 CNC 槽 + 上下双平齐锁销）+ 贴面曲面钛合金掩体防滑鞋头** |
| 零件数 / 三角面 | 1 / 16,000 | 32 / 39,692 | **37 / 46,716** |

## 关键文件位置
- **生产脚本（D 盘）**：`D:/FPS3D/FPSGAME/Tools/Weapons/PrismHandstop_20261220/`
  - `generate_stipple_map.py`：生成 `2048×2048` 16-bit 粗壮有机迷宫激光防滑高度图与凹谷 AO 图（按拉长握体纵横比校准防拉伸）
  - `build_concept.py`：参数化构建 `PRX-7H R2` 37 件高模并内嵌 2K 贴图输出 `PRX7H_concept_R2.blend`
  - `render_concept.py`：Blender 5.1 Cycles AgX 棚拍 12 视角（含与旧版 `legacy_M4_prism.obj` 1:1 同尺对照）
  - `compose_concept.py`：合成 4 张评审总板
- **可编辑概念源（F 盘）**：
  - 现行 R2：`F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/PrismHandstop_20261220/Concept_R2/PRX7H_concept_R2.blend`（已内嵌 2K 贴图）
  - 历史 R1 留档：`F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/PrismHandstop_20261220/Concept_R1/PRX7H_concept.blend`
- **概念评审图（F 盘）**：`F:/FPSGAMEData/ArtReviews/Weapons/PrismHandstop_20261220/Concept_R2/PRX_0{1..4}_*.png`
- **工作与审计文件（D 盘）**：`D:/FPS3D/FPSGAME/Work/PrismHandstop_20261220/`（`Audit/legacy_M4_prism.*`、`Concept_R2/`）
- **引擎状态**：概念评审阶段，未修改任何 UE `.uasset` 或 C++ 源码。
