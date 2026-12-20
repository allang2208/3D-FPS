# 赐福激光镭射 · BL-01 概念 R1

## R1b 夹座铭牌字体

仅替换侧面夹座小铭牌的字形。外形、金属与橡胶材质、光束、铭牌底板、暖白色字漆和版面大标题均保留 R1。字高约 1.81 mm，原版约 1.44 mm。旧 R1 独立保留。尚未替换 UE 游戏资产，NAS 待备份。

- 同机位字体对照（本地历史图） · [A 游戏 UI 字体整机](F:/FPSGAMEData/ArtReviews/Weapons/BlessedLaser_20261219/Concept_R1b/BL01_01_Concept.png) · [B 切角工业字整机](F:/FPSGAMEData/ArtReviews/Weapons/BlessedLaser_20261219/Concept_R1b/BL01_B_Industrial.png)。
- [R1b 可编辑源](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/BlessedLaser_20261219/Concept_R1b/BL01_Concept.blend) 的 06 集合内含两套实体字形，默认 A。换成 B 时将 Noto Sans SC Bold 隐藏，启用 Faceted stencil，并同步切换视口和渲染开关。
- A 取自 [改枪台样式](../../../Source/FPSGAME/UI/GunsmithUIStyle.cpp) 引用的 [ColdSteelUI 粗体](../../../Source/FPSGAME/UI/ColdSteelUIStyle.cpp) 和 NotoSansSC-Bold.otf（本机资料）。B 为单独绘制的五个工业字形，以上两种只用于此铭牌。
- [铭牌脚本](nameplate.py) 从上版 Blender 源生成新批次，参数同下方脚本。工作目录为 `Work/BlessedLaser_20261219/Concept_R1b/`，其中未露出铭牌的 front、top、jewel、glass 和旧款 legacy 原图沿用 R1 的 Views 目录。[排版脚本](plate_review.py) 的参数与下方 plates.py 相同。

## R1 初稿

2026-12-19，外观选型。枪匠条目为 `blessed_laser`，BL-01 仅用于概念铭牌。现用普通红镭射和赐福款的 UE 资产、玩法、射线、配件数据与代码均未改动。

## 图稿

- 主概念与金色流丝（本地历史图）
- 正交三视图（本地历史图）
- 同机位新旧对照（本地历史图）
- 镜组、日轮与尾键细节（本地历史图）
- [逐机位原图](F:/FPSGAMEData/ArtReviews/Weapons/BlessedLaser_20261219/Concept_R1/Views/) · [Blender 概念源](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/BlessedLaser_20261219/Concept_R1/BL01_Concept.blend)

## 造型依据与范围

采用 原设计图（本机资料） 的单孔八角形前罩、石墨色盔甲、日轮与细金线。原 M4 适配网格（本机资料） 为长度、光轴和座面基准。旧件约 84.86 mm，概念件约 84.87 mm，统一翻转至夹座朝下展示。旧件的材质按网格分区在 Blender 中重新着色，对照图不代表 UE 实机光照。

新增金属双阶日芒与八瓣中心饰、单枚低矮滚花轮、分组式橡胶压键、后置尾键和下沉式螺钉。侧面金纹靠反射显色，只有前端光学组件自发光。主图中的光束与细丝是参考 [项目流丝着色器](../BlessedLaser20261006/blessed_laser_beam.hlsl) 绘制的静态示意，独立在集合 07，三视图不显示光束。三视图为同一场景、同一姿态的等尺度正交相机。

本轮仅制作审阅用概念模型与图片。未进行游戏重拓扑、4K 图集烘焙、逐枪适配、导入及游戏测试。旧版保留，NAS 待备份。

## 重出图稿

[design.py](design.py) 复用 [红镭射构造脚本](../RedLaser_20261219/concept.py) 的基础几何和棚灯函数，[plates.py](plates.py) 共用 [附件审图版式](../RedLaser_20261219/plates.py)。工作文件位于 `Work/BlessedLaser_20261219/Concept_R1/`。从工程根用新批次复现，避免覆盖选型原图。

```powershell
$batch='Concept_'+(Get-Date -Format 'yyyyMMdd-HHmmss')
$art="F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/BlessedLaser_20261219/$batch"
$reviews="F:/FPSGAMEData/ArtReviews/Weapons/BlessedLaser_20261219/$batch"
$work="Work/BlessedLaser_20261219/$batch"
New-Item -ItemType Directory -Path $art,$reviews,$work -Force | Out-Null
& 'E:/Program Files/Blender Foundation/Blender 5.1/blender.exe' --background --factory-startup --disable-autoexec --python-exit-code 1 --python 'Tools/Weapons/BlessedLaser_20261219/design.py' -- $art $work
if($LASTEXITCODE -eq 0){ python 'Tools/Weapons/BlessedLaser_20261219/plates.py' $work $reviews publish }
```
