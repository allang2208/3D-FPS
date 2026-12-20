# 赐福激光镭射 BL-01 · 成品模型 R2

后续 [游戏接入 R3](../Game_R3/README.md) 已使用本批 B 款成品。下文及原始清单中的未接入状态描述 R2 建模交付当时的范围。

2026-12-19。采用 [R1b 的 B 款切角工业字](../README.md) 和原单孔琥珀镜头。制作范围为 Blender 母版、4K 贴图、距离分级、逐枪适配及成品渲染。未替换游戏内赐福款，未改变光效、枪匠选项和玩法。金色流丝由游戏的原特效提供，成品图只显示实体和镜片发光。

## 成品与恢复

- [PBR 分件母版](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/BlessedLaser_20261219/Model_R2/BL01_Master.blend) 默认显示 01 集合，02–04 是单网格三档，05 收录高模。另有 [高模原件](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/BlessedLaser_20261219/Model_R2/BL01_High.blend)。
- [逐枪装配库](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/BlessedLaser_20261219/Model_R2/BL01_Fitted.blend) 和 [147 个 FBX](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/BlessedLaser_20261219/Model_R2/FBX/) 按 [装配清单](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/BlessedLaser_20261219/Model_R2/BL01_manifest.json) 选用，一次显示一个集合。LOD0 包含 Emitter 和 AimGuide，LOD1、LOD2 同原点。装配库带独立枪型位置，母版居中展示。
- [4K 图集](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/BlessedLaser_20261219/Model_R2/Textures/) 和 Blender 文件用相对路径关联。BaseColor、Emissive 为 sRGB，发光强度 22，只有镜组使用发光。NormalGL 为 Blender 正 Y，NormalDX 为 UE 负 Y，二选一。ORM 以 RGB 依次存放环境遮蔽、粗糙度和金属度，另有单通道版本。Height16 是微表面高度。ShellMask 用于 715 聚合物外壳，MaterialID 用于区域重制。AO 采用高模装配半分辨率半球采样后滤波至 4K。
- [六个成品机位](F:/FPSGAMEData/ArtReviews/Weapons/BlessedLaser_20261219/Model_R2_4K/) 从保存的母版直接出图，使用 01 集合。无概念光束、无高模叠加、无 UE 运行画面。
- 项目路径为 `Tools/Weapons/BlessedLaser_20261219/Model_R2`，工作目录 `Work/BlessedLaser_20261219/Model_R2`。R1 与 R1b 单独保留。NAS 待备份。

## 结构与装配

长枪版长度约 84.9 mm。主体高模 415,866 三角面。近、中、远三档为 63,888、27,916、12,112 三角面，异形接触面另计。每个装配一套材质。八角前罩、琥珀镜片、32 道日芒、实体沉孔、滚花轮、8 条顶键凸筋和 9 条尾键凸筋保留立体形体，细标记和铭牌从高模转印。UV0_PBR 对圆周与斜面分别展开并嵌套，主体 UV 三角形面积约为整图的 69.75%，每侧预留 5 px，底部 232 px 留给独立装配件。

使用 [上次的枪体与握把几何](F:/FPSGAMEData/ArtProduction/RedLaser_20261219/Game_R4/Rails/) 重新计算 20 支枪、30 种开放枪身配置、49 个挂位，涵盖 224 个前握把组合。15 处用原夹座直接贴合，34 处补贴合短垫。M16A2、AKM 现代枪身单独换算赐福款与红色款的底座中心差。适配依据是 R4 采集的待机姿态，未验证装填、运动、前握手指、联机或游戏帧耗。

## 脚本顺序

### 红色镭射字样 R5

[RL-01 母版与同 UV 贴图](F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/RedLaser_20261219/Model_R5/) 采用同一切角字形，沿用原型号与序列号。游戏内仍使用 [R4 的 49 个安装版本](../../RedLaser_20261219/Game_R4/README.md)。[改字源](red_plate.py) 从 BakeSource 中的 R3 高模、原有 UV 与切线生成 R5 高模，复用红色款 transfer.py 和 finish.py 后由 [red_save.py](red_save.py) 写入新母版。工作目录为 `Work/RedLaser_20261219/Model_R5/`。

[后台制包](red_stage.ps1) 与 [定向发布](red_publish.ps1) 只将 BaseColor、NormalDX、ORM 和 ShellMask 四个包写到原 `/Game/Weapons/TacticalDevices20260913/RL01_R4/Textures` 路径，未改自发光、网格、安装或武器逻辑。[发布回执](F:/FPSGAMEData/ArtProduction/RedLaser_20261219/Lettering_R5/lettering.json) 记录替换前后散列及 [原版包](F:/FPSGAMEData/ArtProduction/RedLaser_20261219/Lettering_R5/Before/)。未进行游戏测试。

### 赐福镭射成品 R2

[高低模](bl_model.py) → [UV](gold_uv.py) → [Mikk 切线](../../RedLaser_20261219/tangents.py) → [高模投射与 AO](../../RedLaser_20261219/transfer.py) → [4K 材质](gold_finish.py) → [母版与距离分级](bl_master.py) → [安装位置](bl_mounts.py) → [适配件导出](bl_fitted.py)。Blender 脚本为 bl_model、tangents、bl_master、bl_fitted，使用 Blender 5.1 后台模式。其余用系统 Python 3.11，复用 [红色款工具与依赖](../../RedLaser_20261219/Model_R3.md)。两个参数依次为新源批次与工作目录，Blender 参数放在双短横线之后。隔离重制可用 RL01_CAPTURE 指定原取样目录的上一级。仅按要求渲染时调用 [成品摄影脚本](render_finished.py)，第二参数为审图目录。
