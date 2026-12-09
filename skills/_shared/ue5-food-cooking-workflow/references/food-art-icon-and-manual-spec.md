# FPSGAME 食物 3D 建模、2×1 背包图标、进食动画与《主厨手记》插画细则

> 本文档为 [ue5-food-cooking-workflow](../SKILL.md) 的美术、渲染与自动化质检参考。

---

## 1. Blender 5.1 菜肴建模与 UE 5.8 材质/LOD 标准

1. **标准器皿外包络（严格对齐厨台与手位）**：
   - **素陶浅盘（炒菜 / 蒸饺 / 煎烤）**：`27.5 × 27.5 × 5.19 cm`，`MinZ = 0.000 cm`，槽位复用 `M_CookingFood_PBR` 或同源陶瓷材质。
   - **粗陶汤碗（汤 / 炖菜）**：`25.2 × 25.2 × 11.8 cm`，`MinZ = 0.000 cm`。
2. **几何与 Nanite/LOD 策略**：
   - 成品菜肴 `SM_Dish_*`、锅内单件 `SM_CookingPiece_*`、食材道具 `SM_Ingredient_*` 与 `SM_EatingSpoon` 均为**可手持/可移动/高频挂载或含 `MSM_Subsurface` 材质的小型道具** → **统一保持 Non-Nanite**（遵循 [nanite-decision-rules.md](../../fpsgame-task-closeout-audit/references/nanite-decision-rules.md) E 类规则）。
   - **强制 3 级自动 LOD**（`auto_compute_lod_screen_size=True`，例：`LOD0 ~18k–24k / LOD1 ~7k–9k / LOD2 ~2.5k–4k`），`open_edges = 0` 水密，`zero_tangents = 0`，1 个紧贴 `KBoxElem` 简单碰撞。
3. **2K PBR、色调标准、`MSM_Subsurface` 与细织物包装规范**：
   - 全项目色相/饱和度/对比度统一遵循 [prop-color-contrast-standard.md](../../../../Docs/Art/prop-color-contrast-standard.md)（源头线性光校准，匹配游戏电影级克制色调，禁止高饱和卡通色）。
   - 贴图统一 `2048×2048`，`NeverStream = False`，`MipGenSettings = TMGS_SHARPEN2`：
     - `_BC`：`TC_DEFAULT`，`sRGB = True`，线性光亮度 `LinLuma_P50 ∈ [0.18, 0.40]`、`sRGB_P98_V ≤ 0.80`。
     - `_N`：`TC_NORMALMAP`，`sRGB = False`，DirectX 绿通道（`flip_green_channel = False`）。
     - `_ORM`：`TC_MASKS`，`sRGB = False`（`R=AO, G=Roughness, B=Metallic`；若为 `MSM_Subsurface` 透光食物，则 `B=厚度/透光遮罩`，零新增贴图槽）。
   - UE 5.8 SM6 材质必须 `0` 编译错误；需要生熟渐变的锅内单件暴露标量参数 `CookFactor`（`0.0` 生态 → `1.0` 熟态）；地编同源高度场菜肴（炒蛋/小炒肉/蔬菜肉汤）使用 `M_CookingDishRelief_PBR` + 2K 高度位移与湿釉遮罩。
   - **细织物食材袋标准（V2 面粉袋 `M_Cook_FlourSack`）**：严禁对粗麻布硬设高反光塑料质感；统一 `Specular = 0.14` + 能量守恒布料 Fresnel 微绒掠射 + UV 分区遮罩 `BlendAngleCorrectedNormals` 叠加 512² 无缝亚麻微纤细节法线（仅增强织物区、隔离面粉/印章/瓷面）。
   - **Blender 精细薄壁防焊毁铁律**：制作 `1.5–2.4 mm` 级薄裙边/捏褶/切片断面（如月牙粉饺褶边）时，**禁止**对整体模型跑粗阈值 `remove_doubles`（`≥ 0.5 mm`），以免焊毁薄壳产生锯齿三角与非流形洞口；按部件独立构建或仅用 `≤ 0.05 mm` 焊接。
