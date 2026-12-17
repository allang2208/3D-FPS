# 树篱迷宫与共享水体收尾 · 2026-12-17

## 范围与结论

本批基于 V53、ClearwaterV2、雨天水面和 GardenWeather。迷宫和圣泉的 35 个网格已经原路径发布，生产文件哈希与隔离工程回读文件一致。[FPSGAMEEditor 构建成功](../../../Saved/BuildEditor/build-20261217-232152.log)，本批模块时间为 23:17:25，8 个相关源码文件均无过期项。`BUILD_EXIT=0`、`STALE=0`、`runtime_tested=false`、`network_tested=false`。本轮未启动游戏、双机联机、独立服务器或打包。性能结论限于资产预算和代码路径。

- [汇总](F:/FPSGAMEData/ArtProduction/HedgeWaterCloseout/20261217/summary.json) · [网格明细](F:/FPSGAMEData/ArtProduction/HedgeWaterCloseout/20261217/meshes.csv) · [纹理明细](F:/FPSGAMEData/ArtProduction/HedgeWaterCloseout/20261217/textures.csv) · [生成与碰撞记录](F:/FPSGAMEData/ArtProduction/HedgeWaterCloseout/20261217/seeds-fixed.json)
- UE 无界面回读共 611 个静态网格，包含旧版和共享依赖。正式统计限于 `/Game/Dungeons/HedgeMaze/` 与 `/Game/Fluids/ClearwaterV2/`。核对目录配置、固定关卡和专项引用得到 217 个，其中 41 个 Nanite、148 个多级传统 LOD、28 个单级。固定关卡和本次生成器组件中实际出现 181 个，未将事件子 Actor 的全部外部依赖计入该数。
- 512 组布局求解（73000–73511）均连通且无重叠。36 个不同种子（73109–73144）和一次 73109 重建，共 37 次。每次均有 6 个不同主题，T1–T6 分别覆盖左、中、右每路两个位置。重复种子的主题位置一致。T3 台阶和池底 5,772 次简单、复杂射线与胶囊查询无异常。该范围不含真人行走、实际传送或视角下的穿模验收。

## 联机与水体

- 修复[迷宫生成器](../../../Source/FPSGAME/Dungeons/HedgeMazeDungeonGenerator.cpp)在种子复制回调中误清除客户端已收到的隐藏首领通关状态的问题。首包在 BeginPlay 前到达时延后生成。服务器在新布局求解成功后才替换旧布局并更新种子，客户端不能单独换成不同种子。铁闸、宝箱及事件解锁仍由服务器裁决。
- [本地视角](../../../Source/FPSGAME/Water/WaterLocalView.h)供圣泉、接触波纹、河流、脚步和调试传送使用。监听服务器不借用远端玩家的相机。[尾流分配](../../../Source/FPSGAME/WorldGeneration/RiverPilotFXSubsystem.cpp)保留本地玩家主位，其余三位限量分配，避免近处[脚步](../../../Source/FPSGAME/Movement/FPSFootstepAudioComponent.cpp)与涉水检测重复触发。服务端跳过无用的表现更新，保留生成和碰撞。
- 雨量、湿度、风和时钟沿用已有天气同步。水滴和波纹在各端本地生成，单个水花的随机形态允许不同。本批未增加逐滴复制。

## 网格与性能

| 实际记录的网格 | 数量 | 处理 |
|---|---:|---|
| Nanite | 28 | 凉亭、日晷、喷泉、藤蔓拱门等高面数网格，核对材质和替换材质兼容性 |
| 传统三至四级 LOD | 133 | 62 个三级、71 个四级，含动态水面和需要保留特殊着色的构件 |
| 传统单级 | 20 | 17 个 12–552 三角面的简单构件，另有 3 个连续可行走地面，分别为 996、1,032 和 4,992 三角面 |

本批为 29 个模型补齐三级 LOD，其中 6 个隐藏通道视差材质构件和 1 个动态落叶网格从 Nanite 改为传统 LOD。另 6 个极低面数结构件关闭 Nanite。保留原始近景面数、材质槽、碰撞模式、简单碰撞数量与碰撞 LOD。树叶 40 米近景策略未下调。248 个材质和 368 张纹理纳入回读，未发现强制常驻的 2K 及以上纹理。材质及流送设置不能代表 GPU 峰值开销。

| 三角面 | 近 | 中 | 远 |
|---|---:|---:|---:|
| T3 池面 | 51,200 | 12,800 | 3,200 |
| T3 上盆 | 6,272 | 1,568 | 392 |
| 出水水柱 | 19,884 | 2,808 | 1,026 |
| T3 台阶 | 89,764 | 62,834 | 37,700 |
| 隐藏石门衔接墙 | 8,412 | 5,300 | 2,944 |

[此前双样板记录](F:/FPSGAMEData/ArtReviews/ClearwaterV2/20261217/metrics.json)每组 432 帧，整帧 GPU 中位数圣泉 9.43 → 9.74 ms，溪流 13.64 → 13.53 ms。该样板早于雨天推广和本轮 LOD 调整，不代表本版性能。月光凉亭（源模型约 13 万面）及 T1 五件破损掩体沿用复杂碰撞，保留拱门通行与射击缺口。若物理查询成为瓶颈，优先做分段碰撞代理。

## 尚待实机确认

1. 主机击杀隐藏首领，客机迟加入、掉线重连，再换种子。对照主题房、石门、宝库锁及领取状态。
2. 主客机同时在 T3 和丘陵溪流涉水、射击，切换晴雨。检查各自视角的尾流、脚步、水花和湿润过渡，另看独立服务器。
3. 雨天沿密集树篱跨越 40 米分级线，比较同机位帧耗、显存与遮罩过绘。在凉亭和 T1 掩体附近复核胶囊与射线开销。

## 制作与恢复

- [本批工作记录](F:/FPSGAMEData/ArtProduction/HedgeWaterCloseout/20261217/)包含前后回读、[发布哈希](F:/FPSGAMEData/ArtProduction/HedgeWaterCloseout/20261217/published.json)及[原件](F:/FPSGAMEData/ArtProduction/HedgeWaterCloseout/20261217/Before/)。已退役的隔离工程原路径为 `Work/HedgeWaterCloseout/Stage`，不作为正式源。NAS 待备份。
- [水面与水柱的 6 个 FBX](F:/FPSGAMEData/ArtProduction/SourceAssets/HedgeWaterCloseout/20261217/Meshes/)由 [water_lods.py](water_lods.py) 制作。[mesh_policy.py](mesh_policy.py) 供 PlanA24、40、41、46、49、52、53、HiddenPassage 与 ClearwaterV2 的导入脚本复用。重建时保留上述源目录，或设置 `FPS_HEDGE_LOD_SOURCE` 指向含 Meshes 的根目录。
- 恢复时逐项核对当前文件与发布哈希，仅对仍匹配的网格从 Before 按原相对路径还原。源码和导入器按本批差异合并回退，新头文件和策略模块在无引用后再处理。Before 包含只读参考文件，禁止整目录覆盖后续工作。重新构建 FPSGAMEEditor。

[发布与清退记录](../../../Docs/Publication/HedgeGardenWater_20261217/README.md)列出归档清单、快照与补丁使用范围。
