# 公共物品 · 训练靶旧制作入口

沿用 d8239eb936 村庄与主神空间共用定稿。现役训练靶的制作根为 FData/ArtProduction/SourceAssets/Props/PracticeTarget20261002，使用 PracticeTarget_And_WashBarrel_AAA.blend、单件 FBX 和六份 Face/StrawRim 纹理。保留洗手桶共用的编辑工程。原十月几何删除重建入口现在只做离线导出，已停用旧四槽模型。

正式回执为 HillsForestPath/VillageLayoutV2-R1/six_fixes_receipt.json。该综合发布会涉及其他场景，不作为本次重放入口。离线输入为当前 FBX、贴图和保存网格，使用 NumPy 与工程现有 UE 5.8 CPU 解码库生成 17,520 三角面的可编辑 GLB，并复取六张纹理与两个材质绑定。

从工程根执行以下命令，以新的实盘工作目录接收输出。输入版本变化时保留现场，先按后续回执更新索引。

    python -B SourceAssets/ProductionMasters_20261228/WorldRoutes/WRT-TARGET-R01/rebuild.py Work/WRT-TARGET-R01-New

原件和现役卷独立保留。未启动 UE、游戏、渲染或运行时验收。
