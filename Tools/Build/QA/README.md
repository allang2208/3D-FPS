# FPSGAME 本机 QA 与历史版本 R10

**唯一的本机试玩入口** [Current/Windows/FPSGAME.exe](F:/FPSGAMEData/Builds/QA/Current/Windows/FPSGAME.exe)。读取同级 version.json 的签名清单或查看 FPSGAME/Binaries/Win64/FPSGAME.qa 即可确认实际编号。[第三版](../../../Docs/Performance/QA_000003.md)首次启用固定入口。首版、第二版均漏打村庄建筑地图，仅作历史追溯。

## 边试玩边开发

已签名的本机 Current 可与开发队列共存，见 [V4.2 资源规则](../README.md)。保留唯一试玩入口。发布时短暂生成独立候选，以便校验、切换和回退，不额外生成 Play 目录。候选制作、归档和成品校验期间可继续游戏。切换时，先独占旧版 QA.session，再读取刚刚保存的存档和设置，核对两次后按原事务切换。不要将个人目录作为分发包。

`Publish-LocalQA.ps1` 的 `-WaitForPlayMinutes` 默认 180，仅在末尾等待游戏会话释放。这段等待不占 UE 构建票。设置为 0 则遇到占用就保留候选并返回。超时后先正常退出游戏，使用 `Set-QACurrent.ps1 -Number <候选编号> -Promote -WaitForPlayMinutes 180` 继续已归档的候选。资源管理器若阻止目录改名，切离 Current 后检查切换回执，再单独完成切换。

若资源管理器占用 Current、Windows 或 Evidence 目录且正常改名已安全回退，可显式使用 `Set-QACurrent.ps1 -Number <候选编号> -Promote -PreserveOpenFolders -WaitForPlayMinutes 180`。这一模式先核对两份签名归档的成员集合，在两边会话锁内只移动已知发行文件。原 Saved 的存档、设置、崩溃记录和日志留在原位。操作计划及恢复路径写入本机诊断回执。遇到错误按已完成的步骤逆序归还，若意外断电或逆序归还受阻，先按本次 rotation.json 核对现场，不能手动创建 QA.session、覆盖个人数据或重新打包。

## 打包标准工作流

对话命令为 **按打包标准工作流更新本机试玩版**。入口见[项目技能](../../../skills/fpsgame-qa-packaging/SKILL.md)。只在用户明确要实际打包时执行下列流程。仅问方案、更新脚本、查缺图或明确要求暂不打包时，不启动编译或烘焙。

1. 在工程根用 `& ./Tools/Build/Get-BuildStatus.ps1 -List` 查看已有任务，结合最新日志、签名 Current、候选和切换回执确定当前阶段。不要重复提交。发布锁仅约束同一 QA 根的本机发布，不占用其他开发任务的 UE 票。若存在未收尾的候选或旧程序，先完成归档、切换或人工清退，避免堆积。
2. 工作盘按工程规范分配。D 盘保留正式代码、构建日志、Cooked 和工作记录，F 盘保留正式资产、DDC 和唯一的 Current，Y 盘保留已验证的恢复资料。常规增量以归档索引实际指向的完整基线为准，不把本机旧版当长期依赖。
3. 使用下方统一命令，默认自动递增编号。保留打开目录模式直接在原目录切换签名成员，Saved 原位不动。标准流程不打开游戏、不追加联机实测，不另建 Play、不生成差分或发行压缩包。
4. 完整打包前执行[村庄与营地](VillageArtwork.md)和[其他界面图像](InterfaceArtwork.md)两组规则，按实际加载方式区分 PNG/JPG、原生纹理与实时预览所需模型。归档的 world-containers.json 必须同时包含 villageUI 与 interfaceArt，两组都须匹配 inputs.json。缺少新证明的基线不得启动纯代码发布，原有版本可继续启动或按原档恢复。地牢目录、联机资源和地图依赖沿用原有核对。
5. 切换回执必须为 Active 且编号和发行标识与 Current 一致。核对完交付目录后，按本页“本机唯一版本收尾”完成实盘清退，再交付固定入口。当前程序已更新但旧目录仍存在时，不能报告为已经收束完成。

### 缓存和版本边界

