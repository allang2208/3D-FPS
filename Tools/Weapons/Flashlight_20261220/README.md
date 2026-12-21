# 战术枪灯手电 · FL-01 概念 R1b（切角工业字版）

## R1b 切角工业字修订（2026-12-20）

将枪灯本体与夹座的全部激光蚀刻字样（`FL-01`、`1200 LM / 5500K`、`F020`、`•020/A•`、反面 `FL-01 / TACTICAL`、`CS 020 • IPX8`）统一替换为前期在 `BL-01 B`（[nameplate.py](../BlessedLaser_20261219/nameplate.py)）与 `RL-01 R5`（[red_plate.py](../BlessedLaser_20261219/Model_R2/red_plate.py)）开发的**同源切角工业字库**（抽离至 [industrial_font.py](industrial_font.py)，严格复用原字高 `1.45`、笔宽 `0.295`、`45°` 外切角 `0.197` 与断桥 `0` 字形，并按同规范补全 `F / 2 / 5 / M / K / T / C / I / S / P / X / 8`）。保留原始 `Concept_R1` 目录不动，仍未修改任何 UE `.uasset` 或 C++ 代码。

- **R1b 可编辑概念源**：[FL01_concept.blend](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/Flashlight_20261220/Concept_R1b/FL01_concept.blend)
- **R1b 四张 3200 px 审图**：[01 主概念图](F:/FPSGAMEData/ArtReviews/Weapons/Flashlight_20261220/Concept_R1b/FL01_01_Concept.png) · [02 正交三视图](F:/FPSGAMEData/ArtReviews/Weapons/Flashlight_20261220/Concept_R1b/FL01_02_Orthographic.png) · [03 同机位新旧对照](F:/FPSGAMEData/ArtReviews/Weapons/Flashlight_20261220/Concept_R1b/FL01_03_Comparison.png) · [04 光组/铭牌/尾盖细节](F:/FPSGAMEData/ArtReviews/Weapons/Flashlight_20261220/Concept_R1b/FL01_04_Details.png) · [透明底原图](F:/FPSGAMEData/ArtReviews/Weapons/Flashlight_20261220/Concept_R1b/Views/)
- **工作目录**：`Work/Flashlight_20261220/Concept_R1b/`（`front / top / legacy` 无侧面字样，沿用 R1 同机位原图）

---

## R1 初稿与现网枪灯排查

2026-12-20，现网枪灯手电排查与外观升级概念审图。对应枪匠目录 [gunsmith.json](../../../Content/ColdSteelData/gunsmith.json) 中的 `flashlight`（战术手电筒），以 [原 M4 适配件](../../../SourceAssets/DualTactical20261008/FitReview/Repaired/M4-flashlight-1.blend) 为 120 mm 外包络、光轴与导轨接触基准。`FL-01` 仅作概念铭牌标识，未修改任何 UE `.uasset`、物品 ID、光照特效或 C++ 代码。

## 现网枪灯模型排查结论

1. **三类战术挂件中唯一未统一精工标准**：`laser`（RL-01 R4）与 `blessed_laser`（BL-01 R3）已于 2026-12-19 统一升级为全 20 枪 / 30 枪身 / 49 挂位 / 4K PBR / 3 档 LOD；而 `flashlight` 仍分散在 **11 条运行时旧路径**（[TacticalDeviceComponent.cpp](../../../Source/FPSGAME/Weapons/TacticalDeviceComponent.cpp)、[TacticalDeviceVariants.h](../../../Source/FPSGAME/Weapons/TacticalDeviceVariants.h)）。
2. **DirectFit R3（M4/HK416/QBZ-191/A762/ASH-12，23 挂位）半新半旧**：R3 仅替换了底部夹座，上半灯体仍沿用减面后的 A762 旧 AI 网格（13,293 面，原 34,653 面），表面存在明显斜向着色波纹，且灯体与夹座之间残留旧支架锯齿断茬。
3. **DualFit 旧件（AKM/M16/SVD/SVCh/PKM/LMG201）拓扑破损严重**：每件约 `35,949–36,668` 三角面但普遍存在 **`36,631–36,826` 条开放/非流形边**（近乎逐面断开），导致平滑组破碎、棱边发虚，且无独立反光杯、LED 或透明镜片结构（单材质糊化）。
4. **Repaired 源库局部异常**：`HK416-flashlight-1.blend` 高达 `122,628` 三角面且缺失 `UVmap_0`（仅存 `LightMapUV`）；`M16-flashlight-1.blend` 残留 7 套 UV 且包围盒膨胀至 `71.94 × 86.43 mm`；霰弹枪（Super90/M870/Saiga12K）、M24 与 5 把手枪各自使用独立旧目录。

