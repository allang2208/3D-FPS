# 宝箱蛇与碑影圣母交付记录

以本机正式工程的 UE 5.8 版本为准。游戏内使用 /Game/Monsters/MineZombies/ChestSerpent 和 /Game/Monsters/MineZombies/ShadowWidow。源文件根见 [制作索引](../../Production/README.md) 和 [资源恢复](../../AssetSetup.md)。本批涵盖两只怪物、F6、伪装与交互、技能与命中、灰色免疫提示、材质分段和骨骼 LOD 制作方法。

## 版本和源文件

| 功能 | 实际保留和恢复依赖 |
|---|---|
| 宝箱蛇 | ArtProduction/SourceAssets/Monsters/ChestSerpentMimic。原 GLB 和修复母版保留。V9 待机与行进、Bite_R2 两段咬击、V14 甩尾、V15 砸地、V16 闭箱、V17 骨骼网格、V18 显形分别对应不同输入。 |
| 圣母 | ArtProduction/SourceAssets/Monsters/ObeliskCourtLords/ShadowWidow。保留三视图、无衣原件、Fab 纹理及织物原料、V9 Maps、V10 版型和 V11 SW_Fitted 与 Export。衣袖内外层共用权重，袖根接布与袖身同步拟合。 |
| 施法 | Sundial V1 动作与 V2 图集、Suture V2、Veil V1 可编辑源与 V2 导出、Combat V3 火球及音频。最终运行逻辑在 Monsters/ShadowWidowLord.cpp 和 Shadow 系列头文件与内联文件。 |
| 重建 | 以现用导出文件、已保存的最终资产及当前制作母版为先。旧配方、早期导出和一次性审图工具可按隔离清单恢复。回滚旧宿主前先核对当前包和联接，禁止直接覆盖工作中的资产。 |

## 发布边界

Git 不含 UE 资产包、授权美术原件、Fab 下载、音频、编译产物、诊断图和本机测试宿主。[正式包清单](packages.json) 提供相对路径、字节数及 SHA-256。没有新增 NAS 快照。正式工程已接入共享预载及玩家命中结算。本轮测试均在本地代码基线上运行。

发布基线 fa42fb3bb153 的即时命中仍在 FPSGAMECharacter.cpp，F6 选择预载未包含本地的 MonsterPreloadRegistry。按该基线在对应射击入口和 F6 选择逻辑保留两只怪物的相关行为。远端基线缺少 ColdSteelPlayerHitSettlement.cpp，其通用命中结算包含其他系统，故仅随附[胸甲结算增量](ColdSteelPlayerHitSettlement.patch)。恢复配套的玩家命中系统后再按上下文合入。若已有 ResolveReport 调用则不要重复接入。当前提交不构成可独立运行的完整工程。制作工具使用本地输入及目录环境变量，诊断片段只用于隔离模块。

## 复测与清理

2026-12-20 至 21 的三进程回环 UDP 使用监听主机与两个客户端。最终三轮各有三名领主并发施法、两名玩家同时开箱，宝箱都只显形一次。两端约 354–359 毫秒延迟时侧射命中有效金结，第二个施法者仍能牵引。迟到样本在服务端施法 2.729 秒时收到，仍保留已完成的牵引。此前有过旧姿态误判和载入超时，已保留各轮回执。未覆盖公网、独立专服、丢包和完整关卡自主寻路。

保留近景 687,398 个三角面和 18 张 4K 纹理。绘制分段由 17 降至 7。RTX 3080 Ti、D3D12、1280 × 720 固定镜头最后一批三组逆晷裁影生成与提交 CPU 中位由 3.741 降到 0.656 毫秒，绘制调用从 595 降至 325。GPU 中位由 4.576 到 4.627 毫秒，三体静止同屏 GPU 最后一批变慢，尚无稳定 GPU 提速的结论。

2026-12-21 已隔离 13,155 项，47,687,759,188 字节。同盘移动，未计为释放空间。D 盘工程及 F 盘 FPSGAMEData 根下分别使用 trash/LordsWrap20261221。原路径与散列记录位于 F:/FPSGAMEData/ArtProduction/StorageLayout/LordsWrap20261221。主清单与 Supplement 补充清单各有 moved.jsonl、summary.json 和 retire.py。恢复时先按清单确认目标无冲突，按需使用各自的 --restore 参数。已存在不同内容会跳过。未触碰主工程缓存、其余任务、共享目录联接或正式 Content。
