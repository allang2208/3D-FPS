# 十二芯探照灯 · Searchlight12

[Blender 5.1.2 母版](F:/FPSGAMEData/ArtProduction/SourceAssets/Items/Searchlight12/20261212-V1/Searchlight12_Master.blend) · [用户提供的三视图](F:/FPSGAMEData/ArtProduction/SourceAssets/Items/Searchlight12/20261212-V1/Searchlight12_Reference.png)

## 编辑

- Z 向上，底座中心为世界原点，灯口朝 −Y。原图无绝对标尺，按每像素约 1 mm 建模，名义总高约 640 mm。
- 大纲视图的「00 控制器」内，选择 SL12 等比缩放，PAN 绕 Z 轴转向，TILT 绕 X 轴俯仰。线束为静态编织曲线，改变灯头角度时需另调线束。
- 01 至 04 包含灯筒、前罩、独立灯杯、透明玻璃和金属护网。05 至 09 为底座、支架、侧盘、电控散热盒和编织线。10 至 13 为后舱、开关、提手及顶筒。90 为相机与棚灯。
- 小键盘 0 切入相机。第 1、5 帧分别为前后斜视，第 2、3、4 帧对应参考图从左到右的三个视角。镜片使用材质预览显示。原图可在图像编辑器内选择，脚本已写入文本编辑器。
- 仅可见三面有图可依。另一侧支承、被遮挡的接口和装配深度为推定。调节盘用宽内盘和窄外轮协调不同视图。小字按可辨笔画近似，开关文字可编辑。

## 恢复制作用源

在当前工程根目录使用 PowerShell。将新的空白版本目录传给脚本，示例目录仅供重建使用。原脚本遇到同名母版会停止，避免覆盖手工改动。

~~~powershell
$source = 'F:/FPSGAMEData/ArtProduction/SourceAssets/Items/Searchlight12'
$next = Join-Path $source 'Rebuild-01'
New-Item -ItemType Directory -Path $next -ErrorAction Stop
Copy-Item -LiteralPath (Join-Path $source '20261212-V1/Searchlight12_Reference.png') -Destination $next
& 'E:/Program Files/Blender Foundation/Blender 5.1/blender.exe' --background --factory-startup --python-exit-code 1 --python 'Tools/Items/Searchlight12/build_searchlight.py' -- $next
~~~

V1 保存了原始三视图和可编辑母版。材质使用程序节点，不依赖外置纹理。后续的守备设施接入沿用该母版，另存游戏导出，NAS 待备份。

## 村庄自动探照灯

[建造及工坊数值](../../../Docs/UI/searchlight-defense-plan-20261212.md) · [游戏逻辑](../../../Source/FPSGAME/WorldGeneration/VillageSearchlight.cpp) · [R2 游戏制作源](F:/FPSGAMEData/ArtProduction/SourceAssets/Items/Searchlight12/20261212-V1/DefenseR2/) · [导入回执](F:/FPSGAMEData/ArtProduction/Searchlight12/20261212-DefenseR2/imported.json)

1. 用 Blender 后台打开母版，执行 [export_defense.py](export_defense.py)，在 `--` 后传入新制作批次目录。生成底座、方位转架、俯仰灯头、建造预览四个 FBX 及工坊卡面。转架绕 Z 轴，灯头枢轴距地面 36.4 cm，UE 正前方为 +X。游戏版用金属套管表现编织线并省略微小滚花与灯珠触点。
2. 在工程 UE 后台互斥批次中将 `SL12_SOURCE` 指向上述目录，`SL12_BATCH` 指向独立的回执目录。用 `-run=pythonscript` 执行 [import_defense.py](import_defense.py)，启用 NullRHI、传统 FBX 导入，关闭异步静态网格编译。写入 `/Game/WorldGeneration/TemperateHills/HighVillageDefense/Searchlight12` 和 `Content/ColdSteelUI/SiegeWorkshop/Searchlight12.jpg`。R2 原件在 F 盘，Content 入口对应 F:/FPSGAMEData/Content。
3. 运行时调用现有 `/Game/Skills/Fireball/ImpactRealistic20260914` 爆燃及音效。修复沿用城防存档和灵魂规则。使用 FPSGAMEEditor 构建。没有自主游戏测试。

## V1 渲染

[五个视角与三视图合图](F:/FPSGAMEData/trash/DefenseHarvestGit_20261220/ArtReviews/Searchlight12/20261212-V1/) 由 [render_views.py](render_views.py) 从母版生成。斜视图使用 57 mm 镜头及弧形棚拍背景，三个正交视角同尺度排列。渲染时调整棚灯和环境光，不回写母版。重渲染时将母版路径传给 Blender 的 `--background`，用 `--python Tools/Items/Searchlight12/render_views.py -- <新输出目录>` 指定脚本和输出位置。
