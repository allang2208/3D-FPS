# BRD-BODY-R01　普通面包和法棍的第三人称进食

从 FPSGAME 根目录用本机 Python 3.11、NumPy 和 SciPy 运行。两个批次名每轮换新。使用[制作输入指纹](inputs.json)和[离线制作入口](rebuild.py)。程序只在新建的 `Work/BreadBody-01a2cd38/<批次名>` 下生成动作、求解记录和证据。

~~~powershell
$tool = 'Tools/AssetHygiene/SourceConsolidation/BreadCloseout/BODY/rebuild.py'
python -I -B -X utf8 $tool trial BreadTrial01
python -I -B -X utf8 $tool official BreadFormal01
~~~

## 保留的版本与使用顺序

1. [第三人称原生手臂求解器](../../../../PlayerBody/author_food_native20261010.py)依赖 Jason 已采用的[饮用姿态和骨架](../../../../../SourceAssets/ThirdPersonWizardDrink20261010/)及[接触数据](../../../../../SourceAssets/Consume20261006/)。重建 2026-10-10 的普通面包动作时，从 V7 原生掌指数据恢复当时的挂点。第一人称之后采用的 V9 掌指修订仍保留。法棍取 10 月 6 日的完整掌面拟合，禁止把旧握姿覆盖进现役输入。
2. [隔离程序](stage.py)只在本批副本中换算掌心关系并按原逻辑求解。不得单独重跑旧发布工具覆盖角色配置，也不依赖旧导出、归档、缓存或临时工作目录。工作副本不会更新正式游戏包。
3. [原生动作](../../../../../SourceAssets/ThirdPersonFoodNative20261010/)采用每秒 60 帧、342 骨。普通面包 145 帧，法棍 163 帧。[上臂修复](../../../../../SourceAssets/ThirdPersonFoodUpperarmFix20261010/)已排除三个主关节的辅助骨重置。逐项核对完整动作文件、求解报告及两个 Jason 动画包记录的 SourceHash。
4. [10 月 17 日修订](../../../../../SourceAssets/FoodThirdPerson20261017/)由运行时叠加。单手进食左肘三个辅助骨权重为 0.30、0.35、0.85。普通面包的拇指内侧辅助骨附加位移为 (0, 0.1, -0.2) 厘米乘动作权重，法棍不加。依据修订前后的徒手记录核对主链、手指接触及满权重辅助骨，保留原始拟合和复查记录。
5. [角色配置](../../../../../Content/ColdSteelData/player_body.json)的 `Consume.EatBread`、`Consume.EatBaguette` 和 [Kaitlin 重定向对应表](../../../../../SourceAssets/KaitlinPlayer20261023/retargeted_assets.json)共同定位四个正式动画包。普通面包时长 2.4 秒，接触 1.86 秒，Release 1.90 秒。法棍时长 2.7 秒，接触 2.12 秒，Release 2.16 秒。Release 表示进食接触结束，手部松开另由 `release` 时间控制。

[正式复取记录](F:/FPSGAMEData/ArtProduction/StorageLayout/BreadClose-20270101-01a2cd38/BRD-BODY-R01/)和 [分组索引](../../../../../SourceAssets/ProductionMasters_20261228/BreadEditions/BRD-BODY-R01.json)保留两轮凭据。Kaitlin 已核对正式包、骨架归属、双向动作映射和时序，未在引擎重跑重定向。未启动游戏、渲染画面或执行联机测试。其他食物、饮用动作和共用脚本保留原状。
