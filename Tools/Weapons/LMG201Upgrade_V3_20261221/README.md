# QJB-201 轻机枪（`ue_lmg201`）V3/V4 AAA 全流程 4K PBR 与原厂后托/后握把/40 发弹匣重构（`LMG201Upgrade_V3_20261221`）

## 核心升级亮点（对照 `QJB201_Concept_R1_Overview` & `QJB201_Concept_R1_MacroDetails` + V4 质感与剪影精修）

1. **V4 5 阶 PBR 表面引擎升级（`lmg201_v3_common.py` / `lmg201_v3_baker.py`）**：彻底消除素灰塑料廉价感，建立 5 档材质分层（粗晒纹超哑贴腮/华夫格尼龙 `MAT_NYLON_CHEEK` × 缎哑结构玻纤尼龙 PA66-GF30 `MAT_NYLON_POLY` × 炭黑 EPDM 橡胶 `MAT_EPDM_RUBBER` × 暗磷化锻钢 `MAT_PARKER_STEEL` × 高光硬化精钢 `MAT_MACHINED_STL`）；以 3 阶八度模具电火花（EDM）微颗粒晒纹 + 多尺度手油粗糙度拆层（`0.42–0.72`）+ 凸棱手磨微亮（`-0.135 Rgh`）+ 凹槽积垢 AO 暗缝 + UV 岛 3×3 内蚀防白斑重塑工业真实质感。
2. **Hero 1 · 原厂折叠伸缩后托（`M_LMG201_FactoryStock` · 独立 4K UV Set 1）**：按实枪/概念图 Panel E × VKT-68S 工艺标准精雕重建 2.0–2.6 mm 5 段厚润倒角、3 段锻钢折叠铰链、7 槽防滑释放钮、Torx T20 销钉、亮拉丝精钢上导杆、带刻痕与 8 齿精钢卡齿的下导轨、5 槽前夹箍、深炭粗晒纹超哑贴腮鞍、贴腮下双横向 M-LOK 槽、带真实注塑顶针印的阶梯 I 型斜撑臂、深色 8 齿防滑调长压杆、精钢 8 瓣凹齿 QD 枪带杯、真通孔背带槽与 **10 道高低模同步真 3D 环绕橡胶减震肩垫肋**（`38,074 → 10,408 tris`；UV 利用率 **`81.98%`** / `8.00 px/mm`）。
3. **Hero 2 · 原厂 20 式防滑后握把（`M_LMG201_FactoryRearGrip` · 独立 4K UV Set 2）**：按概念图 Panel F Left 重建雕塑尼龙-66 壳体、高拱 20 式海狸尾、护圈前鸭嘴唇、内凹拇指托位、贴合 `20.47°` 真实握柄走向与渐宽轮廓的 **`R=7.8 mm` 大圆角（圆边）双阶防滑窗 + 4K 像素级解析 `1.30 mm` 45° 截顶金字塔微菱格**（零摩尔纹，壳体 ~25 px/mm）、前 14 槽 + 后 12 锐化防滑掌筋、暗磷化锻钢 4 槽后仓锁扣、钢轴套 + 不锈钢 Torx T15 铰链销与底面 M6 握把螺钉凹框（`100,028 → 7,676 tris`；UV 利用率 **`80.27%`** / `16.87 px/mm`；与 Manny V9 待机右手零穿模贴合）。
4. **Hero 3 · V6 无畸变原厂 40 发曲面弹匣（`M_LMG201_Magazine40` · 独立 4K UV Set 5）**：按原装弹匣实测同心圆弧法向截面重构——修长等宽 `~73 mm` 平行弧身、实机 `A_LMG201_idle` 下与机匣弹匣井 **0.00 mm 零缝插实**、垂直弧面外扩底盖、前缘防滑肋条与 4 扇长条熏黑余弹窗内 **1:1 匹配 `OldBelt_B53` 弹药带的 `57.12 mm` 长款 5.8×42mm 瓶形步枪弹**（`43.12 mm` 锥形黄铜弹壳 + 瓶肩缩颈 + `14.0 mm` 尖头紫铜弹头，`82,712 → 3,496 tris`；UV 利用率 **`71.57%`** / `10.44 px/mm`）。
5. **Hero 4 · V5 对标《三角洲行动》QJB-201 ADS 纤薄机械瞄具（`SM_LMG201_RearSight` / `SM_LMG201_FrontSight` · Set 7 4K）**：彻底推翻旧版肥厚盲孔照门与厚壁准星，严格锁紧实机 `A_LMG201_aim` 视线 `WPN_root Z = 113.62 mm`——后照门改为开放顶部双阶薄护翼（`2.15 mm` 薄壁 + 背侧防反光微横纹）配 `11.4 mm` 宽视野低 U 口（底沿 `Z_local = 20.38 mm`，低于视线 `7.74 mm` 零遮挡）；前准星改为纤细 CNC 立柱配 `1.45 mm` 细壁闭口全圆环护罩（内径 `14.8 mm`）与 `1.04 mm` 细准星柱（顶缘精锁 `Z_local = 48.82 mm` 圆环正心），展开/折叠均零穿模。
6. **Hero 5 · V7 对标《三角洲行动》QJB-201 纯 CNC CAD 护木与穿孔散热罩（`M_LMG201_HandguardBarrel` · Set 4 4K）**：彻底替换 57,578 面旧 Meshy 护木，以纯 CNC 高低模重建（`53,999 → 14,896 tris`，减面 `-76%`，UV 利用率飙升至 **`86.72%`**）：无缝机匣斜接过渡箍 + 30 处真 3D 穿孔三排跑道散热窗上钢罩（透出贯穿重枪管与导气管）+ 双侧 18 道 15° 前倾斜握筋与嵌入式 6 枚 Torx 螺钉护栏 + 标志性双三角 Z 字形减重前鼻罩，严守 `Z=+11.50 mm` 前握把安装面与 Manny V9 左手包络；同步升级 Set 3 机匣与 Set 4 护木丝缎阳极金属拉丝、凸棱边缘高光与手油粗糙度拆层 PBR。
7. **整枪 8 套独立 4K UV + 全流程 10 贴图 PBR（共 80 张 4K PNG 源贴图）**：
   - 8 套 4K UV 集：`BarrelHandguard (86.72%)`、`FactoryStock (81.98%)`、`FactoryRearGrip (80.27%)`、`Magazine40 (71.57%)`、`ClothPouch (71.30%)`、`AuxSightsBipod (62.37% / 11.02 px/mm)`、`LargeDrum (59.85%)`、`Receiver (46.63%)`。
   - 每套均由 Intel Embree 4 光追烘焙输出完整 **10 张 4K 全流程 PBR 贴图**：`BaseColor`、`NormalDX`、`NormalGL`、`Roughness`、`Metallic`、`AO`、`Height16`、`Curvature`、`MaterialID`、`ORM`（UE 5.8 运行时精简导入 `BaseColor + NormalDX + ORM` 共 24 张，全部开启流送 `never_stream=False`）。