- UBT 复用未失效的编译产物，编辑器队列的短期结果复用有独立有效期。切换引擎、修改公共头文件、编译选项或模块依赖会增加重编量。
- UE 的 Zen/DDC 可复用仍在缓存且内容和设置匹配的派生数据。清理、容量回收、引擎或着色器变化会产生未命中。完整 Cook 仍会重新遍历、烘焙和生成发布容器。
- 新 Stage 与签名 Current 逐文件比较。只有摘要一致的容器才计作复用，暂存文件与正式安装保持独立。第六版复用 99 个容器、约 46.90 GiB，是历史实测值，不能保证下次相同。
- 默认按完整 QA 方式更新。程序与内容变化以本轮输入快照为准。若签名被输入漂移阻止，保留 UAT 日志、暂存成品和原始快照，查明差异。不得混合新旧数据、改写回执、重放历史脚本或自动重试烘焙。

## 本机更新

明确要求更新本机包时，在 D 盘正式工程根目录使用 [Publish-LocalQA.ps1](Publish-LocalQA.ps1)。不传编号时从 Current 读取上版并递增。本机更新不制作差分、不启动游戏，玩家始终从同一个目录打开。

```powershell
& .\Tools\Build\QA\Publish-LocalQA.ps1 -WaitForEditor -PreserveOpenFolders -WaitForPlayMinutes 180
```

1. 读取本机签名版本和 Y 盘对应归档，通过[统一队列](../README.md)执行 Game 构建及完整 Cook。排队期间正式工程已落盘的改动会纳入构建前快照。打包前后核对源代码、配置、关卡摘要及资源元数据，发现输入漂移时阻止签名。构建完成后落盘的其他改动留待后续获准构建。
2. 按 [动态地图检查](MapCoverage.md)核对实际地图、注册表依赖、Cook 和 Stage。签名前再读取实际 IoStore 索引，核实完整包名、导出范围与 UCAS 大小，并核查设施、矿洞和树篱迷宫配置引用。复用与新 Stage 摘要一致的旧容器内容。本机候选独立存放，不与旧版共享硬链接。正式目录和候选只短时共存，直接换目录无需额外生成一套试玩包。
3. Y 盘签名归档核对完成后，再将候选同卷切换为 Current。保留上一版角色、世界、设置和其他个人文件，按摘要复查。游戏或更新器占用时先保留现场。切换过程记录在 QA/Diagnostics/Current。若中断，按记录核对 Previous、Source、Destination、Candidate 及占用锁，不能拿不同版本的单个存档文件互相覆盖。
4. 按[版本退役规范](../../../skills/fpsgame-storage-cleanup/references/version-retirement.md)人工逐项收尾。上个 Current 暂存于 QA/.work/Previous-…，只在验证归档、最新入口、存档承接、目录成员和文件身份后才能退役。保留所有个人数据和不明文件，不自动清理目录。正常按 64 GiB 工作余量预算；两套本机版本短暂共存时，只允许计入已确认独立的旧容器空间，临时至少保留 32 GiB，切换后按 64 GiB 目标核算。Zen 自身的回收配置不变。

若已经有成功构建的编号候选，先查签名和已完成步骤。不要重复运行构建命令。有完整地图回执、独立本机候选和签名归档时，可单独执行 `Set-QACurrent.ps1 -Number <候选编号> -Promote`。从旧版恢复后执行原方案的 `-CodeFrom` 纯代码发布仍可单独制作，不能把有外部硬链接的候选直接提升为当前包。

**请勿把个人 Current 目录直接发给朋友。** 需要分发时，从签名归档恢复干净的 Windows 目录。差分只在明确需要时制作，分别准备两份签名基线再执行。

## 本机唯一版本收尾

以下步骤仅用于用户已经授权并实际完成切换的批次。旧版是短时回退材料。核对与清退由当前任务负责，禁止自动删除。

- 在本次独立的 D 盘工作目录下，使用 [Get-LocalQARetirement.ps1](Get-LocalQARetirement.ps1) 的 `-Number <实际编号> -Group Previous` 和 `-Group Stage` 分别输出清单。输出含逐文件哈希与 Y 盘来源，用 `ConvertTo-Json -Depth 6` 留档。只按最新签名版和本次 Active 回执定位目标。该工具只读，不移动、不删除。
- Previous 必须是同一批次切离的旧发行文件。Stage 只核对同一轮在 D 盘 Saved/StagedBuilds/Windows 的一次性重复文件。检查归档、引用基线和当前文件，保护 Saved 与诊断目录。发现个人文件、未知成员、链接、共享写入、后续打包占用或尚未切离的版本，保留现场处理，不将它作为删除目标。
- 按[版本退役与依赖迁移](../../../skills/fpsgame-storage-cleanup/references/version-retirement.md)隔离、复核独立性，逐件按明确清单人工移除。操作前再次核对实盘绝对路径、成员、文件身份与占用。保留原工程、Cooked、DDC、编译缓存、历史基线、恢复凭据及玩家目录。记录实际回收空间。安全条件不足时明确列出留存项。
- 发布中断时，有归档且未切换的已验证候选只单独执行 `Set-QACurrent.ps1 -Number <候选编号> -Promote -PreserveOpenFolders -WaitForPlayMinutes 180`。若切换事务处于 ParkingFiles 或 PlacingFiles，先读 rotation.json 和会话锁记录，不能开始新批次、重放旧脚本或用别的版本覆盖 Saved。

