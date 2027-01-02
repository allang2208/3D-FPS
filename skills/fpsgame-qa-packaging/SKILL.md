---
name: fpsgame-qa-packaging
description: FPSGAME 打包标准工作流。用于“按打包标准工作流更新本机试玩版”“打包一个新版本”“继续本机 QA 打包”，默认复用缓存、保护存档与联机、只更新 Current。用户仅问打包方案、排查漏图、更新脚本、编写工作流或明确暂不打包时，不启动构建。
---

# FPSGAME 打包标准工作流

**第一条　FPSGAME 文件落盘与引用路径。** **收尾只保留各在用分支的最新认可版、必要公共输入和恢复凭据。** 开发中可暂存旧版，收尾前完成依赖迁移，确认退役后直接逐件删除。无法直接删除但可安全移动，或用户指定手动删除时，集中移到对应实盘的 `trash/<批次>/`，保留相对路径并交用户处理。详见[收束工作流](../../skills/fpsgame-storage-cleanup/references/closeout.md)。 新建任务、接手已有功能或直接调用领域技能，都先从[制作目录与功能索引](../../Docs/Production/README.md)找到该功能的正式入口，再按[工程存储规则第 4.1 节](../../WORKFLOW.md#41-存储分配与文件操作边界)确定制作源、正式输出和工作文件的位置。游戏内项目资产使用 `/Game/...` 包名，制作脚本从工程根或已配置的源目录拼接相对路径。交付时在同一功能条目登记实际位置和恢复版本。新建或更新本项目的 `SKILL.md` 时，把这条规则保留为正文第一条。

**第二条　游戏数据调整同步至桌面总库（用户确定，2026-12-30）。** 后续凡涉及任何游戏数值或数据配置调整（怪物属性/技能、武器公式/改造件、附魔/强化/换弹、随机事件、Buff/Debuff、材料/食物/素材/配方、宝箱/营地奖励等），须先更新对应权威源表或 JSON，再运行 `python -X utf8 Tools/DesignDatabase/build_game_database_xlsx.py` 与 `python -X utf8 Tools/DesignDatabase/validate_game_database_xlsx.py` 过检，并**强制同步更新至桌面主表 `%USERPROFILE%\Desktop\FPSGAME_游戏设计数据库.xlsx`**（同时保持工程库 `FPSGAME/Docs/Database/FPSGAME_游戏设计数据库_20261230.xlsx` 一致）；后续查阅与更新统一以该桌面文件为准（写入前检查是否被 Excel/WPS 占用，占用时不强关进程）。

**第三条　版本退役与依赖迁移（2026-12-31）。** 对本次替代链执行[完整流程与逐项回执](../fpsgame-storage-cleanup/references/version-retirement.md)。D、F 只保留各有效分支最新认可版的完整生产资料与必要公共素材，旧版恢复链归 Y。无替换也应说明。尚待认可、并行占用、缺少证据及用户指定保留项按原位暂留登记。日常开发主动执行本项，不必等用户另提“清理”或“收尾审计”。 备份目标按本次指令确定。用户要求仅同卷手动移交时，按首条执行，不新增 NAS 备份。

## 判断用户要做什么

- 用户明确要求“按打包标准工作流更新本机试玩版”“打包一个新版本”等，按以下流程执行，已有授权不再反复确认。未指定编号时从当前签名版自动递增。用户后来明确要求只完成已有批次时，只处理该批次。
- 仅修改工作流、排查资源或讨论缓存时，按用户范围处理，禁止启动编译、UE、Cook、Stage、签名、切换或清退试玩目录。
- 默认不生成差分包、朋友分发包、额外 Play 目录、游戏压缩包，不自动启动游戏或交互编辑器，不主动做玩法实测。不联系其他对话，不关闭正在运行的开发工具或游戏。

## 唯一正式入口

1. 从 [V4.2 说明](../../Tools/Build/README.md) 和 [本机 QA 说明](../../Tools/Build/QA/README.md) 确定当前接口。工作目录为 `D:\FPS3D\FPSGAME`。本机只交付 [Current/Windows/FPSGAME.exe](F:/FPSGAMEData/Builds/QA/Current/Windows/FPSGAME.exe)，不把包含个人数据的目录用于分发。
2. 用 `& ./Tools/Build/Get-BuildStatus.ps1 -List` 结合本对话的进程、`Saved/BuildPackage` 日志、`F:/FPSGAMEData/Builds/QA` 内版号、候选、.work 和 Diagnostics/Current 回执区分“未启动、已在跑、待签名、已归档待切换、已切换待清退”。检查 D、F 可用量和 Y 盘历史基线。保留正在使用的项目文件、Zen、DDC、编译产物、Cooked 和当前版本。已有任务先接回，禁止启动第二轮抢占。
3. 仅在确认是一次新的本机打包请求时执行下列单一入口，保持在线跟进至归档、切换和收尾。不要另开独立编译、UAT、原生工具或导入过程。

```powershell
& ./Tools/Build/QA/Publish-LocalQA.ps1 -WaitForEditor -PreserveOpenFolders -WaitForPlayMinutes 180
```

4. 入口按序完成编辑器准入、村庄、营地与全界面图标准备、Win64 Development Game、完整烘焙与容器复用、签名、Y 盘历史归档和原目录切换。允许短时独立候选用于回退，禁止覆盖运行中的游戏或新增长期本机副本。只有持有会话锁才能切换，出现 WaitingForPlayerExit 时提示用户正常保存退出。等待不持有 UE 构建票。
5. 复用按实际命中统计。编译复用、零动作、实际链接，Zen 命中与同内容容器的复用分开记录。不要把复用容器等同于免烘焙。仅在用户明确要纯代码快包且满足签名、资源、路由、源码成员、手工审阅等条件时才按专用文档评估，禁止把带外部硬链接的候选提升为 Current。

## 资源与中断

- 现役地图、子关卡、主客机动态依赖、村庄建筑、据点与地牢目录按正式脚本核对。村庄与营地的加载关系、首次导入和两种文件形态见[图标规则](../../Tools/Build/QA/VillageArtwork.md)。武器、装备、技能、物品、商店、HUD 和其他页面遵循[全界面图像规则](../../Tools/Build/QA/InterfaceArtwork.md)。核对原图 UFS、实际 Pak、原生纹理和展示模型的 IoStore 导出，并确认 villageUI 与 interfaceArt 两份覆盖结果绑定本轮输入。缺少任一份时禁止以纯代码快包跳过。发现缺项时保留旧版和失败证据。
- 内容快照以本轮实际构建开始时为准。游戏链接后若并行写入导致签名停止，留住已成功阶段与回执，查明差异。不得混用新源码和旧二进制、伪造证据、改写公共头文件、重放历史 Work 脚本或自动重试整轮。只按已获授权的范围处理可独立恢复的步骤。
- 若候选已有有效签名，先读本轮回执和 Y 盘签名索引。按 [QA 说明](../../Tools/Build/QA/README.md) 只完成确实未完成的步骤。切换前后核对版本、发布 ID、地图与图标回执、联机协议、存档系列和个人文件摘要。任何存档冲突、未知文件或锁异常保留现场，不回滚个人进度。
- 不设置后台定时重试。打包超时或对话中断必须重新读取队列、日志和实盘。版本已切换就只做收尾。

### 排查界面缺图和整理历史产物

- 先辨认消费端。读 PNG 或 JPG 的控件要查 UFS 原图与对应 Pak。通过 LoadObject 或软引用获取对象的界面还要查完整包名、Cook 和 IoStore 导出。实时捕获另核对模型、材质和摄影棚。仅在确有专用整枪图时覆盖基础图，不能把部件卡片当成整枪缩略图。物品表指定的字符与程序绘制图形不计作缺失文件。
- 核对动态路径要覆盖主机、本地单机和客机各自的提示、商店图、手持读数与仓库结算。发现资源已入包时，检查是否拼了两次目录、沿用旧文件名或错误缓存空画刷。只读检查先按正式文档读取既有包，不要为排查重新打包。
- 收尾按当前任务筛选。一次性导出和签发脚本、模拟更新宿主、失败候选及旧补丁仅在确认无现役依赖后退役。保留正式制作配方、签名回执、仍供更新用的基线、联机存档和开发缓存。模拟存档按测试源码及内容识别，不能据 .sav 后缀或目录名判断。遇到目录联接单独核对，不跟随链接清理。
- 用户要求同盘 trash 时，将原相对路径、卷和文件 ID、SHA-256、数据流及移交回执保存在 trash 以外。移动后重新读取目标，报告待删文件量和实际已释放量。不要写 NAS 或自动清空回收目录。Git 发布只收本任务源码、规则及脱敏说明，按工程第 8 节隔离同文件的其他改动。

## 唯一版本收尾

- 从签名 Current 读出编号。对本批次的 Previous 和 Stage **分别**运行 [Get-LocalQARetirement.ps1](../../Tools/Build/QA/Get-LocalQARetirement.ps1) 的 `-Number <编号> -Group Previous` 与 `-Number <编号> -Group Stage`，把各自结果用 `ConvertTo-Json -Depth 6` 保存在本次独立的 D 盘 Work/QACodeBuild 目录。此脚本只读，不删除。不得仅凭目录名或文件数判断归属。
- 核准本批次旧版与 Y 盘归档逐文件一致、第三方共享基线仍完整、正式入口独立、存档未变且无外部链接、未占用文件和未知成员。D 盘 Stage 必须属于本次成功 UAT 且无其他打包任务。按收束规则隔离和回读，切换后从 Current 再核对。按明确清单分别人工清退确认退役的旧程序与重复 Stage。不能安全处理就保留并列出原因。保留所有 Saved、玩家回退资料、签名恢复凭据和必要共享基线。
- 汇报入口、版号、本轮输入截止点、缓存实际命中、包大小、地图与图标、存档与联机、清退结果和剩余问题。说明实际未验证的部分。除用户明确要求外，不做额外测试或继续打下一版。

## 崩溃符号隔离与实时编译监视

- **PDB 符号隔离与崩溃还原**：QA 打包由 `Tools/Build/QA/Symbols.ps1` 将大体积 `FPSGAME.pdb` 归档至 `F:/FPSGAMEData/Builds/QA/Symbols/<Label>`（随切换同步 `Symbols/Current` 并备份至 `Y:/备份/FPSGAME_QA_History/Symbols/<Label>`），严禁放入 `Current/Windows/` 污染分发包或 `BootstrapHash`。玩家闪退后使用 `Tools/Build/QA/Inspect-QACrash.ps1`（`inspect_crash.py` 按 PE/Minidump 的 RSDS GUID + Age 自动匹配本地 `Symbols/Current` 或 Y 盘归档并还原堆栈与面包屑）；收尾清理时本地仅需保留 `Symbols/Current`，已验证归档至 Y 盘的旧版 `Symbols/QA_*` 可按收束规则清退或移交同盘 `trash`。
- **实时编译监视与协作早停**：编译监视入口为 `Tools/Build/Watch-BuildProgress.cmd`（纯只读追踪 V4.2 队列、日志与报错），支持三档动态调速（`Saved/BuildEditor/V4/tuning.json`）、默认开启的「见错自动早停」（收齐报错上下文后优雅中止并保留有效 `.obj` 供下轮复用）及「提前中止本轮」协作取消信号（`Saved/BuildEditor/V4/cancel-request.json`），不强杀外部进程且不破坏正式放行门禁。