4. **参考样板脚本**：
   - 雕塑 + SSS + 2×1 图标样板：`Tools/CookingWorkbench/author_crystal_dumplings.py`
   - 细亚麻袋 + 2×2 图标样板：`Tools/CookingWorkbench/author_flour_sack.py`
   - 2K 高度场菜肴样板：`Tools/CookingWorkbench/author_heightmap_dishes.py`、`author_claypot_and_soup.py`
   - UE 无头导入样板：`Tools/CookingWorkbench/import_crystal_dumplings_ue.py`、`import_flour_sack_ue.py`
   - D3D12 四视角质检样板：`Tools/CookingWorkbench/verify_crystal_dumplings_d3d12.py`、`verify_flour_sack_d3d12.py`

---

## 2. 统一 `2×1` 默认横向俯拍背包图标标准

参考脚本：`Tools/CookingWorkbench/render_dish_icons_2x1_topdown.py`

| 参数项 | 标准值 | 说明 |
| --- | --- | --- |
| 背包占格 | `grid_w = 2, grid_h = 1` | 全部碗碟成菜强制默认横向 2×1 |
| Cycles 渲染分辨率 | `1408 × 640 RGBA` → Lanczos **`704 × 320 RGBA`** | 2× 超采抗锯齿，2.20:1 宽幅匹配 UI 卡片 |
| 色彩管理 | `AgX - Base Contrast` + 透明胶片背景 | 与游戏线性光质感统一 |
| 拍摄俯角与焦距 | 浅盘 `35°` / 汤碗 `41°`，`90 mm` 长焦 | 拉近放大食物主体，避免 80° 垂直小圆点留白 |
| 3D 横向展宽比例 | 浅盘 `(1.36, 1.00, 1.12)` / 汤碗 `(1.42, 1.00, 0.72)` | 原生 3D 横向宽盘构图，严禁 2D 拉伸糊边 |
| 餐具约束 | 图标内**不摆直立勺子** | 防止勺柄抢占横向画面宽度导致菜肴缩水 |
| 填充率门禁 | 有效非透明像素占宽/高 `94%–97%`，零裁边 | 输出至 `Content/ColdSteelData/Icons/CookingWorkbench20261207/<dish_id>.png` |

---

## 3. 1P / 3P 碗碟进食动画规范

| 菜肴类型 | 判别钩子 | 动作配置 | 手部与表现特点 |
| --- | --- | --- | --- |
| **浅盘类**（炒菜、蒸饺、干食装盘） | `IsShallowPlateDish() == true` | `plate_spoon_meal` | 左手端素陶浅盘（`hand_l`）+ 右手金属勺（`hand_r`）两次舀食送口，**免除末尾仰碗喝汤动作** |
| **汤碗类**（蔬菜肉汤、炖菜） | `IsBowlDish() && !IsShallowPlateDish()` | `bowl_spoon_meal` | 左手端粗陶汤碗 + 右手金属勺舀食，末尾衔接仰碗饮汤动作与吞咽音效 |

- **手部解剖与防穿模门禁（V7.0 持笔式三指握勺）**：右手须保持**拇指朝上持笔式微旋后握姿**（`rpalm_euler=[-6.962, 43.571, -27.563]`、`flex1 ≥ -2°` 杜绝食指鹅颈反折），送口勺斗沿嘴唇内倾（`Roll=-10°..-13°`）；左手托盘/托碗须经真实蒙皮 BVH + `+0.35 cm` 手套膨胀审计零穿模（共享真源 `SourceAssets/ThirdPersonBowlSpoon20261209/{fitted_hands_shared,barearms_skin_hull}.json`），1P 支持 `key_rotations` 逐帧指节微动；勺食两口与仰碗饮汤（`BowlDrinkTime=2.62 s`）统一复用玩家喝水吞咽音效 `PlayHydrationAudio`（`S_WaterSwallow_01..03`）。
- 3P 资产脚本：`Tools/CookingWorkbench/fit_bowl_spoon_hands.py`、`author_bowl_spoon_eat_3p.py`、`save_bowl_spoon_eat_ue.py`。
- 1P 渲染隔离：`HeldPotionBottle` / `HeldEatingSpoon` 保持 `bOnlyOwnerSee=true`、`bCastShadow=false`、`SetVisibleInRayTracing(false)`、`bAffectDistanceFieldLighting=false`、`bReceivesDecals=false`、`NoCollision`；3P `ConsumableParts` 同步保持 `NoCollision`、`SetVisibleInRayTracing(false)`、`bAffectDistanceFieldLighting=false`、`bReceivesDecals=false`。

