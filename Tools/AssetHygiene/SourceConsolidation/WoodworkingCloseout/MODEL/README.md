# WD-MODEL-R01　水晶工作台整台与独立台身

[制作输入及比对基线](inputs.json) · [水晶版可编辑母版](../../../../../SourceAssets/WoodworkingCrystalBench/GameReady/WoodworkingCrystalBench.blend) · [V6 碰撞与轴心](../../../../../SourceAssets/WoodworkingBenchV6Controls20261013/layout_manifest.json) · [2026-12-16 性能修订](F:/FPSGAMEData/ArtProduction/HillsTavernPerfOpt20261216/receipt.json)

在 FPSGAME 根目录使用 Python 3.11、NumPy、Blender 5.1.2 和 UE 5.8 自带的本地解压库。每次选择新批次名。工具只写本次 `Work/WoodModel-01a2cd38/<批次>`，不启动 UE 或覆盖游戏资源。

~~~powershell
$tool='Tools/AssetHygiene/SourceConsolidation/WoodworkingCloseout/MODEL/rebuild.py'
python -I -B -X utf8 $tool trial TrialLocal01
python -I -B -X utf8 $tool official ReadbackLocal01
~~~

复建进程仅接收水晶母版副本、生成脚本以及从 V6 登记表按原值取出的 27 组碰撞盒和锯片轴心。它分别导出整台和独立台身的三档 FBX。结束后读取原 FBX 和两个正式包的全部六段 MeshDescription，逐向对照顶点、绕序、UV、法线和面材质。对照记录见每个批次的 `evidence.json`。

| 当前分支 | 三档发布三角面数 | 三档屏幕阈值 |
|---|---|---|
| 整台 SM_WoodworkingBench | 157444、86457、37555 | 1、0.45、0.18 |
| 台身 SM_WoodworkingBenchBody | 156164、85753、37248 | 1、0.55、0.24 |

- 两个模型沿用 `/Game/Building/WoodworkingBenchV6Controls20261013` 包名和锯轴坐标 (86.5, 0, 88.8) cm。台身的后两档阈值沿用性能修订，整台保持原值。脚本按本版本的 UE 属性标签及名称表取值，重存后名称表或格式变化需要重新核定。
- 每件每档都有 304 个角点重合的零面积三角面，均位于 WW_PropsAtlas。主档的 UE 编辑网格已剔除这些面，另两档仍保留在编辑网格中。与发布面数比较时按可见的非退化三角面计数。保留原编辑数据，不在正式包中清面。
- 主档 UE 颜色层为全白，另两档的颜色层分别保留原摘要。与重新导出的 FBX 对照时除切线和副切线末位浮点误差外，所有网格数组相同。保留 V4 透明罩预留槽、工作台公共贴图材质、木工坊与魔法台共用材质。
- 动态锯片由 WD-SAW-R01 管理。此入口不读取任何独立锯片 FBX。E 版供独立审查，对照时请勿用它替换已安装分支。复建输出仅供取用和追溯，正式发布需另经项目队列。

[本轮正式复取证据](F:/FPSGAMEData/ArtProduction/StorageLayout/WoodClose-20270101-01a2cd38/WD-MODEL-R01/Official.json)
