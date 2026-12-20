# 城防地基与机枪塔面板修复 · 2026-12-17

## 机枪塔面板

20 时 35 分的 [Slate 绘制记录](../../Saved/Crashes/UECC-Windows-315A86504E4F198AF447EA95BE7DC4F6_0001/Slate.txt) 指向机枪塔候选列表的 SImage。旧代码将图标系统临时缓存内的画刷地址长期交给控件，缓存扩容或淘汰时地址可能失效。已装枪卡片使用了同一种方式。

[缩略图控件](../../Source/FPSGAME/UI/SmartTurretThumbnail.cpp) 独立持有画刷和贴图强引用。优先使用实时图标，尚未就绪时沿用目录图或枪种文字。按完整配方接收就绪通知，更新对应控件。控件退出时解绑。保留原有 [装载管理面板](../../Source/FPSGAME/UI/SSmartTurretDrawer.cpp) 布局和物品交互。

## 地基设计

在 [城防放置](../../Source/FPSGAME/Building/VoxelBuildWorldPrefab.cpp) 中以旋转后的实际支点采样村庄地面和景观碰撞。自由放置的石阶、塔楼和可落地器械以支点最高处找平。吸附建筑保留原接口，墙体和城门保留原来的墙线与门槛标高。仅把露出的缺口向下补足，底缘再埋入地面约 8 厘米。预览使用半透明块显示范围，正式落地后生成带错缝和倒角的石砌面。

| 对象 | 支点与边界 |
| --- | --- |
| 城墙石阶 | 以两段不同长度的梯身构成 L 形支撑，保留左侧入口和原踏步。第一阶外的落差上限 16 厘米。 |
| 石砌高塔楼 | 只覆盖底部 9.2 米见方的墙脚，避开屋檐投影。检查门前落差，上限 22 厘米。 |
| 高墙、围墙、石城门、木门 | 沿用已有埋深。墙体随门洞裁切，城门只支撑两侧门墩或门柱，门道保持通行。门槛落差上限 18 厘米。 |
| 投石机、弩炮、机枪塔、热油锅、探照灯 | 依底梁和底座生成，允许的地面高差分别为 48、32、32、32、12 厘米。屋顶和人工平台走原承重校验。 |
| 符文引雷塔 | 保留塔顶或石城门平台要求，不向地面延伸。 |

- [地形求解](../../Source/FPSGAME/Building/VillageDefenseFoundation.cpp) 沿用六层地基上限 120 厘米。支点不完整、高差超限、坡度过大或石基被占用时拒绝新建。瞄准同一点时短时复用采样结果，确认建造时服务端重新取样。
- [预览](../../Source/FPSGAME/Building/VoxelBuildPreview.cpp) 与 [瞄准位置](../../Source/FPSGAME/Building/VoxelBuildTarget.cpp) 采用放置方案的标高。地基使用独立碰撞盒，不提供新的可挂载面。拆除、损毁与维修跟随原设施生命周期，门扇损坏时保留门墩支撑。
- [石基生成与同步](../../Source/FPSGAME/WorldGeneration/VillageDefenseFoundationMesh.cpp) 只复制支点盒的本地角点。材质沿用 `/Game/WorldGeneration/TemperateHills/OldChapel/Materials/M_ChapelFooting`，不修改共享资产或地形。读档保留原有建筑位置，不强制移动旧建筑或在过深沟谷加柱。
- 本批适用于村庄城防建造目录，不改普通家具、生产建筑或地图预制城防。未启动游戏或进行实机画面、联机验收。
- [初版 FPSGAMEEditor Win64 Development 构建记录](../../Saved/BuildEditor/defense-foundation-20261217-205630.log) 显示生成头文件刷新后完成编译与链接。初版只复制地基角点，存档方式已由下列第二版更新。

## 第二版 · 客机回调、拆毁清理和读档恢复

| 情形 | 实现 |
| --- | --- |
| 客机打开机枪塔 | [控制器](../../Source/FPSGAME/FPSGAMEPlayerController.cpp) 校验面板编号和角色。旧面板的关闭回调或装卸回执不再作用于新面板。 |
| 客机同步背包或装卸 | [枪械列表](../../Source/FPSGAME/UI/SSmartTurretDrawer.cpp) 按值保留本次展示的枪械数据，将同步通知合并到下一帧。面板主图和缩略图各自保留画刷与贴图。候选行消失后，异步通知不能重建该行。 |
| 拆除、承重失效、联机快照替换 | [承载物](../../Source/FPSGAME/Building/VoxelBuildPrefabActor.cpp) 和 [设施本体](../../Source/FPSGAME/WorldGeneration/VillageDefenseSection.cpp) 均可执行清理。撤销延迟任务与材质请求，销毁地基组件及碰撞。空快照会移除旧几何。 |
| 设施被击毁后修复 | 普通设施移除实体石基，保留尺寸。修复前检查人员是否占位，成功后再生成。门扇损毁时两侧承重门墩仍存在，保留对应支撑，整门拆除一并清理。 |
| 存档、断线重连、建筑回滚 | [VBX v22](../../Source/FPSGAME/Building/VoxelBuildPersistence.cpp) 按构件保存局部支点盒，精度 1 毫米。明确区分无需填充、已补石基和待恢复三种情况。主机按保存值复原，客机接收同一份角点。 |
| v21 及更早的存档 | 旧记录没有石基数据。主机等地表准备后重新采样，地形碰撞缺失或暂时被占用时延长重试间隔。坡度或高差不安全时不强行补柱。已恢复的尺寸写入[下次正常保存的快照](../../Source/FPSGAME/Building/VoxelBuildWorldSave.cpp)。首次正常覆盖旧 VBX 文件前，在原文件旁保留 `.pre-defense-v22` 副本。 |

联机所有端需使用同一版程序。[第二版 FPSGAMEEditor 构建记录](../../Saved/BuildEditor/defense-foundation-20261217-214106.log) 显示 398 项完成，编译与链接成功。排查依据为源码及本机已有崩溃记录。没有修复后的双机开关面板、连续拆毁或读档实测结果。