## 快速发布与历史版本

- `-CodeFrom` 使用 [代码快速发布](Package-CodeOnly.ps1)。同一张 Package 票内向 UAT 提交完整 Win64 Game 目标，保留开发版 QA 宏，直接复用签名基线的资源，不运行 Cook 和 Stage。先后核对 [工程输入](code_inputs.py)、[签名输入回执](CodeInputs.ps1)及游戏目标回执。只有实际游戏 EXE 与联机标记这两项受管文件允许变化。启动器、运行库、更新器、联机协议和存档系列必须兼容。
- [待审清单](New-CodeReview.ps1)固定当前的 .cpp 摘要，不替代人工核对。检查动态拼接路径、反射、数据布局、联机与旧存档依赖。新增 .uasset、地图和派生数据不会被代码模式收取。若要发布这些资源，或脚本拒绝当前输入，先查明原因，再明确选用全量构建。不允许靠修改回执放行。首版的一次性接入凭据位于 `CodeBases/QA_000001`，其余版本的输入凭据在 Evidence 内。
- `-ReuseFrom` 重新烘焙并在独占窗口使用[分包归档入口](Export-QAStage.ps1)。按当前 Stage 清单和上版签名逐一比对，同卷 NTFS 上仅字节相同的 Pak、UCAS、UTOC 共用文件。不能原地编辑这些容器，也不能对它们统一改属性。新版本、补丁和归档先写私有目录，核对通过后再整体切换。其他卷使用完整独立复制。用户目录不参与复用。
- [New-QAPlayCopy.ps1](New-QAPlayCopy.ps1) 的默认入口与 Set-QACurrent.ps1 一致。另行指定 PlayRoot 才会生成额外的隔离副本。不要向已有目录覆盖解压。
- [历史版本归档](Archive-QA.ps1)默认在 `Y:\备份\FPSGAME_QA_History` 每个版本写入一个签名索引。未传 `-BasePackage` 时保留该版本独立的完整 Payload。传入已备份的完整版本时，按签名比对同名容器并在备份盘重新读回，只引用内容完全相同的文件。基包和引用它的档案须一起保留，不能引用另一份部分档案。归档不回收本地目录。

```powershell
$full='Y:\备份\FPSGAME_QA000001_20261231_1739\SignedBaseline\QA_000001'
& .\Tools\Build\QA\Archive-QA.ps1 -Number 2 -PatchFrom 1 -BasePackage $full
# 需要恢复时，从同一份完整基包取回，目标目录不可已存在。
& .\Tools\Build\QA\Archive-QA.ps1 -Number 2 -BasePackage $full -RestoreInto F:\FPSGAMEData\Builds\Recovered
```

恢复入口使用开发端原公钥校验，复原后得到独立的 `QA_000002/Windows`、Evidence 和随档补丁。历史归档不包含签名私钥，也不收取玩家 Saved 目录。补丁发布会将差分数据重建到私有临时文件，逐一比对目标签名中的摘要，完成后再落盘。

## 资源分包

[R4 四类资源清单与依据](../../../Docs/Performance/QAWorldScope20261231/README.md)在 R3 上增加武器、怪物、地牢和场景分支。[QAFieldPackages.tsv](../../../Config/Packaging/QAFieldPackages.tsv) 记录已核对的旧包、当前保留依据和路径生成代码指纹。[QAFieldPins.txt](../../../Config/Packaging/QAFieldPins.txt) 记录内嵌目录、主客机表现、备用分支和已确认替代资源。计划生成时同时扫描地图、外部 Actor、蓝图、数据资产等的单字节和 UTF-16 路径。缺少保护项阻止发布，加载逻辑变化、资产变更或新增引用时恢复正常纳入。M14 三对旧资源和首包增补的 NaturalV2 旧天空表、七个实例与母材质按引用顺序处理。仍有保留的引用者时不得排除对应依赖。现役天空、天气、积水、雨滴和武器湿润效果受独立保护。