8. **100% 现有改造件与动画零漂移兼容**：
   - `SK_LMG201_Cover10` 收敛为 **17 个 C++ 契约槽**（`177,867 verts` / `288,467 tris`、**4 级 SkeletalMesh LOD**），100% 保留 `SK_LMG201_FeedSkeleton`、Manny V9 裸手（0..2）、40 根动态弹链骨（11..16）、盖板锁扣 `LMG201_Cover` 绑定及全部 20 条 AnimSequence 预览；
   - 6 个独立辅件（`FrontSight` `Z_aim=4.882 cm`、`RearSight` `Z_aim=2.812 cm`、`BipodBase`、`BipodLegA/B`、`LargeDrum`）全部生成 **4 级 StaticMesh LOD**；
   - 零 C++ 修改、零重编译，复用已有 `/Game/Weapons/LMG201Upgrade_20261221`（AlwaysCook + `WeaponWetness` 自润湿白名单）。

## 正式目录与恢复路径（D:/F: 双盘规范）

- **UE 5.8 正式资产（`Content/` → `F:/FPSGAMEData/Content/`）**：
  - `/Game/Weapons/LMG201/Cover10/SK_LMG201_Cover10`（17 槽 / 4 LOD）
  - `/Game/Weapons/LMG201/Production20260927/SM_LMG201_{FrontSight,RearSight,BipodBase,BipodLegA,BipodLegB}`（各 4 LOD）
  - `/Game/Weapons/LMG201/Drum46/SM_LMG201_LargeDrum`（4 LOD）
  - `/Game/Weapons/LMG201Upgrade_20261221/{Textures,Materials}`（24 张 4K 运行时贴图 + 11 个原生 `WeaponWetness` SM6 材质）
  - `Content/ColdSteelData/Icons/ue_lmg201.png`（已刷新为 V3 实机图标）
- **F 盘永久制作源（.blend / .fbx / 全 80 张 4K 10 贴图 PBR）**：`F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/LMG201Upgrade_V3_20261221/`
- **F 盘审图与 UV 检验板**：`F:/FPSGAMEData/ArtReviews/Weapons/LMG201Upgrade_V3_20261221/`
  - `UV_00_All_8Sets_4K_ContactSheet.png`（及 `UV_01..08_*.png`）
  - `QA_01_HeroStock_And_HeroGrip_Baked4K_Macro.png`
  - `QA_02_FullWeapon_4K_Profiles_And_FeedStates.png`
  - `QA_03_FullWeapon_4K_Macros_6Panel.png`
  - `QA_04_UE5_D3D12_V3_FeedStates_And_Comparison.png`
  - `QA_05_UE5_D3D12_V3_Gunsmith_ModCompatibility.png`
- **一键回退备份（SHA-256 校验）**：
  - 回退至 R2：`F:/FPSGAMEData/ArtProduction/LMG201Upgrade_V3_20261221/Backup_R2_BeforeV3/restore_r2_lmg201.ps1`
  - 回退至最早 94 槽原版：`F:/FPSGAMEData/ArtProduction/LMG201Upgrade_20261221/Backup_BeforeReplace/restore_legacy_lmg201.ps1`
