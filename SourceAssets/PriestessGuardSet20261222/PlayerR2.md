# 密陵守卫重铠 · PlayerR2

> [本批清退与恢复](../Wardrobe20261226/Retirement.md)　阶段宿主和检测图已归档，历史路径用于按清单查找。

2026-12-26。[修前版本与五件套出处](PlayerR1.md) · [制作与复拍脚本](../../Tools/PriestessGuardSet/PlayerR2/) · [本机制作源](F:/FPSGAMEData/ArtProduction/SourceAssets/Characters/PriestessGuardSet20261222/PlayerR2/) · [保存与回退回执](F:/FPSGAMEData/ArtProduction/PriestessGuardSet20261222/PlayerR2/) · 同机位对照（已归档）

## 改动

- 每侧以肩、肘、腕的原生骨架位置和上衣内层截面确定袖口。上臂内侧做带回折的绗缝肩衬，前臂补圆头锁甲衬层。两段在肘杯下搭接，分别贴合上下臂。双手握点、动作文件与指甲片权重沿用原件。单侧增加 3,040 个 LOD0 三角面。
- 第一人称臂甲及护手改用适合该网格展开方式的可平铺钢面、暗钢、铜、皮革、绗缝布和锁甲。材质引用 `ArcaneTemplarSet20261202/Textures` 现有贴图，独立控制着色、粗糙度和循环采样。世界盔甲和领主仍使用原有图集。
- Kaitlin 的普通腿甲与靴型腿甲均按同侧膝、髋、踝拟合内衬，在大腿甲和上膝片内收，过渡带随甲片混合权重。保留原钢片、扣带、腰口和靴筒。深蹲时另由内侧活动搭接层承接膝杯上下两侧。两款分别制作三档 LOD，裤腰配对沿用已发布的对应款式。

## 逐组检查

修前和修后读回 UE 保存网格、骨架、权重、材质槽与 LOD。24 组代表性动作按每段 15 个时间点采样 37 段，另算 M4 空手握拳，共 556 个姿势。DW715 和 M1911 的左右独立版本各测其实际有效侧，其他 20 组分别测双侧，共 44 侧。现役三款弓和 Super 90 另按共用的 M4 骨架取样。旧 Bow 采用 ContactV9 自身的动作，旧 Super90 也单独取样。

腕口和前臂从腕到肘的骨轴取 62 个截面，每圈 72 个方向。袖口沿上臂骨轴，在半径 0.15、1、2、3、4 cm 处各取 72 个方向。未命中数按采样方向计数，同一个缺口会影响多个采样方向。详细结果在审图目录的 `Before/coverage.json`、`R2/coverage.json`、`R2/rigs.csv` 和 `R2/report.json`。数据验证的是近景网格在这些采样姿势下的覆盖情况。未执行完整游戏和联机测试。

独立机位图册（已归档） 收录 128 组角色和手臂原图、10 组单独膝甲对照。对比按相机位置、目标、FOV、动作资源与取样时间匹配。手臂独立观察机位隐藏武器；手枪按项目视模朝向，翻越和旧版弓、霜晶剑独立臂及旧 Super90 调整机位取景。未模拟实时镜头惯性、光学瞄具、左右手交换或布料连续解算。轴向检查仅计肩端前 34% 长度内的遮挡。

2026-12-26 本地接入 R2。正式 56 包，配置合并 118 处。三档网格均已保存，近景手臂 1,052 个侧别姿势的前臂未命中合计 2,425 → 0，袖筒轴向和腕口未命中均为 0。护手 24 组位置和权重数据与原版一致。女性 K3 腿甲两种穿法均有三档待机、慢跑和深蹲对照。

## 恢复与复拍

以工程根启动 PowerShell，将 `FPS_ART_PRODUCTION` 设为本机制作根，`PG_REVIEW` 设为审图批次。使用 [PlayerR1](PlayerR1.md) 的独立 NativeHost 与姿势求值模块。该宿主的 Content、Plugins、Shaders 是活动目录联接。主工程的 `Content/` 指向 `F:/FPSGAMEData/Content`。

1. `routes.py` 冻结修前表和包散列。`batch.ps1 -Stage capture -Version Before` 读回 24 组输入和原生姿势，`-Stage review` 拍摄修前帧。临时数据在 `Work/PriestessGuardSet20261222/PlayerR2/`。保留 Before 的原始配置，不能用当前穿戴表代替。
2. `tailor.py` 输出 Lining 与 Kaitlin 制作源。`batch.ps1 -Stage make -Version R2` 存包，保留原件。重新修改制作源时用新版本名。正式路径为 `/Game/Characters/ModularOutfit20260924/PriestessGuardSet20261222/PlayerR2/R2/` 下的 Arms、Legs 和 Surface。包名清单见 `R2_saved.json`。
3. 再用 `capture` 和 `review` 两个阶段指定 R2。`scan.py Before`、`scan.py R2` 计算对应网格与动作。`release.py R2` 核对相机和骨骼记录，`boards.ps1`、`overview.ps1` 和 `gallery.py R2` 按原帧排版。正式切换须在下方最后一次复拍之后执行 `release.py R2 --write`。
4. 首批 R2 膝甲后续增加活动接缝。复拍用 `batch.ps1 -Stage reframe -Version R2`，再执行 `-Stage flex -Version K3`，使用原相机记录重拍骨骼求值微差的视角。K3 是正式腿甲的子版本，来源为 `PlayerR2/K3/`，包位于 `/Game/Characters/ModularOutfit20260924/PriestessGuardSet20261222/PlayerR2/K3/Legs/Kaitlin/`。初版与 K2 中间版膝甲保留在各自的制作目录供工序恢复。完成最终拍摄后再运行 release、图表与写入步骤。
5. 复原时根据 `published.json` 的逐键记录，只对仍等于本次新值的字段恢复原值。保留并行修改和旧版包。共享材质、物品属性、裁剪、图册、背包挂点和玩家存档无改动。NAS 待备份。
