# BlueCrystalOreSpider（`蓝晶矿石蜘蛛` / `ABlueCrystalOreSpider`）轻量源目录入口

遵循 [制作目录与功能索引](../../Docs/Production/README.md) 与 [工程存储规则第 4.1 节](../../WORKFLOW.md#41-存储分配与文件操作边界)，大体积概念图、可编辑 Blender 工程、贴图、FBX、生产回执与视觉审查图全部落盘于 **F 盘**，本目录仅留轻量跨盘索引。

## 1. 当前阶段状态

- **阶段**：`V12.2_FlatGroundZeroRoll_FixedPoleIK_20261209`（在 V12.0 零扭转绑骨与权重基础上彻底根治脚掌/手掌侧翻与隐性极向量偏移：① [fix_ore_spider_limbs_v12.py](../../Tools/Monsters/BlueCrystalOreSpider/fix_ore_spider_limbs_v12.py) 找平前手 `Leg_L1/R1` 静息手掌（左右高度差由 `2.00–2.13 cm` 压至 `0.05–0.11 cm`），靴子 `L2/R2/L4/R4` 保持 `0.00 cm` 严平，赤脚 `L3/R3` 保持自然足弓与 `5.44–6.14 cm` 趾厚；② [author_ore_spider_anims.py](../../Tools/Monsters/BlueCrystalOreSpider/author_ore_spider_anims.py) 移除错误剥离 `Foot +Y` 纵轴的 `dq_swing`、引入 `exact_foot_z_for_pitch()` 实时顶点包络贴地，并修复 `Body_Core` `+90°` 骨骼静息朝向导致的 IK 极向量前倾 bug（改用 `body_delta_rot`），使 `Walk / Idle / Throw / Slam / Hit / Stagger / DeathSlam` 全 8 肢达成 **`SoleRoll = 0.00°`**、**`KneeTwist = 0.04°`**、**`MinSoleZ = 0.00 cm`** 且真正呈现 Bilibili `BV1eq4y1t7nY` 高拱倒 V 蛛膝，同时 `DeathShatter` 仰翻踝扭转压至 `2.1°`；③ 全 8 条动画与 LOD0–2 已导入 UE 5.8 并重烘 `SK_BlueCrystalOreSpider_PhysicsAsset`（`IMPORT_RC=0`、`PHYS_RC=0`、`D3D12_RC=0`），通过 16 格 `Z=0` 地面微距与 UE 5.8 D3D12 8 宫格/动图实拍验收）。
- **接入边界**：按用户指示**仅接入 F6 开发者生成面板（`BlueCrystalOreSpider` / 「蓝晶矿石蜘蛛」）与怪物图鉴**供独立试玩，**尚未接入** `QuarryCavern` 矿洞刷怪池。
- **新增钻地爬出动作（2026-12-09）**：基于 V12.2 零扭转零侧翻腿部 IK 系统（[author_ore_spider_emerge.py](../../Tools/Monsters/BlueCrystalOreSpider/author_ore_spider_emerge.py)）新增 60fps `A_OreSpider_Emerge`（`141f / 2.35s`，`max_leg_stretch=0.7112`，严格无缝衔接 `Idle`），并在 [BlueCrystalOreSpider.cpp](../../Source/FPSGAME/Monsters/BlueCrystalOreSpider.cpp) 接入 `BeginUndergroundEmerge` + 复用工头同款 `AForemanSummonSmokeVFX`（坑径 `124 cm`），供魔晶构造体 Boss 二阶段召唤使用。
- **运行态验证**：`runtime_tested=false`（全程后台无头完成，未启交互式 UE/PIE，待用户在 F6 与图鉴中实测）。

## 2. D / F 双盘落盘映射

| 用途 | 路径 / UE 包名 | 盘符归属 |
|---|---|---|
| 背景故事与模型开发计划 | `D:/FPS3D/FPSGAME/Docs/Monsters/BlueCrystalMineMonsters_LoreAndPlan_20261207.md` | D 盘（工程文档） |
| 轻量源索引 | `D:/FPS3D/FPSGAME/SourceAssets/BlueCrystalOreSpider/README.md` | D 盘（轻量入口） |
| 制作与导入脚本 | `D:/FPS3D/FPSGAME/Tools/Monsters/BlueCrystalOreSpider/`（`sculpt_and_bake_crystals_v7.py` · `author_ore_spider_{master,anims,audio}.py` · `import_ore_spider_ue5.py` · `reimport_ore_spider_walk_v9.py` · `bake_ore_spider_physics_ue5.py` · `verify_ore_spider_d3d12_qa.py` · `verify_ore_spider_walk_v9_d3d12.py` · `compose_d3d12_qa_sheet.py`） | D 盘（可复现工具） |
| 原生 C++ 源码 | `D:/FPS3D/FPSGAME/Source/FPSGAME/Monsters/BlueCrystalOreSpider.{h,cpp}` · `BlueCrystalShardProjectile.{h,cpp}` | D 盘（源码真源） |
| 初稿概念三视图与战斗拆解图 | `F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/BlueCrystalOreSpider/Concept/` | F 盘（大体积源） |
| 历史参考拆帧（只读存档） | `F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/BlueCrystalOreSpider/LegacyReference/` | F 盘（参考源） |
| Blender 母版与导出 | `F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/BlueCrystalOreSpider/{BlenderMaster,Textures,Exports,Audio}/` | F 盘（大体积源） |
| 生产批次与导入/烘焙回执 | `F:/FPSGAMEData/ArtProduction/BlueCrystalOreSpider/V1_20261207/`（`assets_import_receipt.json` · `physics_and_refs_receipt.json` · `walk_v9_import_receipt.json`） | F 盘（发布回执） |
| 设计审查与 3D/D3D12 QA 图 | `F:/FPSGAMEData/ArtReviews/BlueCrystalOreSpider/{ConceptV1_20261207,V1_20261207,V3_20261207,V9_WalkMetachronal_20261209}/`（含 `V9_WalkMetachronal_20261209/{GIF_OreSpider_Walk_V9_D3D12.gif,ue5_d3d12_v9_walk_8panel.png,v9_metachronal_walk_qa.png}` 与既有 `V3_20261207/` 审查归档） | F 盘（审查归档） |
| UE 5.8 正式资产包（46 `.uasset`） | `/Game/Monsters/MineZombies/BlueCrystalOreSpider/`（物理：`F:/FPSGAMEData/Content/Monsters/MineZombies/BlueCrystalOreSpider/`，命中 `DefaultGame.ini` 既有 `/Game/Monsters/MineZombies` 常驻 Cook） | F 盘（正式 Content） |
| E 盘原项目只读历史源 | `E:/无尽轮回/长期备份/2026-7-13-1/game-dev/src/entities/enemy-types/ore-spider.js` · `assets/enemies/ore_spider/` · `data/enemy-config.json`（`oreSpider`） | E 盘（历史只读） |

## 3. 只读复用的现有项目母版（零冗余复制）

- **岩石结构母版**：`F:/FPSGAMEData/ArtProduction/SourceAssets/Production/OreVeinUpgrade20261204/OreVeinRocks_V2.blend`（`SM_LS_Rock_00A..03A` 水密雕塑矿岩）与 `/Game/ForestPathStudy/VillageRegion/QuarryCavern/Materials/MI_CAV_RawCaveRock`
- **蓝色晶体几何算法与着色器**：`D:/FPS3D/FPSGAME/Tools/WorldGeneration/QuarryCavern/UniversalEvents/build_exposed_crystal_vein_blender.py`（倒角六棱晶柱 + 4 通道顶点色）与 `/Game/Dungeons/UniversalEvents/MineEvents/Materials/M_DungeonEvent_CrystalVein`（`MI_CrystalVein_Sapphire`，石英 IOR=1.544 两层内部折射视差）
- **矿工僵尸肢体与材质母版**：`F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/MineZombies/BlenderMaster/MinerZombie_Master_V2.blend`（55 骨 / 30 指骨 / 178 cm）及 `/Game/Monsters/MineZombies/Materials/MI_MinerZombie_{Body,Head,Hand}`
