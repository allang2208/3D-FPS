# 玩家建造 · 五档储物箱

现役为 V8 仪式宝箱的二轮派生。旧程序模型遭否决，旧登记、同名写入、清幽灵包、整套旧材质重置与试验写入均停用。旧版技术文档和回执随 Originals 保留。材质继续使用两份最新体素木纹、其余分支及八个母材质，保留各版贴图与重导依据。五个预览均指向 _v2，8×6×7 格，落地偏移 −8.35 cm。互动采用五个独立骨骼包、同一仓库骨架与开合片段，各自 11 个槽。

离线复建使用原 V8 GLB、Blender 5.1、NumPy 与 UE 5.8 已安装的 CPU 解码库。可用 FPS_BLENDER 指定程序位置。每档源 FBX 46,674 三角面。按几何载荷而非导出时间和对象号匹配。正式保存包的源数据按每档 43,372 面独立导出 GLB，不能与早期渲染 LOD 回执的 43,369 或 FBX 数量混用。

需要重新制作时，derive_from_chest.py 只输出到新 Work 目录。仅在明确需要补齐现役形态时，通过 Tools/Build/Invoke-UEPython.ps1 -ScriptPath SourceAssets/WarehouseCrateTiers20260924/reimport_derived.py 调用。先核对五个 FBX 和调色板，拒绝删除、替换冲突或写入旧版登记。make_skeletal_variants.py 同样只允许经过队列并保护已有骨骼槽。

从工程根执行以下命令，以新的实盘工作目录接收输出。输入版本变化时保留现场，先按后续回执更新索引。

    python -B SourceAssets/ProductionMasters_20261228/WorldRoutes/WRT-CRATES-R01/rebuild.py Work/WRT-CRATES-R01-New

原件和现役卷独立保留。未启动 UE、游戏、渲染或运行时验收。
