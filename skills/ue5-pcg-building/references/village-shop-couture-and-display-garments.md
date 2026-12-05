# 村庄双态商铺高定室内翻新、1:1 NPC 展衣、镜窗防闪与 Nanite/VSM 规范

**第一条（FPSGAME）　文件位置与引用路径。** 从当前工程的[制作目录与功能索引](../../../Docs/Production/README.md)和[存储规则第 4.1 节](../../../WORKFLOW.md#41-存储分配与文件操作边界)查找对应功能。先确定制作源、正式资产和输出目录，再创建或引入文件。工程 Content 资产用 `/Game/...` 包名引用，制作脚本从工程根或已配置的制作源根解析相对路径。交付时在同一功能条目登记实际位置、引用及备份状态。

> 沉淀自丘陵村庄服装裁缝铺（`Village_08_TailorShop` R1 → R2 v3.1 → R3 `R3_CoutureAtelier` → `PerfOpt20261205_Nanite`）全流程翻新、镜窗排查与 Nanite 性能收尾。

---

## 1. 室内木作/金属/布料写实基线（根治 ISM 木纹塌陷与塑料感）

1. **禁止在 ISM 家具上用 `TransformPosition(WORLD→INSTANCE)` 做木纹三向映射**：UE 5.8 中多实例静态网格的实例空间映射容易导致木纹方向塌陷与发飘塑料感。家具木作/铜件/锻铁/亚麻/蜡烛/陶罐统一对齐烘焙坊 R2 / 药草店 R2 / 魔法商店 R10 同源 **UV0 + 顶点色做旧 PBR**（如 `MI_MagicShop_CabinetWalnut`、`MI_MagicShop_AgedCabinetOak`、`M_MagicShop_AntiqueBronze`、`M_StableR44_Iron`、`M_StableR44_Linen`、`MI_WHR6_Beeswax`、`MI_WHR6_Stoneware`），零额外显存。
2. **织物统一启用 UE 5.8 Substrate `MSM_CLOTH` + ORM 红通道 AO + 高频微织纹法线**：店面布卷、幕帘与陈列织物接入 `11×` 微织纹法线与 `0.45–0.65` 布料绒感，皮革/地毯接入 `8×/16×` 高频微法线，室内石灰膏加深刮抹肌理对比；严格杜绝 `TC_Grayscale`（单通道打包走 ORM `TC_Masks`）。
3. **结构地面与墙面走 v3.1 锁相拼缝 Custom HLSL**：石裙地面、按板锁相橡木地板、双态做旧石墙护墙板沿用 `ue5-facility-photoreal-v31` 锁相拼缝标准，所有不透明结构材质在创建时即开启 `MATUSAGE_NANITE` 与 `used_with_instanced_static_meshes`。

## 2. 橱窗与衣架 1:1 村民 NPC 展衣规范（禁止缩小玩家掉落物凑数）

- **禁止将玩家装备 Pickup 网格强行 `0.46×–0.64×` 缩进橱窗/挂衣架**：缩小装备会导致袖口/腰身比例失真、与店员/玩家身高脱节。
- **标准做法（`Tools/WorldGeneration/VillageTailorShop/author_tailor_npc_garments.py`）**：直接从现有村民 NPC 骨骼网格（吟游诗人、铁匠、烘焙师、裁缝店员等）提取真实服装区段，按 **1:1 真人比例**与自然垂臂/衣架挂垂姿态重烘焙为水密 3-LOD 静态网格，直接复用原 NPC 材质（**`+0 MB` 额外贴图显存**），以衣钩中心或展台底部为统一枢轴，挂衣杆抬高至 `Z=174 cm`、件间保留 `5.5–8.7 cm` 空气净距，零穿墙零重叠。

## 3. 实时试衣镜与交互窗防闪动/防穿模门禁

1. **2F 实时平面试衣镜（`SM_TailorShop_FittingMirror` + `UTavernMirrorReflectionComponent`）**：
   - 镜片凹槽实镜居中（`64×180 cm`）、4 盒可踏台碰撞，组件标 `VillageTailorShop.LiveMirror`（必须是非实例化 `UStaticMeshComponent`）。
   - 全身镜 RT 采用 `224×448` RGBA16f（仅 `0.77 MB`），`≤3 m` 距离 + 朝向 + LOS 门控，12 Hz 更新、离镜 `25 s` 自动 `ReleaseResource()`，禁用 Lumen/DF-AO/SSR/Bloom/Fog/Landscape/Foliage，`NM_DedicatedServer` 零分配。
2. **交互窗零闪动/零共面**：
   - 窗框向墙内埋深 `0.8 cm` 防共面 Z-fighting；`AColdSteelWindow` 沿用烘焙坊 `11.0 cm` 外侧合页枢轴防开合漏光与穿墙；窗玻璃使用单面硬件剔除防止室内外双层闪动；门廊提灯自发光压稳至 `~6.5`（杜绝 `20,000` 级爆白）。

## 4. 商铺零画质损失 Nanite、VSM `Rigid` 与灯光性能收尾

1. **Nanite 安全准入门禁（`apply_tailor_nanite_perf.py`）**：
   - 全部 `lod0_triangles >= 200`、全槽 `BLEND_OPAQUE` 且无 `WPO` 的建筑/雕刻家具/1:1 NPC 展衣均开启 Nanite（并同步在导入脚本固化）。
   - **Cook 零灰格铁律**：启用 Nanite 时必须遍历每个网格槽位引用的**不透明基础材质**（特别是借用其他 NPC 服装目录的共享基础材质），显式设置并保存 `used_with_nanite = True`（改前 SHA-256 备份），否则编辑器内自动补标但打包后易退化为 `WorldGridMaterial`。
   - **强制豁免项**：实时平面反射镜（动态替换 `MID`）及任何含 `BLEND_TRANSLUCENT`/`BLEND_MASKED` 玻璃槽的网格（柜台玻璃柜、橱窗木作、吊灯、双开玻璃门、含玻璃工作台）必须保持非 Nanite 3-LOD。
2. **运行时 VSM / RT / DF / 灯光降耗（`HillsVillageShopSite.cpp`）**：
   - 所有可见静态投影建筑/固定家具（不含摇摆招牌）统一置 `EShadowCacheInvalidationBehavior::Rigid`，避免 VSM 静态缓存误刷新。
   - 封闭室内非实心陈设件（展示盔甲、配件、挂衣、烛焰等，不含实镜与外墙招牌）关闭冗余 `bVisibleInRayTracing` 与 `bAffectDistanceFieldLighting`，外墙/楼板/屋顶/实心家具保留完整阴影与 Lumen DF。
   - 室内灯光全部 `CastShadow=False`（`k=5.5–7.2`、`MaxDraw 2400–2600 cm`），漫反射补光灯（`NoIES` 且 `SourceRadius >= 70 cm`）同步关闭 `bAffectGlobalIllumination` / `bAffectReflection` / `IndirectLightingIntensity=0`。