升级本套工具时需要同时更新编辑器模块与配置。真实打包仍由 Build-QA 和 V4.2 的 Package 票控制。离线复核用 [Tests/test_cook_policy.py](Tests/test_cook_policy.py)，它在独立测试目录中造模拟文件，不启动游戏。

[R3 逐目录审计与保护范围](../../../Docs/Performance/QACookScope20261231/README.md)列出原 631 条输入及合并后的 590 个根。QA 构建先在 Package 票内使用引擎随附的独立 Python 读取项目文件，校验 [旧网格清单](../../../Config/Packaging/QAReviewedMeshes.tsv) 中的路径和 SHA-256，再交给编辑器的 [Cook 回调](../../../Source/FPSGAME/Development/FPSQACookScope.cpp) 查询最新反向引用。只排除本轮批准且仍然符合条件的旧网格。原有资源包、工作盘上的编辑器资产、存档和联机协议不做修改。

发版需要包含该回调的 FPSGAMEEditor。新版本会补入 [拼接路径和运行时数据引用](../../../Config/Packaging/QADynamicPackages.txt)，并将当前角色、装备和联机相关引用纳入检查。若以前的资源被重新使用，先从旧网格表移除相应记录，新增加载器的拼接路径在动态清单里登记。每次实际出包后查看 Evidence/scope-summary.json、inputs.json、plan.txt、applied.txt、ReferencedSet.txt。实际体积以成品为准，不要用排除的源文件大小预测下载量。

[DefaultPakFileRules.ini](../../../Config/DefaultPakFileRules.ini) 按顺序首条匹配。仅匹配 Windows Development 且使用清单的构建。手工指定同样条件的其他构建也会应用。只改变进入包后的归属，保留原有 Cook、UFS 和运行时依赖范围。不在本次操作中改动正式内容资产或导入新标签。

| 编号 | 用途 |
| --- | --- |
| 0 | 原有公共资源和未匹配项 |
| 1、2 | ColdSteelData JSON 与界面、字体和图标分开 |
| 10～13、21～22 | 角色、捏脸、男女专用动作和衣甲 |
| 40～42、60～61、70 | 武器、近战、弓杖、技能特效 |
| 100～102、120 | 怪物、区域怪物及居民 |
| 200、210～212 | 主神空间、户外、村庄、森林 |
| 230～231、250～251 | 地牢、设施、矿洞、树篱迷宫 |
| 300～301、400 | 建造、物品、音频 |

不要重用已分配的编号。新增路径优先归入稳定的同类包。按实际成品的 Evidence/containers.json 决定是否进一步拆分。这里没有假定每个包都有固定体积。若缺少关键分组、网络标记回执、运行库或资源索引对应的数据容器，构建不会发布。

## 签名和版本