## FL-01 精致版设计取舍

- **家族化工业语言**：与 RL-01（赤红）和 BL-01（香槟金）保持同厂硬表面设计语言，主色采用清洁石墨黑阳极氧化铝 + 缎面切削钛灰 + EPDM 细纹橡胶，光学定位环与标识采用**战术冰青色（`#1c75a8`）**区隔三类战术附件。
- **真实深抛物面光学结构**：6 齿 CNC 切削攻击头 + 12 槽冰青光学压环 + 蓝膜 AR 微凸晶体镜片 + 真深抛物面镜面铝反光杯 + 陶瓷基板四核 5500K LED 与金焊盘。
- **功能与结构分层**：八角防滚灯头（两侧散热铣槽 + 警示三角 + 青色标条）、6 片悬空 CNC 散热鳍片颈部、18650 电池筒八角装甲护套（下沉式陶瓷铭牌 `FL-01 / 1200 LM / 5500K / F020` + 顶置静音压键 + 沉头六角花形螺钉）、防误触护耳尾盖（56 齿滚花环 + 拇指凹口 + 挂绳槽 + 九筋橡胶尾键），以及无缝衔接原 M4 导轨接触面的一体式直锁夹座。
- **基准保留与边界**：Blender 工程单位毫米，展示态将导轨面朝下，严格保留 `M4-flashlight-1` 的 `120.0 mm` 外包络、`Emitter / AimGuide` 光轴与导轨接触顶点；未开展游戏低模重拓扑、4K 烘焙、逐枪适配与 UE 导入。

## 资产与审图入口

- **可编辑 Blender 概念源**：[FL01_concept.blend](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/Flashlight_20261220/Concept_R1/FL01_concept.blend)（内含隐藏的旧版 M4 参照集合）
- **4 张高分辨率设计审图（3200 px）**：
  - [01 主概念图](F:/FPSGAMEData/ArtReviews/Weapons/Flashlight_20261220/Concept_R1/FL01_01_Concept.png)
  - [02 等比例正交三视图](F:/FPSGAMEData/ArtReviews/Weapons/Flashlight_20261220/Concept_R1/FL01_02_Orthographic.png)
  - [03 同机位新旧对照图](F:/FPSGAMEData/ArtReviews/Weapons/Flashlight_20261220/Concept_R1/FL01_03_Comparison.png)
  - [04 光组、铭牌与尾盖细节图](F:/FPSGAMEData/ArtReviews/Weapons/Flashlight_20261220/Concept_R1/FL01_04_Details.png)
  - [各机位透明底原图](F:/FPSGAMEData/ArtReviews/Weapons/Flashlight_20261220/Concept_R1/Views/)
- **脚本与临时目录**：[concept.py](concept.py) · [industrial_font.py](industrial_font.py) · [plates.py](plates.py) · 工作目录 `Work/Flashlight_20261220/Concept_R1/` 与 `Concept_R1b/`。正式资产未变动，无需回滚；新概念源与审图待纳入 NAS 备份。

## 重出命令

```powershell
$batch = 'Concept_' + (Get-Date -Format 'yyyyMMdd-HHmmss')
$feature = "Weapons/Flashlight_20261220/$batch"
$source = "F:/FPSGAMEData/ArtProduction/SourceAssets/$feature"
$reviews = "F:/FPSGAMEData/ArtReviews/$feature"
$work = "Work/Flashlight_20261220/$batch"
New-Item -ItemType Directory -Path $source,$reviews,$work -Force | Out-Null
& 'E:/Program Files/Blender Foundation/Blender 5.1/blender.exe' --background --factory-startup --disable-autoexec --python-exit-code 1 --python 'Tools/Weapons/Flashlight_20261220/concept.py' -- $source $work
if ($LASTEXITCODE -eq 0) {
    python 'Tools/Weapons/Flashlight_20261220/plates.py' $work $reviews publish
}
```
