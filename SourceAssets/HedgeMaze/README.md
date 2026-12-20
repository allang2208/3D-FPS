# HedgeMaze 树篱迷宫 · 制作源跨盘索引

遵循 [WORKFLOW.md 第 4.1 节](../../WORKFLOW.md#41-存储分配与文件操作边界) 与 [制作目录与功能索引](../../Docs/Production/README.md)。

## 逻辑入口与物理目标

- **D 盘逻辑入口**：`D:/FPS3D/FPSGAME/SourceAssets/HedgeMaze/`
- **F 盘制作源物理目录**：`F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/`
  - [V38 风吹积叶](../../Tools/WorldGeneration/HedgeMaze/PlanA38/README.md) · [制作源](F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/PlanA38/) · [V37 配置和回执](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261216-PlanA38/)。随机房间共用 16 个四级网格。NAS 待备份。
  - [V37 T6 门顶](../../Tools/WorldGeneration/HedgeMaze/PlanA37/README.md) · [制作源](F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/PlanA37/) · [前版配置及回执](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261216-PlanA37/)。正式生成器只在 T6 门位应用。NAS 待备份。
  - [T6 黑曜日晷中庭 · PlanA36](../../Tools/WorldGeneration/HedgeMaze/PlanA36/README.md) · [单体与庭院 Blender 文件和 FBX](F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/PlanA36/) · [渲染与入口对照](F:/FPSGAMEData/ArtReviews/HedgeMaze/20261216-PlanA36/index.html) · [文件回执](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261216-PlanA36/delivery.json)。保留原轴线研究版。正式 UE 仍为 V35，NAS 待备份。
  - [V35 近景接入与复拍](../../Tools/WorldGeneration/HedgeMaze/PlanA35/README.md) · [修订模型](F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/PlanA35/Closeup/) · [六组同机位对照](D:/FPS3D/FPSGAME/trash/HedgeGardenWater_20261217/F/ArtReviews/HedgeMaze/20261215-PlanA35/index.html) · [初版 V35 配置及接入记录](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA35/Closeup/)。正式包位于 /Game/Dungeons/HedgeMaze/PlanA35/Closeup/，保留原始 V35 模型。NAS 待备份。
  - [V35 凉亭与灯具](../../Tools/WorldGeneration/HedgeMaze/PlanA35/README.md) · [Blender 工程及 FBX](F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/PlanA35/) · [V34 原件与正式发布回执](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA35/)。原穹顶配新台阶、束柱和八面吊灯，重做火盆和五臂落地烛台。正式包位于 /Game/Dungeons/HedgeMaze/PlanA35/。NAS 待备份。
  - [V34 酒馆与商店室内参照](../../Tools/WorldGeneration/HedgeMaze/PlanA34/README.md) · [室内取样与迷宫分层](D:/FPS3D/FPSGAME/trash/HedgeGardenWater_20261217/F/ArtReviews/HedgeMaze/20261215-PlanA34/index.html) · [V33 备份及发布清单](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA34/)。复用 PlanA33/samples.npz 和原贴图，更新四份迷宫材质及生成器的昼夜灯光，未改室内地图。NAS 待备份。
  - [V33 城镇与庭院材质色阶](../../Tools/WorldGeneration/HedgeMaze/PlanA33/README.md) · [表面样本](F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/PlanA33/) · [材质色样](D:/FPS3D/FPSGAME/trash/HedgeGardenWater_20261217/F/ArtReviews/HedgeMaze/20261215-PlanA33/index.html) · [V32 恢复包与发布回执](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA33/)。全迷宫落叶、骸骨庭院石亭、蜡烛、石棺、壁龛和矮墙统一调色，保留原有网格和贴图。NAS 待备份。
  - [V32 清水石盆与月光骸骨庭院](../../Tools/WorldGeneration/HedgeMaze/PlanA32/README.md) · [源模型和原始 4K 贴图](F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/PlanA32/) · [V31 恢复原件与发布清单](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA32/)。复用 MeshyTheme01 的 Gothic Crypt Ruins 原件及 Clearwater 喷泉水，在 /Game/Dungeons/HedgeMaze/PlanA32/ 导入石亭两版、烛组和石盆。入口地图与生成配置同步接入。NAS 待备份。
  - [V31 三路分流庭院石凳布局](../../Source/FPSGAME/Dungeons/HedgeMazeDungeonGenerator.cpp) · [V30 生成器原件](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA31/Before/Source/FPSGAME/Dungeons/HedgeMazeDungeonGenerator.cpp)。四张原版石凳靠两侧苗圃摆放，已有积叶层按凳脚变换生成。此批只变更运行时布置，不新增模型或关卡包。NAS 待备份。
  - [PlanA30 日光落叶与黄昏草圃](../../Tools/WorldGeneration/HedgeMaze/PlanA30/README.md) · [V29 恢复原件和亮度记录](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA30/) · [同机位对比](D:/FPS3D/FPSGAME/trash/HedgeGardenWater_20261217/F/ArtReviews/HedgeMaze/20261215-PlanA30/index.html)。复用原网格与扫描源，新增 /Game/Dungeons/HedgeMaze/PlanA30/MPC_HM_GardenLight，更新原有三份迷宫专属材质。NAS 待备份。
  - [PlanA29 草圃地被与落叶色阶](F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/PlanA29/) · [制作与校色](../../Tools/WorldGeneration/HedgeMaze/PlanA29/README.md) · [V28 原件与发布回执](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA29/) · [日光和暖光审片](D:/FPS3D/FPSGAME/trash/HedgeGardenWater_20261217/F/ArtReviews/HedgeMaze/20261215-PlanA29/index.html)。Understory.blend、三级 FBX、地被点集和叶层着色采样数据。/Game/Dungeons/HedgeMaze/PlanA29/ 与调整后的 V28 叶材质供固定入口和随机迷宫使用。NAS 待备份。
  - [PlanA28 墙根疏密和叶缘精修](F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/PlanA28/) · [制作与参数](../../Tools/WorldGeneration/HedgeMaze/PlanA28/README.md) · [V27 恢复原件及回执](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA28/)。Autumn28.blend、四档 FBX 和入口点集。/Game/Dungeons/HedgeMaze/PlanA28/ 供固定入口和随机迷宫使用。NAS 待备份。
  - [PlanA27 实体叶丘](F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/PlanA27/) · [制作与发布说明](../../Tools/WorldGeneration/HedgeMaze/PlanA27/README.md) · [V26 原件与发布回执](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA27/) · [黄昏及日光对比](D:/FPS3D/FPSGAME/trash/HedgeGardenWater_20261217/F/ArtReviews/HedgeMaze/20261215-PlanA27/index.html)。Autumn27.blend、分级 FBX、烘焙底层和点集。正式包 /Game/Dungeons/HedgeMaze/PlanA27/，入口及随机迷宫共用。NAS 待备份。
  - [PlanA26 墙根堆叶](F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/PlanA26/) · [模型分级、参数与制作](../../Tools/WorldGeneration/HedgeMaze/PlanA26/README.md) · [V25 原件与保存记录](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA26/)。Autumn26.blend、四级 FBX、入口分区与点集。正式包 /Game/Dungeons/HedgeMaze/PlanA26/ 供固定入口与随机区使用，NAS 待备份。
  - [PlanA25 扩大落叶覆盖](F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/PlanA25/) · [制作与 PCG 参数](../../Tools/WorldGeneration/HedgeMaze/PlanA25/README.md) · [V24 原件及回执](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA25/)。Autumn25.blend、三级 FBX 及固定入口点集。正式包 `/Game/Dungeons/HedgeMaze/PlanA25/Meshes/` 由固定入口和随机迷宫使用，NAS 待备份。
  - [PlanA24 残破庭院、榛灌木和三倍积叶](F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/PlanA24/) · [制作与全种子生成规则](../../Tools/WorldGeneration/HedgeMaze/PlanA24/README.md) · [V23 恢复原件与回执](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA24/)。Autumn24.blend、三级落叶、苗圃网格、根部坐标及 2K 锁相破损高度数据。正式包 `/Game/Dungeons/HedgeMaze/PlanA24/` 由关卡、随机生成器及原 V6 铺地材质使用，NAS 待备份。
  - [PlanA23 庭院枯黄积叶](F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/PlanA23/) · [制作与铺撒参数](../../Tools/WorldGeneration/HedgeMaze/PlanA23/README.md) · [恢复 V22 原件与回执](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA23/)。Autumn.blend、三级 FBX、入口点集、扫描色样、道具底座和泥床高程。正式包 `/Game/Dungeons/HedgeMaze/PlanA23/` 由入口关卡与随机迷宫生成器使用，NAS 待备份。
  - [PlanA22 原版藤拱、连续枝叶与石柱](F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/PlanA22/) · [制作配方](../../Tools/WorldGeneration/HedgeMaze/PlanA22/README.md) · [恢复 V21 的原件与回执](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA22/) · [最终同机位与新增特写](D:/FPS3D/FPSGAME/trash/HedgeGardenWater_20261217/F/ArtReviews/HedgeMaze/20261215-PlanA22-R2/index.html)。`HM22_BotanicalLofts.blend`、`HM22_Masonry.blend`、单叶轮廓与分级 FBX。现役藤拱为 V11 木藤和 V11 覆叶配对。新资产放在 `/Game/Dungeons/HedgeMaze/PlanA22/`，入口与随机区同步接入，NAS 待备份。
  - [PlanA21 盘根攀藤、探出树冠、石板与薄云](F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/PlanA21/) · [制作说明](../../Tools/WorldGeneration/HedgeMaze/PlanA21/README.md) · [V20 旧件及保存回执](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA21/) · [最终同机位对照](D:/FPS3D/FPSGAME/trash/HedgeGardenWater_20261217/F/ArtReviews/HedgeMaze/20261215-PlanA21-R2/index.html)。主源 `HM21_WildGrowth.blend`、五份 FBX、周期密度场和 `kit.json`，沿用旧常春藤、苔石和树皮。新包 `/Game/Dungeons/HedgeMaze/PlanA21/`，另修改四份现有材质和 `L_HedgeMaze_Subject`。NAS 待备份。
  - [PlanA20 第三轮墙面、地缘、月光](F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/PlanA20/) · [制作与恢复](../../Tools/WorldGeneration/HedgeMaze/PlanA20/README.md) · [V19 旧件与本批回执](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA20/) · [19 组同机位和 8 张 4K 夜景](D:/FPS3D/FPSGAME/trash/HedgeGardenWater_20261217/F/ArtReviews/HedgeMaze/20261215-PlanA20-R3/index.html)。`HedgeMaze_V20_GardenModules.blend`、7 件 FBX、叶片坐标与 `kit.json`，沿用 V10 常春藤与 V19 扫描。UE 新建 `/Game/Dungeons/HedgeMaze/PlanA20/`，另存既有 7 份材质及 `L_HedgeMaze_Subject`。NAS 待备份。
  - [PlanA19 庭园基础层](F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/PlanA19/) · [制作配方与恢复说明](../../Tools/WorldGeneration/HedgeMaze/PlanA19/README.md) · [UE 保存回执及修改前版本](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA19/)。新增 Fab 落叶、垂藤、苔岩三组扫描，沿用原黄杨、藤拱与四组石板。正式包 `/Game/Dungeons/HedgeMaze/PlanA19/`，既有 V6 石板、V7 黄杨、V8 灰石与 `/Game/GameMaps/Design/L_HedgeMaze_Subject` 同步保存。恢复基线 V18.1，NAS 待备份。
  - `HiddenPassage/`：树篱迷宫专属随机事件 #1 **「隐藏通道（`hiddenPassage` · V5.3 直线矩形哥特门框与后墙同源砖石材质 + 自然冷板岩通道 + 隐秘前厅 V8 精雕石台与可交互《伪全知之书》事件及结束后补充对话 + T1~T10 完整十档概率体系 + 40.8×38.4m 隐藏首领殿堂 + 铁栅门 + 16.8×14.4m 隐藏秘宝库）」** 全套制作源：
    - `Raw/Meshy_AI_Stone_Sentinel_Wall_20261214_texture_remesh_quad.glb`：用户提供的守卫石门原件归档
    - `SentinelTextures/`：2K 守卫石门 PBR (`T_HM_HP_SentinelPortal_{BC,N,ORM}.png`, `LinLuma_P50=0.0850, ΔR=0.3529`)
    - `DoorRelief/`：V3 二次开发哥特精雕双扇石门 2K PBR 与像素锁定浮雕高度图（`01_Images/` 原图+深度图 ECC `(-0.29,+0.52) px`、`02_Relief/` `512²` OptiX 高模 `HM_HP_SentinelDoor_Relief_Master.blend`、`03_BakedPBR/UE5_Ready/` `T_HM_HP_SentinelDoor_{BC,N,ORM}.png`，含锻铁卷草合页/拉环金属度 `MetMax=0.86` + 哥特尖拱花窗 + 裂纹分瓣玫瑰封印）
    - `WallV32/`：V3 自然风化冷青灰哥特石壁 `v3.2` 4 变体源件（`Weathered / Cracked / MissingBricks〔V3 重制为自然层理剥落+斜切崩角冷板岩，去除僵硬方洞与暖褐污斑，旧版归档 v2_missing_bricks_v1_archived.jpg〕 / DampEroded`，ECC `<=0.25 px`、对比度校准至 `4.25–5.40×` 匹配哨兵门框 `5.31×`、`384²+48` 周期 OptiX 高模 `HM_HP_CryptWall_Relief_Master.blend`、`N_Z_mean=0.963–0.968`、`03_BakedPBR/UE5_Ready/` 2K `T_HM_HP_CryptWall_Height4_RGBA.png` + 4×1K BC/N/ORM）
    - `HorrificEyeball/`：关键道具「恐怖的眼球 (`horrific_eyeball`)」512×512 透明图标校准源（同步落盘 `Content/ColdSteelData/Icons/horrific_eyeball.png`）
    - `FloorV32/`：全地穴通铺与 18 级石阶踏面 `v3.2` 锁相 4×4 哥特石板地面制作源（`01_Images/` 4 变体原图 + 直接语义深度图、`02_Relief/` ECC `<=0.17 px` + Cycles OptiX `384²+48` 周期高模、`03_BakedPBR/UE5_Ready/` 2K `T_HM_HP_CryptFloor_Height4_RGBA.png` + 4×1K BC/N/ORM）
    - `CryptTome/`：V5.2 隐秘前厅翻开哥特古书 2K 定制 PBR 制作源（`01_Images/{tome_pages_raw.jpg,tome_cover_raw.jpg}` 左页全视之眼与迷宫同心圆图谱 / 右页双栏首字镀金手抄本 + 暗牛血炭黑压花皮面、`02_UE5_Ready/` 6 张 2K 流送贴图 `T_HM_HP_CryptTome_{Pages,Cover}_{BC,N,ORM}.png`，羊皮纸 `P50_lin=0.2450, GoldPx=2.48%`、压花皮面 `P50_lin=0.0380`）
    - `Meshes/`：`HM_HiddenPassage_Master.blend`、`HM_HP_PedestalAndTome_Master.blend`、`hidden_passage_meta.json`、`pedestal_and_tome_meta.json`（V5.2 全区域 BVH 审计 `2,660/2,660` 漏光=0、`180/180` 贯通通行阻挡=0）与 14 份 UE5 FBX：
      - `SM_HM_HP_SentinelPortalFrame`（V5.1 直线矩形门框重构 + 后墙同源 `CryptWallV32` 砖石材质：保留 Meshy 两侧哥特尖塔与狮头柱头，100% 横平竖直 5 阶立柱门框 + 重型水平哥特门楣过梁〔`2.60×3.30 m` 净矩形门洞〕+ 正中八角倒角石框 64 段杏仁眼眶 `Z=360 cm` + 4 锻铁扣爪）
      - `SM_HM_HP_SentinelDoor_{L,R}`（V5 纯矩形双开精雕哥特石门，1:1 零裁切零拉伸完整呈现 `T_HM_HP_SentinelDoor` 全部双尖花窗、锻铁卷草合页、中央玫瑰封印与拉环 + BVH AO + 双面雕刻）
      - `SM_HM_HP_SocketedEyeball`（1.98K tris，居中嵌套于 `Z=360 cm` 门楣眼眶石框内）
      - `SM_HM_HP_DescentCorridor`（23.5K tris，C¹ 连续斜拱冷板岩隧道 + 18 级磨损石阶 + 连续斜坡石缘）
      - `SM_HM_HP_Room01_Shell` & `SM_HM_HP_Room01_FloorV32`（14.4×12.0 m 隐秘前厅主体壳体与 `v3.2` 冷板岩地面；原内嵌底座已拆出独立精雕石台）
      - `SM_HM_HP_Room01_Pedestal`（V5.2 独立精雕双阶八角祭坛石台，`1,888` tris / 3-LOD 非 Nanite，100% 复用认可 HedgeMaze V8 材质 `M_HM_V8_GothicStoneV32` 浅暖灰石切边磨损 + 四面内嵌 `M_HM_V8_RuneTabletV32` 哥特玫瑰符文石碑 + `M_HM_V8_ForgedGothicIron` 14° 锻铁书架与包角铁箍，0 新增石材显存，与冷深板岩地面形成明确材质区分）
      - `SM_HM_HP_CryptTome_Open`（V5.2 翻开哥特古书英雄道具，`12,384` tris / 3-LOD 非 Nanite，稳落于石台 14° 铁书架内面朝下阶来向 `-X`，含 2K 左眼图/右正文正向可读内页、鸥翼多层翻翘书页、5 脊压花暗红皮面、做旧黄铜包角与解开书扣、垂落暗红丝绸书签带）
      - `SM_HM_HP_Corridor02`（7.2K tris，12.0×4.4 m 领主前廊，东端 `X=36.2 m` 预留 `AMineCavernPortcullisGate` 隐藏上升槽）
      - `SM_HM_HP_BossArena_Shell` & `SM_HM_HP_BossArena_FloorV32`（40.8×38.4 m = `1,566.7 m²` 匹配迷宫 Boss 房规模，9.6 m 哥特穹顶、屋顶外沿 `Z<=6.75 m` 严控低于 9.6 m 树篱墙，8 根八角列柱分隔 `24.9 m` 宽敞无阻主战场与双侧 4.5 m 战术掩体侧廊）
      - `SM_HM_HP_TreasureVault_Shell` & `SM_HM_HP_TreasureVault_FloorV32`（`X=78.2..83.0 m` 铁栅门喉道 `1:1` 适配 `SM_CAV_MineGate`〔`X=80.6 m`〕+ 16.8×14.4 m 隐藏秘宝库 + 双阶石台与 Boss 宝箱底座）
  - `MeshesV18/`：V18.1 实机五项精修套件（10 份 FBX：`SM_HM_V18_RisingGate_Grille`〔`13.56K` 面，哥特尖拱锻铁矛栅〕、`SM_HM_V18_RisingGate_FloorSlot`〔`1.36K` 面，贴地石缘+锻铁暗槽〕、`SM_HM_V18_GardenSoilBed_A/B/C`〔各 `2.50K` 面，`24×24` 随机高度图 `+2.5..+17.2 cm` 隆起土床〕、`SM_HM_V18_StoneUrn_EmberBed`〔`552` 面，焦木炭火床〕、重导加密收紧修剪面 `SM_HM_V7_HedgeEnd_160x320` / `HedgePanel_320x320_A/B`、以及 `X>4480 cm` 精准下压裁剪版 `SM_HM_CampTerrain_Trimmed.fbx`）+ `hedgemaze-v18-polish-kit.json`
  - `MeshyTheme01/`：V16.1–V16.3 主题房 #1（月光骸骨庭院 `HM_Theme_Ossuary`）Meshy 原始 GLB、`Repaired/` 8 份英雄+掩体变体 FBX，以及 **`MiscProps/`**（V16.3 Blender 5.1 全手工 5 款暗黑哥特杂项 `HM_Theme01_MiscProps_Master.blend` 与 5 份 FBX：`SM_HM_T1_GothicCryptBrazier`〔`4,360` 面〕、`SM_HM_T1_IronCandelabra`〔`2,975` 面〕、`SM_HM_T1_VotiveCandleCluster`〔`1,643` 面〕、`SM_HM_T1_GraveIronFence_280`〔`1,304` 面〕、`SM_HM_T1_GothicGraveCross`〔`1,260` 面〕，全套零新增贴图/显存）
  - `MeshesV13/`：V13 模块化 320 cm 正交迷宫套件（7 份 FBX：`SM_HM_V13_FloorTile_Flagstone_320`、`SM_HM_V13_FloorTile_GardenMud_320`、`SM_HM_V13_WallCore_320x960`、`SM_HM_V13_CornerCore_160x960`、`SM_HM_V13_PortalCheek_68x960`、`SM_HM_V13_PortalCheekClad_68x320`、`SM_HM_V13_Curb_320`）+ `hedgemaze-v13-modular-kit.json`
  - `MeshesV12/`：V12.1 回廊精雕装饰套件与真 3D 暗绿灌木（5 份 FBX：`SM_HM_V12_GothicCloisterFont`〔`2,704` 面、3 槽含静水池面〕、`SM_HM_V12_GothicWeatheredStele`〔`668` 面、双面 `v3.2` 铭文〕、`SM_HM_V12_GardenShrub_Low/Mid/Wild`〔`17.9K/28.5K/39.4K` 面，纯 Quixel Boxwood+城堡常春藤〕）+ `hedgemaze-v12-props.json`
  - `V11_ConceptVineArch/`：V11.1 Quixel 气根纤维 `Banyan_Bark_tfhjaeju` 2K 二次校准贴图（`Textures/T_HM_V11_VineBark_{BC,N,ORM}.png`：`sRGB=[71.7,66.9,60.6]`、DirectX 法线梯度验证 `corr_x=+0.6414 / corr_y_dx=+0.6344`、哑光粗糙度 `[0.856,0.955]`）
  - `MeshesV11/`：V11.1 贴合概念图均布环面编织藤拱与分级垂挂藤帘（2 份 FBX：`SM_HM_V11_BotanicalVineArch`〔`103.1K` 面，10 对向主藤 + 12 外围束缚副藤 + 12 细展地根 + 12 墙内衔接藤 + 47 环面分枝 + 18 垂枝，1:1 整数无缝 UV，`clipped=0`〕、`SM_HM_V11_BotanicalVineArch_Ivy`〔`92.6K` 面，199 均布叶团 + 192 外长内短垂挂藤帘〕）+ `hedgemaze-v11-props.json`
  - `V10_DenseVineAndCampWood/`：V10.2 Quixel 暗黑欧洲城堡款 `English_Ivy_xfcnebhqx` 2K 二次校准贴图（`Textures/T_HM_V10_HangingIvy_{BO,N,ORT}.png`：`sRGB=[23.8,38.6,20.5]`、柔哑 `Rgh=[0.767,0.882]`）
  - `MeshesV10/`：V10.2 密植粗根编织藤拱与双槽城镇木质帐篷（4 份 FBX：`SM_HM_V10_BotanicalVineArch`〔`45.1K` 面，12 粗根主藤 + 8 翼状地根 + 6 螺旋副藤 + 174 空间定植分枝 + 24 垂藤，`clipped=0`〕、`SM_HM_V10_BotanicalVineArch_Ivy`〔`87.1K` 面，161 叶团 + 209 条垂挂藤帘〕、`SM_HM_V10_Tent_Workshop`、`SM_HM_V10_Tent_Quartermaster`〔6 槽拆分地板/木梁〕）+ `hedgemaze-v10-props.json`
  - `V9_Refinement/`：V9.1 哥特石碑尖拱专属 `v3.2` 浮雕烘焙源（`TympanumV32/`：ECC `(-0.16, 0.46) px`、OptiX `512²` 高模 `V9_Tympanum_Relief_Master.blend`、2K `T_HM_V9_Tympanum_{BC,N,ORM,Height_RGBA}`）与 2K Quixel `Yew_Bark` 压冷老藤皮 PBR（`T_HM_V9_GnarledVineBark_{BC,N,ORM}`）
  - `MeshesV9/`：V9.1 精修英雄网格（3 份 FBX：`SM_HM_V9_RuneWallMonument`〔径向拱石 UV + 3 槽 `v3.2` 尖拱浮雕〕、`SM_HM_V9_BotanicalVineArch`〔Thomas Luft + Space Colonization + Murray 收尖 + 2K 树皮 3D 微置换，`clipped=0`〕、`SM_HM_V9_BotanicalVineArch_Ivy`〔151 簇 3D Quixel 常春藤〕）+ `hedgemaze-v9-props.json`
  - `V8_GothicStone_V32/`：V8 `v3.2` 哥特浮雕石雕全套制作源（AI 正射原图 + ECC 亚像素对齐语义深度图 `<=0.36 px` + Blender Cycles OptiX `384²+48` 周期灰石与 `512²` 英雄玫瑰/尖拱深雕高模 `V8_GothicStone_Relief_Master.blend`/`.obj` + `03_BakedPBR/UE5_Ready/` 13 张 UE5 贴图含 2K RGBA 单采样 `T_HM_V8_GothicStone_Height4_RGBA.png`）
  - `MeshesV8/`：V8.3 高精哥特石雕与锻铁套件（9 份 FBX：`SM_HM_V8_GothicGatePillar`、`SM_HM_V8_LianaArchway`〔BVH `clipped=0`〕、`SM_HM_V8_LianaArchway_Ivy`、`SM_HM_V8_RuneWallMonument`、`SM_HM_V8_GothicLanternBracket`、`SM_HM_V8_GothicPilaster_960`、`SM_HM_V8_StoneUrnPedestal`、`SM_HM_V8_GothicStoneBench`、`SM_HM_V8_StoneObeliskMarker`）+ `hedgemaze-v8-props.json`
  - `FabV7/`：V7 新采 8 套免费 Quixel Megascans 实景扫描藤蔓、盘根、枯枝、真 3D 常春藤与紫杉树皮源件（`fab-v7-manifest.json`：`liana_stem_long`、`root_broadleaf_ground`、`root_american_med01/02`、`root_dead_tree`、`dead_branches`、`english_ivy_rkeit`、`surf_yew_bark`）
  - `PreparedTexturesV7/`：12 套暗黑哥特校准 2K PBR 贴图包（36 张 PNG：`BO/N/ORT` 叶片、`BC/N/ORM` 藤皮盘根，`v7_textures_index.json`）
  - `MeshesV7/`：V7.5 真 3D 树篱与扫描藤蔓套件（27 份 FBX：10 套 `-13 cm` 内缩暗影叶底内胆 `SM_HM_V7_Core_*`；5 套纯 3D 黄杨木微簇双层均匀密铺覆层 `SM_HM_V7_HedgePanel_320x320_A/B`、`HedgeEnd_160x320`、`HedgeTop_320`、`HedgeSoffit_320`；BVH 零穿模扫描老藤拱 `SM_HM_V7_LianaArchway`〔`95,495` 顶 `clipped=0`〕+ 雕塑常春藤 `SM_HM_V7_LianaArchway_Ivy`；10 套扫描墙根/枯枝/攀墙真 3D 常春藤）
  - `hedgemaze-v7-overlay.json`：确定性 V7.5 覆盖层布景清单（746 块真 3D 灌木覆层实例、3 处扫描门拱老藤+常春藤、31 处扫描墙根/Normandy 攀藤/真 3D 常春藤）
  - `V6_AIRelief/`：V6 `v3.2` 锁相 4 变体 AI 浮雕哥特石板全套源件（原图 + ECC 亚像素对齐语义深度图 + Blender Cycles OptiX `384×384+48` 周期高模 `.blend`/`.obj` + `UE5_Ready/` 2K DirectX 法线 / Cycles AO / 单采样 4 通道高度图 `T_HM_Flagstone_Height4_RGBA.png`）
  - `MeshesV6/`：V6.3 建筑与哥特道具套件（48 份 FBX，保留供门柱、石板、锻铁尖拱铁栅、路沿、壁柱、碑石、铁灯、石凳、石瓮、方尖碑使用）
  - `hedgemaze-room-standard.json`：树篱迷宫全矩形 90° 房间与 V7.5 三层真 3D 树篱/扫描藤蔓正式建筑标准
  - `T_HM_CampHeightmap_V5_16bit.png`：连续 `18 cm` 精度地形高度图（`401×268`，营地松软起伏泥地与走廊/T1 下沉园圃）
  - `hedgemaze-v6-plan.json`：V6.3 基础地形/灯具/道具/门柱计划（由 `hedgemaze-v7-overlay.json` 原地升级墙体与藤蔓）
  - `MeshesV5/` + `hedgemaze-v5-plan.json` / `MeshesV4/` + `hedgemaze-camp-v4-plan.json`：V5.2 / V4.1 历史版本保留追溯
  - `FabV3/` + `PreparedTexturesV3/` + `sprig-uv-boxes.json`：V3 校准源（其中 `T_HMV3_hedge_fig_dark_BC/N` 复用于 V7.5 暗影叶底内胆）
  - `Fab/` + `PreparedTextures/`：V1/V2 泥地/腐叶地面/Quixel `plant_boxwood`（`VarD/E/H_LOD2` 纯 3D 叶片微簇源）/`plant_english_ivy`/`plant_dead_shrubs`/`root_nordic_ledge` 与帐篷源
- **F 盘批次输出与回执**：
  - **V18.1 五项精修回执与 D3D12 9 机位实拍**：`Work/HedgeMazeCamp/{v18_ue_import_receipt.json,v18_d3d12_audit.json}` · `F:/FPSGAMEData/ArtReviews/HedgeMaze/20261215-V18_Polish/`
  - **专属事件 #1「隐藏通道 (`hiddenPassage` + `pseudoOmniscienceBook` · V6.1 实体石拱、贴合围墙、BOSS 战/宝箱与 `08 树篱迷宫` Excel)」回执与归档**：`F:/FPSGAMEData/ArtProduction/HedgeMaze/20261214-HiddenPassage/{ue5_hidden_passage_import_receipt.json,ExcelBackups/,Before_EventModel_20261215.xlsx}` · 历史审片图与日志已按 SHA-256 归档至 `trash/HedgeMazeHiddenPassageAndRootseerCloseout20261216/`（见 `Docs/Publication/HedgeMazeHiddenPassageAndRootseerCloseout20261216/README.md`）
  - **V16.3 门口高墙修复 + 地图/追踪重构 + 主题房 #1 杂项升级回执与 D3D12 实拍**：`F:/FPSGAMEData/ArtProduction/HedgeMaze/20261214-Theme01_Ossuary/theme01_misc_props_import_receipt.json` · `F:/FPSGAMEData/ArtProduction/HedgeMaze/20261214-V163_DoorwayMapProps/v163_full_qa_audit.json` · `F:/FPSGAMEData/ArtReviews/HedgeMaze/{20261214-Theme01_MiscProps,20261214-V163_DoorwayMapProps}/`
  - **V16.1 主题房 #1（月光骸骨庭院 + 掩体墙 5 变体随机化）回执与 D3D12 实拍**：`F:/FPSGAMEData/ArtProduction/HedgeMaze/20261214-Theme01_Ossuary/{theme01_ue_import_receipt.json,theme01_d3d12_audit.json,theme01_parapet_variants_import_receipt.json,theme01_parapet_variants_d3d12_audit.json}` · `F:/FPSGAMEData/ArtReviews/HedgeMaze/{20261214-Theme01_OssuaryInGame,20261214-Theme01_ParapetVariants,20261214-Theme01_ParapetVariantsInGame,20261214-Theme01_OssuaryDesign,20261214-Theme01_MeshyMultiView,20261214-Theme01_MeshyRepaired}/`
  - **V15 弹性均分走廊 + 重制 Boss 战庭/主神喷泉回执与 100 种子/门禁审计**：`F:/FPSGAMEData/ArtProduction/HedgeMaze/20261214-GeneratorV13/{v13_100seed_verification.json,v14_gate_audit.json,v13_seed73109_manifest.json,v13_seed73109_geometry_audit.json,v13_hism_material_audit.json,v13_wire_receipt.json,v13_photometric_report.json}`
  - **V15 2D 拓扑/门禁/主神喷泉蓝图与 D3D12 9 机位审片目录**：`F:/FPSGAMEData/ArtReviews/HedgeMaze/20261214-GeneratorV13/`
  - **V12.1 正式回执**：`F:/FPSGAMEData/ArtProduction/HedgeMaze/20261214-PropsV12/ue_import_and_map_v12_receipt.json`
  - **V12.1 UE 5.8 实况法医审计报告**：`F:/FPSGAMEData/ArtProduction/HedgeMaze/20261214-PropsV12/v12_ue5_forensic_audit.json`
  - **V12.1 D3D12 审片目录（6 机位回廊花坛、石盆/界碑、灌木与复用矿洞碎石）**：`F:/FPSGAMEData/ArtReviews/HedgeMaze/20261214-PropsV12/`
  - **V11.1 / V10.2 / V9.1 / V8.3 / V7.5 / V6.3 / V5.2 / V4.1 历史回执与审片**：`F:/FPSGAMEData/ArtProduction/HedgeMaze/{20261214-PropsV11,20261214-PropsV10,20261214-PropsV9,20261214-PropsV8,20261213-CampAndT1_V7,20261213-CampAndT1_V6,20261213-CampAndT1_V5,20261213-CampV4}/` · `F:/FPSGAMEData/ArtReviews/HedgeMaze/{20261214-PropsV11,20261214-PropsV10,20261214-PropsV9,20261214-PropsV8,20261213-CampAndT1_V7,20261213-CampAndT1_V6,20261213-CampAndT1_V5,20261213-CampV4}/`
- **正式 UE 资产根（`/Game/...`，物理落盘 `F:/FPSGAMEData/Content`）**：
  - 资产目录：`/Game/Dungeons/HedgeMaze/{HiddenPassage/{Textures,Materials,Meshes},Textures,Textures/V6_AIRelief,Textures/V7_FoliageAndVines,Textures/V8_GothicStone,Textures/V9_Refinement,Textures/V10_HangingIvy,Textures/V11_NaturalBark,Textures/Theme01_Ossuary,Materials,MeshesV6,MeshesV7,MeshesV8,MeshesV9,MeshesV10,MeshesV11,MeshesV12,MeshesV13,MeshesV18,MeshesTheme01}`
  - 隐藏通道专属资产（`/Game/Dungeons/HedgeMaze/HiddenPassage/`，V5.2）：39 张 SM6 流送贴图（0 `NeverStream`/0 `VT`/0 `TC_Grayscale`，含 6 张 2K 古书 PBR）、10 套本地 SM6 零报错材质（含 `M_HM_HP_CryptTome_{Pages,Cover,Metal,Ribbon}`）+ 3 套零显存复用认可 V8 材质（`M_HM_V8_GothicStoneV32` / `M_HM_V8_RuneTabletV32` / `M_HM_V8_ForgedGothicIron`）、14 份 Chaos `KBoxElem` 网格（Category A Nanite×6：`SM_HM_HP_SentinelPortalFrame`〔`0.35`, `Col=4`〕/`DescentCorridor`〔`0.40`, `Col=8`〕/`Room01_Shell`〔`0.45`, `Col=9`〕/`Corridor02`〔`0.45`, `Col=7`〕/`BossArena_Shell`〔`0.45`, `Col=17`〕/`TreasureVault_Shell`〔`0.45`, `Col=13`〕；Category E/非 Nanite 3-LOD×5：`SentinelDoor_{L,R}`〔`16.4K/8.2K/3.6K`, `Col=1`〕/`SocketedEyeball`/`Room01_Pedestal`〔`1.89K/944/416`, `Col=3`, V8 POM〕/`CryptTome_Open`〔`12.4K/6.2K/2.7K`, `Col=0`, 仅客户端 HISM〕；Category C POM 非 Nanite×3：`Room01_FloorV32`〔`Col=2`〕/`BossArena_FloorV32`〔`Col=1`〕/`TreasureVault_FloorV32`〔`Col=2`〕）；并复用认可铁栅门 `AMineCavernPortcullisGate`（`SM_CAV_MineGate_{Frame,LeafLower,LeafMid,LeafUpper}`，1:1 原比例实装于 Boss 入口与 Boss→秘宝库喉道）
  - 核心材质：V16 `M_HM_T1_OssuaryMeshyMaster` + `MI_HM_T1_{OssuaryPavilion,OssuarySarcophagus,OssuaryGateWall}`（Category A Nanite+ISM，2K/1K 非 VT 暗青哥特石灰岩+像素级幽青灯芯自发光）；V15 `M_HM_V15_GothicFountainStone`（世界法线三向无缝暗青哥特石灰岩 + 湿润高光对比 + 苔藓水渍）、`M_HM_V15_GothicFountainFoam`（物理受光零自发光月影盆沫）、`MI_HM_V15_GothicFountainWater`（深幽月影池水）；V12.1 `M_HM_V12_StillDarkWater`；V11.1 `M_HM_V11_NaturalVineBark`（2K 榕树气根皮 + 4K 黑桤木微距细节与顶面苔藓地衣）；V10.2 `M_HM_V10_GothicHangingIvy`（`MSM_TWO_SIDED_FOLIAGE` 非塑料垂挂常春藤）；V9.1 `M_HM_V9_TympanumReliefV32`；V8.3 `M_HM_V8_GothicStoneV32`、`M_HM_V8_RuneTabletV32`、`M_HM_V8_PillarLancetV32`、`M_HM_V8_ForgedGothicIron`、`M_HM_V8_LanternDead`；V7.5 `M_HM_V7_HedgeWoodyCore`、`M_HM_V7_BoxwoodMantle`、`M_HM_V7_EnglishIvyA/B`、`M_HM_V7_LianaBark`、`M_HM_V7_Root*Bark`；V6.3 `M_HM_V6_FlagstoneRelief`、`M_HM_V6_DarkBrackenFern`、`MI_HM_V6_LanternMistCone`
  - 复用矿洞与城镇店铺资产：`/Game/ForestPathStudy/VillageRegion/QuarryCavern/{TransitionRooms/Meshes/SM_CAV_NaturalRubbleScatter_{A,B,C},MinePCG/Meshes/SM_MPCG_AngularRubbleCluster,TreasureVault/Meshes/SM_CAV_TreasureVault_DebrisChunk_01..03,R8_CampGrotto/Meshes/SM_CAV_R8_BoulderWet_{A,B}}`、`/Game/WorldGeneration/VillageTavern/PolishV2/Materials/{M_TavernV2_FloorOak,MI_TavernV2_DarkJoinery,MI_TavernV2_WeatheredOak}`、`M_VillageR2_Oak`、`M_GunshopR3_CratePine`、`/Game/UnrealNormandy/Textures/T_LS_BlackAlderBark_00A_{BaseColor,Normal}`、`/Game/UnrealNormandy/StaticMeshes/SM_Props_Lantern_02A` + `MI_StaffLampWick` + `SM_ChapelShrineRockPedestal`
  - 主体预览地图：`/Game/GameMaps/Design/L_HedgeMaze_Subject`
- **V16 / V15 / V13 / V12.1 / V11.1 / V10.2 / V9.1 / V8.3 / V7.5 / V6.3 脚本（D 盘）**：
  - V18.1 精修：`Tools/WorldGeneration/HedgeMaze/{build_hedgemaze_v18_polish_blender.py,trim_camp_terrain_v18_blender.py,import_and_author_hedgemaze_v18_polish.py}` · `Work/HedgeMazeCamp/diag_hedgemaze_v18_polish_d3d12.py`
  - 隐藏通道（V6.1 实体石拱 + 贴合树篱围墙 + 《伪全知之书》事件与 `08 树篱迷宫` Excel 同步）：`Tools/WorldGeneration/HedgeMaze/HiddenPassage/{extract_sentinel_wall_textures.py,process_hidden_passage_floor_v32.py,bake_hidden_passage_floor_v32_blender.py,process_hidden_passage_wall_and_door_v32.py,bake_hidden_passage_wall_and_door_blender.py,process_crypt_tome_textures.py,build_room01_pedestal_and_tome_blender.py,build_hedge_surround_wall_blender.py,build_hidden_passage_architecture_blender.py,import_hidden_passage_ue5.py,update_event_model_t1_t10_xlsx.py,add_hedgemaze_sheet_to_excel.py}` · `Content/ColdSteelData/{items.json,hedgemaze_catalog.json}` · `Config/DefaultGame.ini`
  - V16.3 Theme01 & 门肩/地图/追踪：`Tools/WorldGeneration/HedgeMaze/{import_hedgemaze_theme01_ossuary.py,import_hedgemaze_theme01_parapet_variants.py,import_hedgemaze_theme01_misc_props.py}` · `Work/HedgeMazeCamp/{build_theme01_misc_props_blender.py,diag_hedgemaze_v163_full_qa_d3d12.py,build_theme01_parapet_variants.py,diag_hedgemaze_theme01_parapet_variants_d3d12.py,repair_meshy_theme01_assets.py,process_meshy_pack2_assets.py,add_theme01_ubx_collisions.py,diag_hedgemaze_theme01_ossuary_d3d12.py,render_theme01_ossuary_blueprint.py,pack_theme01_meshy_multiview.py}`
  - V15/V13：`Tools/WorldGeneration/HedgeMaze/{author_hedgemaze_v15_gothic_fountain_mat.py,build_hedgemaze_v13_modular_kit_blender.py,import_hedgemaze_v13_kit.py,enable_v13_hism_material_usage.py,wire_hedgemaze_v13_generator.py}` · `Work/HedgeMazeCamp/{diag_hedgemaze_v13_d3d12.py,render_v13_topology_map.py}` · `Content/ColdSteelData/hedgemaze_catalog.json`
  - V12.1：`Tools/WorldGeneration/HedgeMaze/{build_hedgemaze_v12_props_blender.py,import_and_author_hedgemaze_v12.py}` · `Work/HedgeMazeCamp/diag_hedgemaze_v12_d3d12.py`
  - V11.1：`Tools/WorldGeneration/HedgeMaze/{prepare_hedgemaze_v11_bark.py,build_hedgemaze_v11_blender.py,import_and_author_hedgemaze_v11.py}` · `Work/HedgeMazeCamp/diag_hedgemaze_v11_d3d12.py`
  - V10.2：`Tools/WorldGeneration/HedgeMaze/{prepare_hedgemaze_v10_foliage.py,build_hedgemaze_v10_blender.py,import_and_author_hedgemaze_v10.py}` · `Work/HedgeMazeCamp/diag_hedgemaze_v10_d3d12.py`
  - V9.1：`Tools/WorldGeneration/HedgeMaze/{process_hedgemaze_v9_textures.py,bake_hedgemaze_v9_tympanum_blender.py,build_hedgemaze_v9_props_blender.py,import_and_author_hedgemaze_v9.py}` · `Work/HedgeMazeCamp/diag_hedgemaze_v9_d3d12.py`
  - V8.3：`Tools/WorldGeneration/HedgeMaze/{process_hedgemaze_v8_gothic_v32.py,bake_hedgemaze_v8_gothic_v32_blender.py,build_hedgemaze_v8_props_blender.py,import_and_author_hedgemaze_v8.py}` · `Work/HedgeMazeCamp/{diag_hedgemaze_v8_d3d12.py,calc_v8_photometric.py}`
  - V7.5：`Tools/WorldGeneration/HedgeMaze/{acquire_quixel_hedgemaze_v7.py,prepare_hedgemaze_v7_textures.py,build_hedgemaze_v7_foliage_and_vines_blender.py,import_and_author_hedgemaze_v7.py,audit_hedgemaze_forensic.py}` · `Work/HedgeMazeCamp/{diag_hedgemaze_v7_d3d12.py,calc_v7_photometric.py}`
  - V6.3 基建：`process_hedgemaze_v32_flagstones.py`、`bake_hedgemaze_v32_flagstones_blender.py`、`build_hedgemaze_v6_blender.py`、`import_and_author_hedgemaze_v6.py`
- **C++ 源码（D 盘）**：
  - `Source/FPSGAME/Dungeons/{HedgeMazeDungeonGenerator.{h,cpp},HedgeMazeProgressionSubsystem.{h,cpp},DungeonEventPoolRouter.{h,cpp},DungeonRandomEventNode.{h,cpp}}`（含 V16.3 门肩 90° `HWallEnd` 零草鳍修复、左上角目标追踪/J 键日志子系统、5 款主题房 #1 杂项 HISM、专属事件 #1 `hiddenPassage`、`T1`–`T6` 随机洗牌与 `fps.HedgeMaze.*` 控制台命令）
  - `Source/FPSGAME/UI/{ColdSteelDungeonMap.{h,cpp},ColdSteelWorldMapData.{h,cpp},SColdSteelWorldMap.cpp,ColdSteelHUDWidget.cpp,ColdSteelMapMarkers.cpp}`（树篱迷宫矿洞同构物理轮廓地图、1-Pass SDF 墙线、幽暗苔石板/月光银碧配色、单调 LOS 战争迷雾与侦察涟漪）
  - `Source/FPSGAME/FPSUDSHillsAtmosphere.cpp`（`bHedgeMazeMap` 暗黑阴郁 UDS 大气与低空贴地冷雾）
  - `Source/FPSGAME/Dungeons/HedgeMazeCampController.{h,cpp}`
  - `Source/FPSGAME/Dungeons/DungeonRunSubsystem.{h,cpp}`, `DungeonShrine.cpp`
  - `Source/FPSGAME/Building/VoxelBuildWorld.{h,cpp}`, `VoxelBuildWorldCasting.cpp`, `VoxelBuildWorldSave.cpp`, `CampfireSharedTransactions.cpp`
  - `Source/FPSGAME/FPSUDSBridgeComponent.cpp`

## 圣泉、墙面和天气

[V39–V53 与 Clearwater 发布记录](../../Docs/Publication/HedgeGardenWater_20261217/README.md) · [墙面和门套](../../Tools/WorldGeneration/HedgeMaze/PlanA53/README.md) · [风雨响应](../../Tools/Fluids/GardenWeather/README.md)

## 六庭院制作源与回退版本

- [三路汇聚中庭 R3 · 游戏导出](F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/ConfluenceCourtR3/) · [接入与恢复](../../Tools/WorldGeneration/HedgeMaze/ConfluenceObelisk/GameR3/README.md) · 原始纹理及母版仍在 R2，NAS 待备份。
- [三路汇聚中庭 · 残环方尖碑 R2](F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/ConfluenceObeliskR2/) · [风化与实体苔丛制作及恢复](../../Tools/WorldGeneration/HedgeMaze/ConfluenceObelisk/PatinaR2/README.md) · R1 保留，NAS 待备份。
- [三路汇聚中庭 · 残环方尖碑 R1](F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/ConfluenceObeliskR1/) · [制作、恢复与轴心约定](../../Tools/WorldGeneration/HedgeMaze/ConfluenceObelisk/README.md) · 可编辑母版、4 套 4K 图集、FBX 分件及 GLB 装配。未改游戏，NAS 待备份。
- [T7 断翼鸦庭 R2 石座与碎石](F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/BrokenWingCourtR2/) · [制作与恢复](../../Tools/WorldGeneration/HedgeMaze/BrokenWingCourt/StoneR2/README.md) · 遮蔽输入保留 R1 Raven_Split.blend。NAS 待备份。
- [T7 断翼鸦庭 R1 制作源](F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/BrokenWingCourtR1/) · [制作与恢复](../../Tools/WorldGeneration/HedgeMaze/BrokenWingCourt/README.md) · 原始 Meshy、整鸟母版、配对断翼、石座、FBX 与 4K 贴图。NAS 待备份。

[六庭院与提灯 R7 · 制作、退役与恢复](../../Docs/Publication/HedgeMazeCourtsR7/README.md)（[归档清单](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261220-CourtsPublishR7/moves.jsonl) · [退役包](F:/FPSGAMEData/ArtProduction/HedgeMaze/20261220-CourtsPublishR7/retired.jsonl)）

## T4 棘钟石碑广场 R1

[制作与恢复](../../Tools/WorldGeneration/HedgeMaze/ThornBell/README.md) · F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/ThornBellR1/

[T4 广场与铜饰 R2](../../Tools/WorldGeneration/HedgeMaze/ThornBell/README.md#t4-扩建与地面铜饰-r2) · F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/ThornBellCourtR2/

## T5 低语界碑花园 R1

[蒙纱界碑、承座、拼花、摩擦声与恢复](../../Tools/WorldGeneration/HedgeMaze/WhisperGarden/README.md) · F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/WhisperGardenR1/

[T5 固定承座 V3.2](../../Tools/WorldGeneration/HedgeMaze/WhisperGarden/SocketV32/README.md) · F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/WhisperSocketV32/

[T5 花带与低语 R3](../../Tools/WorldGeneration/HedgeMaze/WhisperGarden/Bloom/README.md) · F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/WhisperGardenR3/

[T5 花墙自然攀生 R4](../../Tools/WorldGeneration/HedgeMaze/WhisperGarden/Bloom/Overgrowth/README.md) · F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/WhisperGardenR4/

[T5 墙藤同源叶色 R5](../../Tools/WorldGeneration/HedgeMaze/WhisperGarden/Bloom/Overgrowth/LeafMatch/README.md) · F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/WhisperGardenR5/

[T2 哭泣荆棘回廊 R1 · 制作与恢复](../../Tools/WorldGeneration/HedgeMaze/BriarCloister/README.md) · F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/BriarCloisterR1/

[T2 暗红蔷薇 R2](../../Tools/WorldGeneration/HedgeMaze/BriarCloister/Damask/README.md) · F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/BriarDamaskR2/

[T2 八角石盆 R3](../../Tools/WorldGeneration/HedgeMaze/BriarCloister/FontR3/README.md) · F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/BriarFontR3/

[五庭院收尾 R1 · T7 承重石座与浮雕盖面分体](../../Tools/WorldGeneration/HedgeMaze/Closeout20261220/README.md) · F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/CourtCloseoutR1/


[T8 沉眠之庭 · 古树石榻与四档树冠 Blender R1](../../Tools/WorldGeneration/HedgeMaze/CanopyRest/README.md) · F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/CanopyRestR1/

[T8 沉眠之庭 · UE R2 制作源与恢复](../../Tools/WorldGeneration/HedgeMaze/CanopyRest/GameR2/README.md) · F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/CanopyGameR2/

[T8 沉眠之庭 · 石凳 R3 制作源与恢复](../../Tools/WorldGeneration/HedgeMaze/CanopyRest/BenchR3/README.md) · F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/CanopyBenchR3/

[T8 沉眠之庭 · 坐卧动作 R5](../../Tools/WorldGeneration/HedgeMaze/CanopyRest/RestR5/README.md) · F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/CanopyRestFitR5/