- 首次制作完整包时，Windows 在当前开发者账户的密钥容器 FPSGAME-FriendQA-Publisher-v1 创建不可导出的 RSA 签名密钥，公钥固定在构建根目录 Publisher.xml，随首包分发公钥。后续发版使用同一 Windows 用户及密钥。更换电脑、丢失密钥或升级更新器时，需要通过可信渠道分发新基线。只备份 Publisher.xml 无法恢复签名能力。
- [Authoring.ps1](Authoring.ps1) 固定 [HDiffPatch v5.1.3](https://github.com/sisong/HDiffPatch/releases/tag/v5.1.3) 的 x64 归档、两个程序和许可文件摘要。缓存位于 F:\FPSGAMEData\Caches\Authoring\FPSQA\HDiffPatch-5.1.3。首次使用时从已固定的缓存提取，若缓存缺失则从该版本官方地址取回。朋友端只需要 hpatchz.exe 和随附许可，无须 Python 或联网。
- 版本号是显示编号，每次构建另有唯一发行标识。联机协议变化时传入更高的 -Protocol。v1 更新器只接受相同 -SaveFamily 的升级，该值是人工维护的兼容声明，不等于存档里的内部字段。改变不兼容的存档结构时应先实现旧档迁移，再决定是否分发新基线。不要用改编号的办法绕过旧档迁移。
- [QA 握手](../../../Source/FPSGAME/Multiplayer/FPSQARelease.h) 仅在带 FPS_QA_BUILD 的 Game 中启用。在原有丘陵内容版本上追加网络自定义版本，纳入发行标识、编号、联机协议和兼容系列。主客机须使用同一份构建。普通编辑器、游戏存档结构及角色恢复流程保持原有行为。这个握手用于版本一致性，不承担反作弊功能。

## 朋友端与故障处理

详见随首包的 [QA-Readme.txt](QA-Readme.txt)。从可信渠道取得首包，并解压到可写的本地 NTFS 目录。若下载来源标记或组策略拒绝脚本，请确认分发渠道和组织策略，不要全局放宽执行策略。

[Update.cmd](Update.cmd) 运行原首包的 [Apply-Patch.ps1](Apply-Patch.ps1)，按当前版本挑选能直达的最高编号。补丁只包含数据，更新器不从补丁中执行脚本。清单不接收 Saved、SaveGames、个人配置目录或 .sav 文件。不会枚举或恢复本地 AppData 存档。保留所有未登记文件，遇到同名本地文件、未知资源容器、链接或被改写的受管文件时停止。

程序启动时持有 QA.session 的读句柄，更新器需要独占写入。变化内容先在 QAUpdater 下重建并核对哈希，重试可复用与本次补丁签名和清单相符的已完成文件。Active 存放签名补丁清单和前后两个版本的清单。文件切换后先核对完整目标，再替换 version.json 提交。更新被中断时，游戏检测到未完成标记会停止启动。再次运行更新入口会按事务记录恢复提交前的旧文件或完成已提交的更新。回收临时文件时核对提交方向和摘要，保留不明内容。若恢复遭遇第三方修改，保留现场，切勿删除 Active、编造版本文件或把旧档手工回灌给客户端。

[R2 离线回归记录](../../../Docs/Performance/qa-offline-update-audit-20261231.md)覆盖真实差分工具、模拟出包、文件中断、回滚、存档隔离与版本标识检查。已用两个签名版本制作 1 → 2 补丁并重建核对全部变化文件，实际玩家端安装、启动、存档读写和主客机连线待人工试玩。

## 闪退定位、崩溃弹窗与符号归档

- **端侧弹窗与 GPU 诊断**：[DefaultGame.ini](../../../Config/DefaultGame.ini) 开启 `IncludeCrashReporter=True`，[Build-Package.ps1](../Build-Package.ps1) 对 QA 打包附加 `-CrashReporter`（仅增加约 30 MiB），[DefaultEngine.ini](../../../Config/DefaultEngine.ini) 配置 `[CrashReportClient]` 禁止外传 Epic 服务器（`DataRouterUrl=`）并保留 14 天本地记录及一键复制按钮，同时开启 `r.GPUCrashDebugging=True` 与 `r.D3D12.DRED=1` 记录显卡面包屑。
- **独立符号仓（零污染分发包与更新器）**：保持 `-nodebuginfo` 不将 ~830 MiB 的 `FPSGAME.pdb` 放入 `Windows/` 与差分补丁，不改动 `BootstrapHash`。打包成功时 [Symbols.ps1](Symbols.ps1) 在独占票内将匹配的 `FPSGAME.pdb` 与 CodeView GUID 元数据（`symbols.json`）分别归档到 `F:\FPSGAMEData\Builds\QA\Symbols\<Label>\` 与 `Y:\备份\FPSGAME_QA_History\Symbols\<Label>\`，并在 `Set-QACurrent.ps1` 激活后同步 `Symbols\Current\`。
- **运行时现场注入与本机即时行号**：[FPSCrashDiagnostics.cpp](../../../Source/FPSGAME/Diagnostics/FPSCrashDiagnostics.cpp) 每 0.5 s 低开销写入 `FGenericCrashContext::SetGameData`（QA 版号、地图、联机身份、坐标、当前装备、追踪任务与最近 Ensure），崩溃瞬间落盘可读摘要 `Saved/Logs/LastCrashSummary.txt` 与 `Saved/Crashes/CrashSummary_*.txt`。本机试玩启动时若检测到同卷 `Symbols\<Label>\FPSGAME.pdb`，会自动写入当前进程 `_NT_SYMBOL_PATH`，弹窗和日志当场直出 `.cpp:行号`；朋友端无符号目录时静默跳过。
- **一键离线诊断**：对本机或朋友发来的崩溃目录执行：

```powershell
& .\Tools\Build\QA\Inspect-QACrash.ps1
# 指定朋友崩溃目录或检查全部崩溃/Ensure：
& .\Tools\Build\QA\Inspect-QACrash.ps1 -CrashDir <崩溃目录> -All -IncludeEnsures
```

脚本按 Minidump 内 RSDS GUID/Age 自动从 F/Y 符号仓匹配唯一对应的 `FPSGAME.pdb`，反解完整调用栈至 `.cpp:行号` 并输出 `DiagnosticReport.md`。
