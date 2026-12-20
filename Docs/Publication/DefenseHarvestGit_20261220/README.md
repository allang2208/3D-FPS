# 村庄守备、工坊与丘陵采集

2026-12-20 · [制作索引](../../Production/README.md) · [发布路径清单](inventory.json) · [可逆归档统计](cleanup-summary.json)

## 使用范围

开发工程为 FPSGAME，目标为 UE 5.8 的 FPSGAMEEditor Win64 Development。本次以 GitHub main 的 `3a0cebe32e7236dc40c15eda0f9a71aee3f1f8c7` 为基础。开发目录含其他工作的暂存和未暂存内容，原分支落后 86 个提交。本次使用同一仓库的临时工作树和独立索引，只发布本次范围。

- [十二芯探照灯](../../../Tools/Items/Searchlight12/README.md) 包含建模、分件和材质配方。基础照明开角 60°、距离 50 米，搜索范围 360°。按密度瞄准，待机回正。标记从 4% 提升到 20%，多个来源取最高值。
- [工坊报价](../../UI/defense-workshop-prices-20261219.md) 与[付款检查](../../UI/defense-workshop-audit-20261219.md) 覆盖工程材料、灵魂、正式玩家档案与全村等级。15 级项目在第 5、10、15 级分别消耗 1、2、3 包。两种物品表堆叠键都改为 5。取油冷却按锅共享，初始 20 秒，每级减 2 秒，最高 5 级。
- [机枪塔](../../Production/SmartTurretWeaponSync20261218.md)、[补基](../../Production/VillageDefenseFoundations20261217.md)和[交互卡片](../../UI/village-defense-actions-plan-20261217.md) 包括同枪音效、传奇曳光、拆除者返枪、承重坍塌及按地形补基。损毁与连带掉落使用地面账本。
- [Direct3D-V3 1.1](../../../Tools/Direct3DPipeline/README.md) 保留单图和多视图，包含自建 Colab 笔记本、构建脚本、客户端和 MIT 扩展。自行配置个人 Drive、访问许可及 Colab Secret。没有上传私人云盘链接、令牌、模型权重、生成素材或用户参考图。
- [花岗岩](../../../Tools/Production/GraniteHarvest/README.md)、[采石及图鉴](../../../Tools/Production/RiverHarvest/README.md)、[碎裂与音效](../../../Tools/Production/StoneBreakDust/README.md) 和[模型回读](../../../Tools/Production/DefenseHarvestCloseout/README.md) 包含 4 种花岗岩、7 种水岸石头、尺寸与产量、采石表现及模型制作脚本。普通敲击只选 B 和 C，采尽只选四款碎裂之一。

## Git 与完整工程的差异

本仓库按功能分批发布。公开主线仍有旧版角色和地图宿主，缺少开发机的部分拆分单元、存档接口与私有资产。可直接合并的源文件与配置放在标准路径。依赖新版宿主的机枪塔、工坊界面、补基、交易保护及采集同步变更留在[配套补丁](Integration/split-host.patch)。同一源文件可能先有兼容主线的部分，再有补丁中的后续部分。对照[共用宿主接入片段](Integration/consumers.md) 合并涉及其他功能的公共文件，避免覆盖同文件中的并行修改。

此补丁基于本次提交中的标准路径，适用于集成评审。先在单独的集成分支核对基线，再运行以下只读预检。

```shell
git apply --check --whitespace=error-all Docs/Publication/DefenseHarvestGit_20261220/Integration/split-host.patch
```

需要具有匹配版本的宿主，尤其是 ColdSteelSaveSlots、FPSGAMECharacterRuntimePrivate、ForestStaticTreeHarvest、VillageSiegeRoutes、VoxelSupportRegion、武器与背包运行时以及村庄加载流程。仅应用补丁无法补齐全部依赖。主线和补丁的组合没有单独构建。正式 Content、UE 包、音视频、Blender 与 FBX 原件、第三方资源、编译缓存及测试存档均不随源码分发。请按 [资产恢复说明](../../AssetSetup.md) 配齐本地库。

## 本地依据

- 完整开发工程的 FPSGAMEEditor 构建成功。独立 UE 宿主工坊检查 41 项、城防检查 215 项、界面检查 32 项通过。石门检查区分墙面替换和端面连接，并核对闸门及手柄的相对位置。
- 离线测试包含 65,540 次音效接收、多人再生距离边界及枪械转移守恒。测试使用模拟输入、独立档案或模拟控制器，未进行真实多人弱网和实机 GPU 计时。
- 静态网格 132 个，69 个 Nanite、32 个多级 LOD、31 个单级常规网格。11 种采集岩石都开启 Nanite。透明罩及活动件保留适用的分级。三角面回读不代表真实帧率。

## 整理与恢复

本批将 2,493 项、2,603,700,039 字节移入 D 和 F 各自的 `trash/DefenseHarvestGit_20261220/`。同盘移动没有释放空间。含检测图、GIF、一次性试听、旧导出和临时工作副本。正式资产、回退源、作业参数、可编辑模型及当前图鉴表保留。候选 D、E 仍为可选设计。临时发布工作区另记回执。

本机逐文件清单在 `ArtProduction/HillsForestPath/DefenseHarvestGit_20261220/restore.json`，列出原位置、归档位置、哈希、理由和保留项。恢复前确认目标位置空闲、源文件不存在且归档散列匹配。隔离宿主的外部目录联接未移动，勿沿联接清理主工程。NAS 待备份。
