# FPSGAME 制作源与网格交接

2027-01-02 · 会话 01a2cd38。此页汇总 380 个本机收束及换版条目对应的源码入口。清单按功能指定现役版本，旧编号用于追溯。正式游戏数据、工作簿、项目二进制和许可素材仍由本机管理。

## 现役入口

| 范围 | 应使用的版本 | 恢复时需要保留 |
|---|---|---|
| 穿戴、衣袖、手套及第三人称 | [分支与物品索引](../Production/WearableCloseout-20270101.md) · [复取工具](../../Tools/AssetHygiene/SourceConsolidation/WearableCloseout/README.md) | 各体型、宿主选择、原服装配对、实际蒙皮和材质分段。采集选择已迁到工具旁的 additional.json，历史原件目录读取已归位的作者索引 |
| 棕色皮革裤 | [分区重拓扑版](../Production/LeatherPantsRetopo-20270102.md) | 12 个穿戴分支与 2 个静态用途。高精原生角点和解算输入是同一条制作链的两个环节 |
| 简易斜挎包、制药台台身和探照灯灯头 | [当前模型与分支](../Production/SlingStationLight-20270102.md) · [对照表](../Production/SlingStationLight-20270102.csv) | 两个包体及 30 条原肩带、14 槽台身、灯头和整灯预览。制衣台、离心机盖和转子仍沿用[各自设置](../Production/LodRestore-20270102.md) |
| 矿泉水、药剂和饮品 | [矿泉水四档](../Production/WaterRetopo-20270102.md) · [饮品索引](../../SourceAssets/ProductionMasters_20261228/DrinkEditions/) · [药剂索引](../../SourceAssets/ProductionMasters_20261228/PotionEditions/) | 保留可编辑母瓶和正式标签。旧水瓶重建入口已改接同一套四档程序。汽水、探照灯仍共用其导出或解码函数 |
| 掉落物和材料 | [专服尺寸](../Production/PickupBounds-20270102.md) · [弹药轮盘](../Production/AmmoWheel-20270102.md) · [公共光效](../Production/LootGlow-20270102.md) · [强化材料](../Production/StoneDust-20270102.md) | 掉落包尺寸与图标棚分开。轮盘与弹盒也各有消费者。光柱及柔光只能在新建的隔离宿主成对制作 |
| 食物和生产 | [烹饪](../../SourceAssets/ProductionMasters_20261228/CookingEditions/) · [篝火](../Production/CampfireFoodCloseout-20270101.md) · [面包](../Production/BreadCloseout-20270101.md) · [冶炼](../Production/SmeltingCloseout-20270101.md) · [木工](../Production/WoodworkingCloseout-20270101.md) · [锻造](../Production/ForgingCloseout-20270101.md) | 原始路径失效的 FBX 和纹理按回执里的 VerifiedExports 与 VerifiedSources 取用，保留已确认的本地素材 |
| 面料、书籍及图纸 | [面料](../Production/FabricCloseout-20270101.md) · [书册](../../SourceAssets/ProductionMasters_20261228/BookEditions/) · [工程材料与笔记本](../Production/PackBookCloseout-20270102.md) · [五色卷轴](../Production/WovenCloseout-20270102.md) | 分开保留纸张、书体、书签以及实际使用的染色和封面输入。停用的精纺呢绒不回装 |

## 仓库边界

本次提交保留可公开的实现、制作脚本、说明和部分配方。原始工程、UE 包、原始图片、贴图、字体、平台许可资源、解算用的原始几何和局部校准数据、临时文件、工作记录及本机表格均不随提交分发。清单中的 D、F、Y 路径是制作机位置，离线复取需要相应本地输入。没有把本机游戏资产或 GitHub 代码视作彼此的完整备份。

共享代码按远端版本合入可独立接入的差量，包括专服碰撞尺寸、背包旧存档拾取、材质回退、裸臂选择、穿戴外观与高炉预加载。卷轴预加载只增加本轮新增的两条候选，保留远端其他登记和使用者。旧版入口的移除限于已退役的矿泉水回写和战术套旧审图脚本。

[集成差量及基线](SessionWrap-20270102-01a2cd38/Integration/versions.json)记录本轮在开发机完成、尚未直接编入远端公用代码的改动。帽型与发式依赖未发布的变形器，锻造台及枪械装配台依赖外部手臂接口，伐木场子系统在目标分支尚不完整。面料生成器的前置版本不同。木工四个入口与开发机的其他暂存删除重叠。上述差量只在具备对应基线的分支上复核合并，不能整套自动重放或用于覆盖其他版本。

历史回执内的验证结果仅对应当时的本机版本。本次整理执行了必要的依赖迁移复取与发布检查，未启动 UE、游戏、画面或联机验收。
