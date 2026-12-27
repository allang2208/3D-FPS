# 背带手工分级与展示模型 · Hand27

> [本批清退与恢复](Retirement.md)　阶段宿主和检测图已归档，历史路径用于按清单查找。

2026-12-27　[生产索引](../../Docs/Production/README.md) · [上一版 Close27](Close27.md) · 同机位审图（已归档） · [布线对照](F:/FPSGAMEData/ArtReviews/Wardrobe20261226/Carry/Hand27/topology.html) · [逐件数据](F:/FPSGAMEData/ArtReviews/Wardrobe20261226/Carry/Hand27/models.csv)

## 穿戴

背带承接 Close27 的 14 个单档特例。开拓者战术背包 9 份、特勤重载远征背包 4 份、简易斜挎包 1 份。其中 Jason 5 份、Kaitlin 9 份，各自使用对应上衣的版型。另一个体型的同款搭配已是三级，保持原包和材质。对照两种体型共 28 份搭配 × 三级 × 参考姿势、持枪和下蹲，共 252 组几何采样。原生背包组件 210 条穿戴组合均通过受力检查，分离包体的引用、位置、旋转、重力模式、当前与上一帧的受力参数和 Close27 相同。装配登记无缺项。穿戴渲染只覆盖本次改动的 14 份。

- [逐件截面设计](../../Tools/GarmentLab/Wardrobe20261226/Carry/hand_cut.py)按左右肩、胸带、腰封和斜带分别保留骨架弯折、扣件和受力过渡点，按差值插入支撑环，重接两档面片。保留 UV 接缝、硬边法线、原顶点骨权和颜色。近景面数不变，[13 份局部修形](../../Tools/GarmentLab/Wardrobe20261226/Carry/hand_relief.py)同步到中远景，另 1 份保留原近景。保留分离包体、骨架、重力场及装配逻辑。
- 三档合计 131,964 / 67,228 / 42,276 个三角面。14 份均是不同的装配选择，合计数用于比较资产量。三姿势按原截面坐标对应到新三角形，修后两档相对修后近景最大位移 3.68 毫米。该值用于比较 LOD 切换，不表示离衣物的间距。
- [原始采样](F:/FPSGAMEData/ArtReviews/Wardrobe20261226/Carry/Hand27/baseline.json)和[逐档采样](F:/FPSGAMEData/ArtReviews/Wardrobe20261226/Carry/Hand27/triangles.json)使用相同顶点与三角面中心坐标，按受力遮罩、高度与有效衣物轮廓筛选。近景估算内陷超过 2 毫米的点由 4,692 / 515,399 降到 2,850 / 515,264，中远景分别为 2,275 / 514,384、2,215 / 513,959。估算离面超过 3 厘米的点由 41,976 增至 47,502 / 48,608 / 48,402，包含扣件、悬跨和内外两层带面。另有[背带与衣裤三角面交线](F:/FPSGAMEData/ArtReviews/Wardrobe20261226/Carry/Hand27/cross.json)，每件按修前、修后近、中、远排序，单位厘米。交线包含内侧和遮挡处，不能当作可见穿模数。保留接触，并未覆盖连续动作的全部帧。

## 展示与同机位对照

[展示模型分类](F:/FPSGAMEData/ArtProduction/Wardrobe20261226/Carry/Hand27/display_classification.json)区分 18 个独立普通展示件、2 个沿用 Nanite 的展示件和 2 个与拾取共用的模型。仅改动前 18 个，保留可编辑高模、材质、碰撞与展示旋转，图标棚固定展示 LOD0。常规衣物三级，三只背包四级。本批保持背带骨骼蒙皮及原有 Nanite 状态。没有对骨骼背带强开 Nanite。

18 件展示 LOD0 总计 2,940,603 → 967,094 面，减少 67.11%。简易斜挎包 829,530 → 131,000，重装远征背包 192,294 → 78,100，开拓者战术背包 193,068 → 87,599，棕色皮革裤 614,594 → 115,999。18 件 LOD0 各坐标边界最大变化 0.9131 毫米。[各材质分段面积与重心](F:/FPSGAMEData/ArtReviews/Wardrobe20261226/Carry/Hand27/display.json)覆盖 57 档。蓝色法师长袍按实际宝石面片恢复宝石与内衬的分段，现代战术裤和手套提高远景预算保留缝线。

[机位和图像散列](F:/FPSGAMEData/ArtReviews/Wardrobe20261226/Carry/Hand27/cameras.json)记录背带 14 × 4 视角 × 3 档与展示件 18 × 2 视角，共 204 组。背带旧版只有一级，修后各档共用同机位的修前图。修前 92 张、修后 204 张。机位使用实际相机位置、注视点和视场角。受力取原生组件停稳后的参数。展示角度沿用图标棚配置，灯光使用衣柜拍摄场景。不同离屏批次的金属高光、阴影和发丝可能有细微差异。

