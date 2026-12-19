# 四款手枪、Gunplay 与装备视角发布记录

[制作索引](../../Production/README.md) · [本地收尾和资产回读](../../../Tools/PistolNetCloseout_20261219/README.md) · [路径和配置清单](inventory.json)

## 范围与基线

2026-12-19。开发工程 D:/FPS3D/FPSGAME，Content 联接到 F:/FPSGAMEData/Content。1911 使用夜鹰外观和动作，Pit Viper 保留枪身及配件，沙鹰使用 R13 检视，G18 保留自身模型和弹鼓并适配 X13 R2。手枪单持、左右手组合、跨视角弹匣、近战接触和震动，以及 16 支长枪的动态后坐力标定见本批制作脚本和本地版本记录。

- 发布以前的 origin/main 为 4a68871f5efbd11d744eaa11829c06935555138d。开发目录的 main 落后 84 个提交且已有并行暂存，使用临时分离 HEAD 和独立索引，未改写主工程索引。
- 本次为按范围发布。独立模型路径、动作和音效选择、Gunplay 标定、第三人称手枪与掉匣、物品和装配、角色映射、旧档转换、打包目录等进入 Source、Content/ColdSteelData 和 Config。制作脚本在 Tools。只合并本轮数据项，枪口、仓库、其他武器与同期左轮修改不在范围内。
- **远端是部分接入。** 远端仍有单文件 FPSGAMECharacter.cpp，本地已拆出输入、相机、开火、动作与联网结算等单元，且依赖远端没有的预载和共用音频系统。旧版加载入口按远端布局移植。不能直接应用的消费端代码按下述方式保留。拉取本提交无法单独还原本地游戏。
- 本地 FPSGAMEEditor 2026-12-19 14:23:25 版本已编译。此前本地 NullRHI 检查记录了 80 个视角采样和 36 个时点与分支条件。Git 整理只核对差异、回执、重建哈希、路径和配置，未编译远端组合，未运行游戏、网络或性能测试。

## 共享源码恢复

1. [消费端补丁](Integration/consumer-edits.json)含 23 份以本次提交文件为底的编辑，涉及双持、混搭、近战和工具入口。[拆分源码补丁](Integration/split-edits.json)按 22 个批次保留 92 份基于各自 Before 的修改。不同批次可能涉及同一文件，不能依列表顺序整批覆盖。
2. [离线重建工具](Integration/replay.py)的参数为批次、工程内文件路径、基线根目录和新输出文件。批次 publication 对应本次 Git 树，其余批次需要各自的 Before 源文件。校验双方 SHA-256，统一以 UTF-8 与 LF 计算，只新建输出，不覆盖目标。115 项已从对应基线逐项重建核对。存在同名文件的多个版本时，依据注册批次和实际依赖合并。
3. [拆分位置摘录](Integration/active-context.json)标记手枪与标定相关的局部代码，仅作合并定位。整文件哈希针对当时的本地源码，局部摘录不能直接替代整个文件。联机命中结算、角色输入、双持和镜头的联动仍需匹配的本地工程版本。
4. 制作原件、使用许可未核准的资源、GMA/MDL、UE 包、音视频、作者模型、二进制、日志、缓存和 trash 全部留在本机。本次移植依赖本地合法提供的素材。暂未新增 NAS 备份。

## 可恢复归档

按原相对路径分盘移动共 15,221 个文件，71,232,393,253 字节。D:/FPS3D/FPSGAME/trash/PistolPublication_20261219 和 F:/FPSGAMEData/trash/PistolPublication_20261219 各保留同一份逐文件 trash-manifest.json，另存 F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/PistolPublication_20261219。旧预览链接以清单的 src 和 dst 对照为准。桌面 v_decho.mdl 已与原包对应成员逐字节比对，只归档导出副本。保留共享预览背景、后续重建读取的输入、编辑母版、有效正式资产、不同版本及回滚包。归档可逆，不代表释放磁盘空间。

正式制作源见 F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons 下 DesertEagleArt20261216、NightjarN9_20261217、PistolFamily_20261217、PitViperV2_20261218、ViperSlideRear_20261218、G18X13_Game_R2_20261218 等批次。联机和落匣恢复版在 F:/FPSGAMEData/ArtProduction/PistolNetCloseout_20261219 下的 Before、Release、Recipe 和 Receipts，使用时只按差异恢复。临时发布索引与比对副本另行归档，不计入上述制作文件数量。
