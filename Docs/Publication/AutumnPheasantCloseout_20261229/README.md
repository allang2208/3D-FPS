# 725 秋林飞雉与通用 QR 发布记录

2026-12-29 · AutumnPheasantCloseout_20261229

## 现用版本

- [725 制作入口](../../../Tools/Weapons/AutumnPheasant_20261227/README.md)。原厂三视图取 Lockwood300_Ortho_20261227/R1。保留 R6 枪身、Motion_R4 动作、Game_R1 与 Game_R2 的实装输入、Short_R1 短管、Stock_R1 木握把和可换托载体。局部装饰参考使用 R4 的原纹与浮雕母版。光学件仍读取 Fittings_R1 的静态装配母版和 Game_R2 的接口数据。
- [最新改造](../../../Tools/Weapons/AutumnPheasant_20261227/Competition_R1/README.md)。725 竞赛战术后托继续用 `725_xuanyu`，保留专属设计图、开镜耗时 +15% 与三项增益。标准灰阶主体与框图分别为 1024² 和 1254²。五种薄轨握把沿用四套手型，第三人称按实装抓握参考随动。
- [通用后托复用规则](../../../skills/ue5-weapon-workflow/references/over-under-and-common-stock.md)。新配枪优先使用 Competition_R1/Source/Meshes/Core，保留各枪接座和材质，不混用 725 的木握把总成。保存记录含 15 支枪的 QR、725 竞赛托、5 种前握把、4 个抓握参考和 2 个改造图标，共 27 包。QR 的 LOD0 从 23,995 至 86,512 个三角面，含各枪专属接口。A762 保留原有限额。
- [操控与连射散布](../../Weapons/firearm-handling-20261228.md)及[构建入口](../../../Tools/Build/README.md)。项目沿用 V3.5 共享队列、资源互斥、输入指纹和有条件复用。常规目标为 FPSGAMEEditor。保留原有执行锁。

## 仓库范围

以 GitHub 的 main 为发布基线。在同仓库使用无检出的临时工作树与独立索引，避免提交日常索引中的并行工作。公共表按键投影，保留远端其余内容。收录 725 枪械、配方、图纸、改造、伤害成长及两套角色各四个枪身的服装配置。单独收录专属 C++ 文件、制作脚本、V3.5 构建入口和可安全落到当前仓库结构的共用改动。

本机具有独立开火、动作、相机、装配和预加载模块，发布基线中部分逻辑仍集中在旧版角色文件。为保留其他未发布功能的边界，**共享运行链仅部分直接合入**。其余 725 联机、动作、预览、开火和改造接入点见 [武器宿主集成记录](Integration/weapon-host.json)。每项含目标文件、局部源段及生成时所在行号。对结构一致的文件另附从仓库父版本提取的局部统一差异。源码行号仅作定位，需在具备对应宿主接口时按函数合并。差异字段是局部投影，不能按补丁数量判定整条功能链已启用。没有用本机大文件覆盖仓库旧版本。

[头文件与编译隔离记录](Integration/inventory-headers.json)含 V3.5 的首次调整与后续修正。按 AfterManual、FollowUp 顺序、对应基线逐项取用。Tier 记录负责枪匠档位实现拆分，旧版仓库保留内联分类入口并加入 725 特殊改造识别。差异在临时目录上按独立输入重放，记录散列采用 UTF-8 和 LF。共享差异不会自动应用到远端工作目录。

正式资产的逻辑入口为 `Content`，实际位于 F 盘 FPSGAMEData/Content，游戏内使用 `/Game`。[资产清单](assets.json)列出 162 份当前模型、动画、音效、图标、材质及相关文件，共 472,088,460 字节。二进制、原始素材、私有存档、NAS 归档和工作缓存保留在本地存储。仅拉取代码不能恢复完整游戏。还需同版角色骨架、共用配件与材质等工程依赖。

## 回收和恢复

[分类统计](retired-summary.json)对应 1,957 个文件的 1,457 份独立内容。D 盘移出 20,096,186,857 字节，F 盘移出 8,844,167,138 字节，合计 28,940,353,995 字节。归档包大小为 16,362,574,320 字节。逐件在目标盘读取 SHA-256，通过后再次核对本地文件、联接、时间戳及占用才移走。无跳过项。已清退早期模型、重复导出、迭代贴图、取景截图、视频、诊断文件、历史回退副本与本批产生的中间数组。当前原件、实际重导入路径、命名参考、必要源数据及回执继续保留，未动共享缓存、运行锁与游戏存档。

- Y 盘批次为 `Y:/备份/trash/AutumnPheasantCloseout_20261229/`。保留 retired.zip、manifest.json、verified.json、moved.jsonl 和 release.json。
- 工程 `trash/AutumnPheasantCloseout_20261229/` 存放清单及回执。隔离区外的对应记录位于 `F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/AutumnPheasant_20261227/AutumnPheasantCloseout_20261229/`。
- 旧版制作文档中的预览、候选包和 Before 引用现在按清单的原路径检索。[恢复助手](restore.py)按根和相对路径前缀提取到**新的独立目录**，不覆盖现有工程。旧版本复作按需取出上游输入。共享配置按键合并，避免回退整张表。

```powershell
python Docs/Publication/AutumnPheasantCloseout_20261229/restore.py "Y:/备份/trash/AutumnPheasantCloseout_20261229" "D:/FPS3D/FPSGAME/Work/Restore725_R5" source/R5 work/R5
```

## 证据范围

本机原开发批次有编辑器编译、正式保存与术语门禁记录。Closeout_R1 的 71 项隔离断言针对当时的版本，早于 Competition_R1。最后一次配件改动未进行实机联机及 GPU 测试。本次收尾只执行文件归档、发布范围和仓库检查，未启动游戏、重启编辑器或执行玩法测试。