分级降低了实际绘制的三角面数。可编辑包保留了来源几何。14 份背带的编辑器包由 19,289,574 字节变为 37,319,082 字节，18 份展示件由 118,468,133 字节变为 118,523,567 字节。原版背带另行保留，以上对比不代表清理磁盘、显存占用、烘焙大小或游戏帧耗。

### 正面补拍与最终图册

首轮跨进程正面图有 17 组因头发和反射变化触发差异提示。用 [hand_pair.py](../../Tools/GarmentLab/Wardrobe20261226/Carry/hand_pair.py) 在同一角色、同一姿势下仅更换背带，完成 [56 张正面实拍](F:/FPSGAMEData/ArtReviews/Wardrobe20261226/Carry/Hand27/Front/paired.json)。原图另存于 CrossProcess（已归档）。[最终报告](F:/FPSGAMEData/ArtReviews/Wardrobe20261226/Carry/Hand27/report.json)记录 204 组相机参数一致，全部画面均已解码，未再出现大面积差异提示。这项检查不判定细微穿插。另见 肩腰细节（已归档）、近景（已归档）和远景（已归档）。

## 回读和恢复

- [本批清单](F:/FPSGAMEData/ArtProduction/Wardrobe20261226/Carry/Hand27/published.json)记录逐包物理路径、版本、制作副本、备份和前后散列。[正式回读](F:/FPSGAMEData/ArtReviews/Wardrobe20261226/Carry/Hand27/cold.json)来自新 UE 进程的 32 份正式包，和[候选回读](F:/FPSGAMEData/ArtReviews/Wardrobe20261226/Carry/Hand27/verified.json)比对几何及背带颜色数据。[全部 210 条背带](F:/FPSGAMEData/ArtReviews/Wardrobe20261226/Carry/Hand27/harnesses.csv)依据当前装配和实际文件散列，未变的 196 件复用 Close27 的 UE 回读记录。
- [生产源及手工截面](F:/FPSGAMEData/ArtProduction/SourceAssets/Characters/Wardrobe20261226/Carry/Hand27/)与[工具](../../Tools/GarmentLab/Wardrobe20261226/Carry/)对应。用 hand_base.py 的基线记录定位输入，hand_cut.py、hand_relief.py、HandLod.cpp 重建背带，hand_stage.py、hand_host.ps1 与 hand_edit.py 在隔离的 GuardStage 宿主中制作。更新用新的版本目录和匹配的原始散列。不得把位移重复叠到现行模型。只采用 [selection.json](F:/FPSGAMEData/ArtProduction/Wardrobe20261226/Carry/Hand27/selection.json) 指定的版本，早期试制数据不用于发布。首轮未挂载的 R1 骨骼网格曾出现导入层级数组越界，已改为先分配三档模型再提交几何。R7 初次制作在保存完 8 份后强制清理临时对象时异常，后续不再对新复制的骨骼模型强制清理，换进程读取 8 份候选和 32 份正式包。
- 只替换 [patch.json](F:/FPSGAMEData/ArtProduction/Wardrobe20261226/Carry/Hand27/patch.json) 的 14 个 `world_mesh_by_shirt` 字段。首次接入使用 [14 条变更的回执](F:/FPSGAMEData/ArtProduction/Wardrobe20261226/Carry/Hand27/Pass1/transaction.json)。第二次按画面修形重拍 8 件，保留其余 6 件的 R4 包及 18 份展示包。[8 条修形事务](F:/FPSGAMEData/ArtProduction/Wardrobe20261226/Carry/Hand27/transaction.json)通过 Tools/PlayerBody/config_transaction.py 写入。旧背带原位保留。新包沿用 DefaultGame.ini 中对 /Game/Characters/BackpackFit20261024 的打包覆盖。恢复时仅在当前字段等于 new、旧包仍匹配 source 时按原字段回写 old。[受影响的登记](F:/FPSGAMEData/ArtProduction/Wardrobe20261226/Carry/Hand27/BackpackFit/affected.json)只把等于 replacement 的 14 条改回 previous。展示件原路径不变，只有当现行散列等于 final、备份散列等于 source 时才恢复对应 backup，遇后续变更保留现场并另行合并。
- 使用无界面 UE 5.8 命令行与固定机位离屏渲染。[穿戴及受力](F:/FPSGAMEData/ArtReviews/Wardrobe20261226/Carry/Hand27/contacts.json)按男女各 7 种背包 × 15 套上衣选择核对 210 条。未改游戏代码、装备数值、背包容量、掉落和网络协议。未启动交互式编辑器、PIE、联机对局或打包，也未做本轮 GPU 帧率实测。Close27 的网络结果仅属于当时版本。