---

## 4. 《主厨手记》魔法书风插画与 D3D12 实拍门禁

1. **插画美学与规格**：
   - 风格：与既有 18 幅插画完全统一的**文艺复兴古籍铁胆棕墨钢笔排线 + 柔和复古水彩晕染**；纯白 `#FFFFFF` 背景、**零文字、零装饰框、完整不裁边**。
   - 成品菜肴主图 `T_CookIllust_<dish_id>.png`：`1024×1024 RGBA`（304 px 展示尺寸无损清晰）。
   - 新增食材图 `T_CookIllust_<item_id>.png`：`512×512 RGBA`。
   - 透明通道提取：复用 `Tools/CookingManual/author_cooking_manual_assets.py` 的 `extract_etching_rgba(..., protect_interior=True)`（四边泛洪区分外部白底与内部浅色高光，保护白面粉/浅瓷盘/半透饺皮不被抠穿），必要时微调棕墨 Gamma 与饱和度以匹配既有菜谱缩略图视觉重量。
2. **UE 5.8 增量无损导入命令**：
   ```powershell
   $env:COOK_ONLY_ETCHINGS = 'T_CookIllust_dish_<key>,T_CookIllust_<ingredient>'
   & 'E:\Program Files (x86)\UE_5.8\Engine\Binaries\Win64\UnrealEditor-Cmd.exe' `
     'D:\FPS3D\FPSGAME\FPSGAME.uproject' -run=pythonscript `
     -script='D:\FPS3D\FPSGAME\Tools\CookingManual\import_cooking_manual_ue.py' `
     -NullRHI -Multiprocess -NoAssetRegistryCacheWrite -NoLiveCoding -unattended -nop4 -nosplash `
     -LocalDataCachePath='F:/FPSGAMEData/Caches/DerivedDataCache' `
     -ZenDataPath='F:/FPSGAMEData/Caches/DerivedDataCache/Zen'
   ```
   - 纹理参数门禁：`TC_EditorIcon`、`TMGS_SHARPEN3`、`TF_Trilinear`、`NeverStream=True`、`sRGB=True`、`TA_CLAMP`。
3. **D3D12 书页全链路实拍命令（硬门禁 `failures=0`）**：
   ```powershell
   $outDir = 'F:/FPSGAMEData/ArtReviews/CookingManual_<DishBatch>'
   & 'E:\Program Files (x86)\UE_5.8\Engine\Binaries\Win64\UnrealEditor-Cmd.exe' `
     'D:\FPS3D\FPSGAME\FPSGAME.uproject' -run=CookingManualFlowAudit `
     -d3d12 -AllowCommandletRendering -RenderOffscreen -NoSound -unattended -nop4 -nosplash `
     -NoLiveCoding -NoAssetRegistryCacheWrite -Multiprocess `
     -LocalDataCachePath='F:/FPSGAMEData/Caches/DerivedDataCache' `
     -ZenDataPath='F:/FPSGAMEData/Caches/DerivedDataCache/Zen' `
     "-DumpDir=$outDir" "-Output=$outDir/report.txt" "-abslog=$outDir/audit.log"
   ```
   - 必查实拍图：`01_toc_composited.png`（总目页）、`02_recipe_*_composited.png` 与 `02_recipe_*_page_rt.png`（确认插画清晰、工序单行无孤字换行、真实属性增益零自造词、巴纳比贴士匹配）。
