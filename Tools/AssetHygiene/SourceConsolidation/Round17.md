# 自动步枪整枪收束 · AKM 与 A762

按枪逐一登记。批次为 `RifleCloseout-20261231-2105`，是否办结以各枪的 `completed.json` 和 `ledger.json` 为准。沿用第九、十一、十四至十六轮已经通过的专项，不重复清理。每把枪只有一个当前版本的生产索引，各用途共享母版和素材。

## 正式制作入口

工程根下的 `SourceAssets/ProductionMasters_20261228/RifleEditions/<枪型>.json` 定义编辑输入、配套纹理、来源散列、动作与模型分支、共用素材和包名。索引的 `FData` 指向 F 盘 FPSGAMEData。新增专属输入位于 `ArtProduction/SourceAssets/Weapons/RifleEditions/<枪型>`。历史归档、回执和旧版 Work 均不参与生产。

从工程根使用 Python 3.11、NumPy、Pillow 和 Blender 5.1 执行下列命令。最后一个参数是未使用的工作目录名。

```powershell
python -B Tools/AssetHygiene/SourceConsolidation/Round17/export_current.py AKM AKM_Edit_01
python -B Tools/AssetHygiene/SourceConsolidation/Round17/export_current.py A762 A762_Edit_01
```

输出保存在 Work 下。Author 保存独立可编辑源及导出件，Fittings 分开处理共振握把装配及 AKM 参照件，Stock 仅生成 AKM 保留的独立枪托套件。Game/Models 从现役基准 FBX 生成独立可编辑网格，Game/Motion 恢复控制器全帧位姿、PCM、图标、材质和挂点对照表。控制器采样为局部骨骼变换，不含动画通知或 UE 压缩设置。FBX 表示现役基础几何，UE 内 LOD、材质、碰撞和特效包由原制作与发布链管理。不要把输出目录整体覆盖回工程。UE 接入须按构建队列另行执行。

## 分支与复用

- AKM 使用原厂、火长矛和魔晶护盾三种独立宿主。火长矛保留 V4 轨、V5 外壳和融合机瞄，R18、R23 枪托与 R24 概念有独立用途。魔晶 R7 使用 R6 护木基准，SD-01 保留原材质生成器。棱镜弹鼓普通换弹保留单独入口。握把封口、枪机与弹匣继续使用后续修订。
- AKM 的旧苏式参照和 Replacement 分支仍有初始化回退调用。共用参照保留 DetailPolish 的分件母版与重导件。A762 使用独立的 V2 装配、枪机、消音和机瞄，动作制作保留 46 份上游供体及 61 条映射。两枪的 MW19 帧数据和枪身分开登记。共享声音与骨架按用途引用。SVD 操作接触资料保持原位。
- 裸手按 V10 发布清单认定，旧包名不代表旧版。第一人称手套按实际装备表及两套角色配置核对。M4 手套试点不接入。瞄准依据实际代码分支，魔晶独立瞄具与第一人称苏式校准并存。
- `connections.json` 记录枪身、安装点、拾取、第三人称、AI、炮塔等代码入口。`shared.json` 记录实际手部、机瞄和特效路径。`import-data.json` 的历史导入字符串不能直接作为生产源。启动和画面验收不在本次范围内。

## 归档与复核

AKM 的魔晶外壳含 28 个正反面共用顶点的反向三角面。离线 Blender 编辑副本为这些面分出 84 个同位置顶点，保留全部 41,526 个三角面、角点顺序、材质及 UV。游戏包和捕获的 FBX 维持原拓扑。空设备导出未成功，最终使用队列的后台离屏模式。供制作的 AKM 备用枪声按完整包名与常用枪声分开。53 个现役包的旧导入路径由索引的 reimport 显式映射。UE 的历史导入字段未改动。

A762 的四份独立制作母版分别是 V2 整枪、电磁导轨、紫水晶与弹匣。机瞄采用完整 V2 母版内的 1,300 面前准星、1,932 面后照门。2026-12-09 较早的 Sights_Calibrated 不再作为生产源。Parts/Parts 根据最新母版、骨骼坐标和导出脚本生成 31 份零件流。检查时与已安装版本的生产文件逐件比对。RigReference 取回第四阶段的装配母版及本地骨架。Materials 还原附件需要的 28 条材质声明。第三阶段的 T_A762_RebuiltFinish 与 M_A762_UpperReceiver03 继续为 SVD、PSO-1、LMG201 等提供表面素材。

第十一轮的 7 份混合工程中，保留其中 4 份独立用途。前三阶段与第四阶段的各 22 条动作共计每份 22,000 条曲线和 4,477,000 个关键帧一致。仅替换旧阶段，第四阶段仍为安装基准。第十一轮换弹索引保留 14 项动作和 90 个关联文件，不再要求前三阶段存在。EX-01 的通过范围仅为现役 18 条挂件及握把映射未使用旧工程的四条失效贴图。旧工程维持原状。

F 盘 `FPSGAMEData/RetiredSources/待转存NAS/武器/自动步枪` 按整枪分开保存切换前档、当前母版、配套输入、逐项回读清单与恢复说明。用户后续自行转存 NAS。物理回执与人工清退记录位于 `FPSGAMEData/ArtProduction/StorageLayout/RifleCloseout-20261231-2105`。退役依据为每枪 change-set、move 和 DiskD、DiskF 清单。隔离前后输出分别见 Trial/Official、Draft/Live、FitsDraft/FitsLive 以及 AKM StockTrial/StockOfficial。目录门禁只读，无自动删除入口。
