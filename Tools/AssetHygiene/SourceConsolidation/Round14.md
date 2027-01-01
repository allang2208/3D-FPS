# 第十四轮 · AKM 与 A762 握弹匣

2026-12-31 · B-01 · `Retirement-20261231-1733`

## 当前制作入口

[正式索引](../../../SourceAssets/ProductionMasters_20261228/Editions/RifleMagazineGrip20260922.json) 只登记 30 份 [IndexClearanceV4 母版](../../../SourceAssets/RifleMagazineGrip20260922/IndexClearanceV4/)。[production.json](../../../SourceAssets/RifleMagazineGrip20260922/IndexClearanceV4/production.json) 按武器、弹匣、握把、换弹类型登记相对路径、帧范围、采样率和输入 SHA-256。AKM 有普通和扩容两套，各 10 段。A762 两种弹匣共用 10 段。AKM 扩容原厂的两段以 240 Hz 采样，其余 28 段为 120 Hz。均用原生骨架。

在工程根用 Python 3.11、NumPy、SciPy、项目现有的 Blender 5.1.2 和重建工具依赖执行。取全新的 Work 子目录名。

```powershell
$job = 'Grip_' + (Get-Date -Format 'yyyyMMdd_HHmmss')
python -B -X utf8 Tools/AssetHygiene/SourceConsolidation/Round14/export_current.py $job
```

结果在 `Work/<任务名>/Artifacts/{IndexClearanceV4,Thumb4}` 及该次 Work 副本的 A762 左手、右手和药水目录。只在副本生成。FBX 时间戳和对象 ID 会随导出改变，比较时按骨骼和通道对齐采样数据。修改认可母版或标定时，连同索引、输入清单、配方及下游一起更新并重新封存。本批一次性盘点、归档、切换及证明工具只用于本批证据，不能重放到下次任务。

## 依赖与保留

| 使用方 | 本批处理 |
|---|---|
| V4 制作 | 以各认可工程内已有的食指修正前动作层为起点，在内存中移除成品动作，重算三节食指通道，核对所有关键帧再导出。内置动作层名中的 FingerContactV3 是 Blender 数据块名。V4 的 Inputs 仅收录起始手型、扩容弹匣表面及 A762 左臂解算函数。拟合用已认可参数重算，不重新选择手型。|
| A762 | 左手支撑直接引用提取出的解算函数，右手拉机柄接左手结果。保留两份 Working 工程、ASH12 姿态标定、标准与扩容共用规则。拇指修正独立保留在 AKMA762GripTwist20260925/v4。|
| SVD | 保留根目录 fit_input.json、V4 手型、A762 右手的 reference_poses.json 和 fitted_contact.json。SVD 的手型、接触矩阵和 19 个手指姿态分别核对。SVD 文档与 fit_hand.py 的 thumb_reference 记录 V2 方法出处，不打开该脚本。|
| 药水编辑参考 | author_left_hand.py 改读 AKM 标准原厂 V4 第 0 帧，100 根骨骼矩阵一致。原脚本与新脚本用现行 JSON 各生成红蓝药水，关键帧相同。原有两份编辑参考没有重烘最后两次握姿参数更新，原样保留。运行时以 potion_use_motion.json 为准。|
| 其他消费者 | 根目录 read_sources.py 和 import_animations.py 仍为共用模板。第九轮 46 份供体、61 条复用关系和第十一轮跨枪记录保留。核对 AKM 36、A762 34、SVD 64 个现役包及骨架。未发布 UE 资产，未运行编辑器、PIE、游戏或联机测试。|

## 证据与恢复

- [F 盘证据](F:/FPSGAMEData/ArtProduction/StorageLayout/Retirement-20261231-1733/RifleGrip/) 内的 links-before / links-after 是实际消费者快照。control.json 单独记录旧路径对照。历史回执保留原始字段，当前制作不按其中的 previous_blend 或 source 回退。
- 用 105 项声明输入各从空目录生产一次。核对原始输入散列、35 份直接场景的外链、运行时实际读取路径和原生库。生产时不装入 V1–V3 的外部旧工程、旧导出、Y 盘或上轮 Work。Trial1 和 Released 分别对应候选目录、正式索引重取。每次导出 70 份 FBX，逐骨骼比较通道、时间、数值及频率，覆盖 63,630 条曲线、31,360,500 个采样值。各阶段结果以同名 JSON 和 -reads.json 为准。
- [Y 盘恢复批次](Y:/备份/FPSGAME_Retirement-20261231_1733/RifleGrip/) 的 Originals.zip 含迁移前整个握弹匣制作目录、旧索引、配方和共用输入，路径相对 SourceAssets。Inputs.zip 含跨枪、药水、工具及正式包基线。Master.zip 含新入口、独立生产需要的母版、共享输入、工具和证据。分别对照 manifest、inputs-manifest、master-manifest 与对应 verified.json 的整包及逐项散列。
- 恢复时先在新目录解包。旧版按两张原始清单的 path 追溯物理位置。新版按 Master 包内的工程相对路径恢复，Evidence 只作凭据。生成副本时用生产清单的 source 映射修正版 AssaultRifle 骨架，保留公共 Manny 骨架及纹理。不得把修正版覆盖回供应商原件。隔离前位置见 switched.json。仅按项恢复并先保护并行改动。
- [完成回执](F:/FPSGAMEData/ArtProduction/StorageLayout/Retirement-20261231-1733/completed.json) 按 NTFS 分配量扣除新版文件、本轮工具、说明与回执，排除临时重建副本和无关磁盘变化。
