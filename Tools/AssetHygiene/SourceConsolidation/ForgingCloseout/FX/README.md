# FG-FX-R01　红热钢、锻造指示、热浪、火星和击打声

从 FPSGAME 根目录用 Python 3.11、NumPy、imageio-ffmpeg、Blender 5.1.2 和已安装的 UE 5.8 解压库调用。每次选择未用批次名。

~~~powershell
$entry = 'Tools/AssetHygiene/SourceConsolidation/ForgingCloseout/FX/rebuild.py'
python -I -B -X utf8 $entry trial LocalTrial
python -I -B -X utf8 $entry official LocalReadback
~~~

[输入指纹](inputs.json)分隔制作源与对照件。制作仅在 `Work/ForgeFX-01a2cd38/<批次>/isolated` 中执行。两个 FBX 的导出目录记录在同批 `evidence.json` 的 `production.export`，按 isolated 的相对路径读取。Blender 仅加载[瞄准环脚本](../../../../Forging/author_guide_carrier.py)与原作者源的火星造型函数及输出表达式，不执行原脚本中的共享握姿写入。单独后台运行瞄准环脚本也只新建私有候选。永久回执见[正式复取](F:/FPSGAMEData/ArtProduction/StorageLayout/ForgeClose-20270101-01a2cd38/FG-FX-R01/Official.json)。

## 两个历史导入差异

- 瞄准环沿用 [10 月 24 日修订](../../../../../SourceAssets/ForgeContrast20261024/saved_assets.json)。UE 保留 9 月 27 日导入摘要。旧包是 96 面窄环，现役由 `SM_ForgeHammerGuide` 复制方形载体，按材质[绘制圆形和瞄准点](../../../../../SourceAssets/ForgeContrast20261024/Guide.hlsl)。它与供体的 4 个位置、2 个有向面、所有角点 UV、切线、法线、颜色及面材质编号相同。保留独立的 `M_ForgeGuide`，GeometryScript 后导入槽名为 None，硬边标记与供体不同。现役 [FBX](../../../../../SourceAssets/ForgeInteraction20260927/SM_ForgeRing.fbx) 与复建件的 11 组数组逐值相同。UE 与 FBX 分割共面四边形的对角线不同，外边界绕序和全平面 UV 相同。未恢复历史导入字节。
- 火星 [FBX](../../../../../SourceAssets/ForgeInteraction20260927/SM_ForgeSpark.fbx) 晚于历史导入记录。复建件 13 组数组与现存文件完全一致。FBX 有 96 个顶点、188 个三角面，UE 保存 84 面。逐个有向面按位置、法线、UV 和材质核对，UE 未保留的 104 个极小三角面面积均小于保留面的最小值。编号和面积见回执。保留原编辑形体及 UE 磨损色量化，未用 FBX 面数要求强制改包。包内默认导向材质由运行组件覆盖为 `M_ForgeScaleSpark`。

## 使用与恢复边界

剑、长刀沿用普通环，战锤和单手武器采用专用载体。红热钢、普通与锤专用导向、热浪、氧化火星、烟与蒸汽共六个材质，20 个 Custom 代码层已逐个比对正式包。保留共享烟雾图集与扰动法线。打铁录音按[原始说明](../../../../../SourceAssets/ForgeInteraction20260927/AudioSource/README.md)使用工程内用户指定 MP3，重新转换为单声道 48 kHz、16 位 WAV，38,871 个采样帧和导入摘要相符。0.73 秒锤击、0.25 秒接触，保留命中与偏击的音量和音高分支。

[历史依据](history.json)只用于追溯。10 月 24 日首次存盘和修订前的材质、旧窄环、来源凭据均有独立差异，保留原位。无需依赖 ForgeContrast 的 Export 目录内同名副本。未启动 UE、未重导资产、未运行游戏或试听。
