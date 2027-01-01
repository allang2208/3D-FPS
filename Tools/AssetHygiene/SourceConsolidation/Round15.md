# 自动步枪台账 B-03 与 B-07

批次 `Retirement-20261231-1832`。以[唯一制作源台账](../../../Docs/Production/outputs/01a2c531-56c9-7e02-be13-bb10765ae3aa/FPSGAME_唯一制作源收束台账.xlsx)和分项完成回执为准。B-01 握弹匣和 A-06 首版弹鼓沿用前次结果。本批只处理回握与快速近战两条制作链。

## 制作入口

在 FPSGAME 根目录运行。第二个参数使用未占用的英文目录名。依赖项目的 Python 3.11、Blender 5.1.2 和已有的压缩库。程序按正式索引和母版清单校验输入，仅在新建的 Work 子目录内生产。原有导入脚本不自动执行。

```powershell
python -B Tools/AssetHygiene/SourceConsolidation/Round15/export_current.py B-03 AKMReturnNew
python -B Tools/AssetHygiene/SourceConsolidation/Round15/export_current.py B-07 M4MeleeNew
```

### AKM 回握 B-03

- [Final 母版清单](../../../SourceAssets/AKMGripReturn20260911/Final/production.json) 与 [AKM 主索引](../../../SourceAssets/ProductionMasters_20261228/Editions/AKMCoreCollection_20261231.json) 共同定义入口。八份可编辑场景各自带有直接回握层。先在内存里移除已完成的 Polished 层，再从内置动作重算食指、弹鼓释放和前段时序。现行八条输出的生产均不读取 Baked。
- 原厂弹匣及弹鼓，各有普通、空仓两种动作，棱镜与斜握把独立。保持普通 270–330、空仓 380–440 的回握区间。以新生成的八份 Final 工程继续运行 AKMArmSupport 的换弹段，重算肩肘支撑。ArmSupportFinalV2 的 UE 压缩手指修正及 Runtime 文件保持原样，不用中间输出覆盖。
- 只退役 B-03 指定的七份中间工程及专属配套。P-03 是第九轮明确登记的棱镜弹鼓普通换弹主入口，连同其导出和配方保留。build_return.py 的独立时序研究结果改在 Work 下新建目录，不再回写 Baked。未改 A762 的动作库或供体。

### M4A1 快速近战 B-07

- [N 版清单](../../../SourceAssets/M4QuickMeleeRefine20260919N/production.json) 与 [M4 主索引](../../../SourceAssets/ProductionMasters_20261228/Editions/M4Collection_20261229.json) 共同定义入口。Base、Angled、Canted、Drum、Prism、Vertical 六套分别从各自 N 工程内的初始动作层重算。内置的 RefineK 名称是动作数据块，外部 K 目录不再是输入。只提取当前算法需要的六套皮肤标定。接触检查从 N 的 Base 工程读取初始层。
- [通用手臂解算](../../../SourceAssets/RifleQuickMeleeShared/rifle_arm_support.py) 单独维护。HK416、PKM、QBZ、两套跨枪近战和 SVD 制作目录共七个读取脚本改用这份模块。核对导入语句、解算文件内容、基础求值及相关原件。未重新发布其他枪械。保留[运行收势修正](../../../Docs/Weapons/quick-melee-publication-20260919.md)。

## 复核和恢复

按分项从空目录生产两次，先用候选输入，再用旧件隔离后的正式入口。保存的动作层按通道和关键帧对照，FBX 按骨骼、通道、采样时间和数值对照。真实文件读取与预先核对的场景外链见每组 Trial-reads、Released-reads。隔离清单单列被替换的脚本、说明与索引。仅核对制作及依赖，未启动 UE、PIE 或联机。

| 分项 | F 盘待用户转存 NAS 的完整目录 | 完成回执 |
|---|---|---|
| B-03 | [AKM 回握](F:/FPSGAMEData/RetiredSources/待转存NAS/武器/自动步枪/B-03_AKM回握/Retirement-20261231-1832/) | [分项证据](F:/FPSGAMEData/ArtProduction/StorageLayout/Retirement-20261231-1832/B-03/Retirement-20261231-1832/completed.json) |
| B-07 | [M4A1 快速近战](F:/FPSGAMEData/RetiredSources/待转存NAS/武器/自动步枪/B-07_M4A1快速近战/Retirement-20261231-1832/) | [分项证据](F:/FPSGAMEData/ArtProduction/StorageLayout/Retirement-20261231-1832/B-07/Retirement-20261231-1832/completed.json) |

转存时保留每组 Originals.zip、Master.zip、成员清单、整包回执和 Evidence。恢复到新的隔离目录。原件清单中的 path 记录原路径，ExternalF 对应 F 盘 FPSGAMEData，其余生产路径相对工程根。恢复某一分项时只取相应脚本、配方和输入，严禁覆盖另一项已更新的台账、公共输入和游戏包。既有 Y 盘归档不变。
