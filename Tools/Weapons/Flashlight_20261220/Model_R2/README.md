# 战术枪灯手电 FL-01 · 成品 4K PBR 模型与全枪适配（Model R2）

2026-12-20。严格按审定概念 [Concept_R1b（切角工业字）](../README.md) 完成 Blender 高低模生产、三材质槽多套 4K UV 极密排布、全套 4K PBR 贴图烘焙、3 档 LOD 与全 20 枪 / 30 枪身 / 49 挂位零穿模适配及 147 份 FBX 导出。**本批仅完成 Blender 母版、4K 贴图与 FBX 生产，尚未导入 UE 或改动任何游戏资产与 C++ 代码。**

## 成品源与审验入口

- **PBR 分件母版（F 盘）**：[FL01_Master.blend](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/Flashlight_20261220/Model_R2/FL01_Master.blend)
  - `01 FL-01 | PBR • 4K`（默认显示，毫米单位可编辑分件，保留 `SOCKET_Emitter` 与 `SOCKET_AimGuide`）
  - `02–04`：合并 3 槽 `LOD0 / LOD1 / LOD2`（`50,320 / 21,664 / 10,202` 三角面）
  - `05`：完整 270,574 面高模 CAD 归档（另有独立 [FL01_High.blend](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/Flashlight_20261220/Model_R2/FL01_High.blend)）
- **20 枪逐挂位装配库与 147 份 FBX**：[FL01_Fitted.blend](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/Flashlight_20261220/Model_R2/FL01_Fitted.blend) · [FBX/](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/Flashlight_20261220/Model_R2/FBX/) · [FL01_manifest.json](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/Flashlight_20261220/Model_R2/FL01_manifest.json)
- **全套 24 张 4K PBR 贴图**：[Textures/](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/Flashlight_20261220/Model_R2/Textures/)（通过相对路径 `//Textures/` 绑定）
- **4K 成品实渲与多套 UV 审验图**：[Model_R2_4K/](F:/FPSGAMEData/ArtReviews/Weapons/Flashlight_20261220/Model_R2_4K/)
  - [六视角 4K PBR 成品总览](F:/FPSGAMEData/ArtReviews/Weapons/Flashlight_20261220/Model_R2_4K/FL01_R2_00_Finished_Overview.png)
  - [多套 UV 排布与全通道贴图验收板](F:/FPSGAMEData/ArtReviews/Weapons/Flashlight_20261220/Model_R2_4K/FL01_R2_07_UV_PBR_Atlas.png)
  - 单张大图：`FL01_R2_01_Front.png` ~ `FL01_R2_06_TailClamp.png`

## 多套 4K UV 与全流程 PBR 通道规格

| 材质槽 | 材质名 | 4K UV 有效填充率 | 基准像素密度 | 涵盖部位 | 全套 4K 贴图通道 |
|---|---|---:|---:|---|---|
| **Slot 0** | `M_FL01_Housing_4K`（含 `Polymer715` 变体） | **74.77%**（底部另留 240 px 逐枪垫片带） | `15.30 px/mm`（铭牌 `~27.5 px/mm`） | 6 齿攻击头、冰青光学环、64 齿滚花环、八角灯头、6 片散热鳍片、装甲护套、切角工业字铭牌、顶置 6 筋压键、56 齿滚花护耳尾盖、9 筋橡胶尾键、18 颗真实 3D 沉孔六角花形螺钉、对称一体直锁夹座 | `BaseColor` (sRGB)、`NormalGL` (+Y)、`NormalDX` (-Y UE5)、`ORM` (R=AO/G=R/B=M)、`AO` (20 spp Embree)、`Roughness`、`Metallic`、`Height16` (16-bit)、`MaterialID`、`ShellMask`（共 10 张） |
| **Slot 1** | `M_FL01_Optics_4K` | **94.91%**（76 块规整矩形条） | `56.59 px/mm`（LED `~147 px/mm`） | 真深抛物面镜面铝反光杯、4 道消光内挡环、镜片密封圈与压环、陶瓷 MCPCB、双金焊盘、四核 5500K LED 与发光热点 | `BaseColor` (sRGB)、`NormalGL` (+Y)、`NormalDX` (-Y)、`ORM`、`AO`、`Roughness`、`Metallic`、`Emissive` (sRGB 归一至强度 12)、`Height16`、`MaterialID`（共 10 张） |
| **Slot 2** | `M_FL01_Lens_AR` | 无畸变正圆展开 | `92.88 px/mm` | 微凸 AR 蓝膜光学晶体镜片 + LED 硅胶主透镜 | 独立物理透明 AR 玻璃材质 + `Roughness`、`ORM`、`NormalGL`、`NormalDX`（共 4 张） |

## 几何性能与全 20 枪适配结果

- **模型面数**：高模 `270,574` tris → 游戏 `LOD0 = 50,320` tris（外壳 `43,952` + 光组 `5,200` + AR 镜片 `1,168`） / `LOD1 = 21,664` tris / `LOD2 = 10,202` tris（含真实 3D 散热鳍片、攻击头齿槽、18 颗真实切孔沉头螺钉、15 条 3D 橡胶防滑筋、真抛物面反光杯与四核 LED）。
- **全枪匹配衔接**：复用 [RL-01 Game R4 采集的实姿导轨与前握把几何](F:/FPSGAMEData/ArtProduction/RedLaser_20261219/Game_R4/Rails/)，以对称 `Y=0` 直锁夹座（全长 `120.0 mm`，手枪自动 `0.70×` = `84.0 mm`）覆盖 **20 支枪 / 30 种枪身配置 / 49 个战术挂位 / 224 组前握把组合**：
  - `25` 处平导轨直接夹座贴合、`24` 处异形护木自动生成贴合短垫（UV 映射至 Housing 4K 底部 240 px 预留带，零额外贴图）。
  - **BVH 精确检测**：`49 / 49` 挂位与枪身及全部前握把保持 `0` 穿模（`zero_bvh_overlaps = 49`）。

## 重建顺序

工作目录 `Work/Flashlight_20261220/Model_R2/`，Python 脚本需挂载缓存库 `PYTHONPATH=F:\FPSGAMEData\Caches\Authoring\Weapons\RedLaser_20261219\py`：

1. Blender 5.1：`fl_high_low.py`（高模 `FL01_High.blend` + 低模 `low.npz`）
2. Python：`fl_uv.py`（三槽极密多套 4K UV + 排布验收图）
3. Blender 5.1：`fl_tangents.py`（MikkTSpace 切线基）
4. Python：`fl_bake.py`（Embree + Numba 烘焙 24 张 4K PBR 贴图）
5. Blender 5.1：`fl_master.py`（`FL01_Master.blend` + 3 档 LOD）
6. Python：`fl_mounts.py`（20 枪 49 挂位 Embree 零穿模求解）
7. Blender 5.1：`fl_fitted.py`（`FL01_Fitted.blend` + 147 份 FBX + `FL01_manifest.json`）
8. Blender 5.1 + Python：`fl_render_qa.py` → `fl_compose_qa.py`（6 视角 4K PBR 成品实渲与多套 UV 验收板）
