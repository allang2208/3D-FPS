# SMT-METALS-R01　铅钨、铸锭和陈列预载

沿用 2027-01-01 21:03 已保存的 M_CastRefineryMetal 母材质与两件子实例。该母材质保留 Nanite 用途标记。恢复当前版本时以 Tools 卷和 NaniteDelta.json 为准，Baseline 收录的是修正前的包。

沿用 AdditionalRefining_20261231。按铅锭和钨锭的成型、材质和三锭组合配方生成独立工程，逐物体核对原工程的网格、材质、节点与连接数和变换。正式取图使用原 PNG。铅矿和钨矿共用强化石网格，两种成品共用 [通用锭](../INGOT/README.md)，分别覆盖 M_CastRefineryMetal 的专属材质实例。组合图是矿场升级界面的独立用图。

高炉预载读取 SmeltingSystem 的当前配方，排除篝火并保留旧档钢锭。对照拾取、浇铸和成品架取用，保留异步句柄和专服跳过逻辑。记录只证明源码和资产关系，不表示已做游戏内验收。

从 FPSGAME 工程根运行 [复建入口](../CRYSTAL/rebuild.py)，使用本机 Python 3.11 和 Blender 5.1。按[输入清单](sources.json)校验文件后在独立目录生产，每次使用未占用的批次名。

~~~powershell
python -I -B -X utf8 Tools/AssetHygiene/SourceConsolidation/SmeltingCloseout/CRYSTAL/rebuild.py METALS official Local01
~~~

产物与本次记录在 `Work/SmeltProducts-01a2cd38/METALS-Local01`。原始工程和图像按清单保留，生产进程不接收对照 FBX。正式对照在 Blender 退出后进行。无需启动 UE、重新渲染图标或加载归档。[本轮完整凭据](F:/FPSGAMEData/ArtProduction/StorageLayout/SmeltClose-20270101-01a2cd38/SMT-METALS-R01/)。
