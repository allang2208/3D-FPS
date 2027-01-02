# FPSGAME 共享构建与后台制作 V3.5

## QA 试玩与本机发布

[发布入口](QA/README.md) · [图片和界面资源](QA/InterfaceArtwork.md) · [交付边界](../../Docs/Publication/QAInterface20270101/README.md)

仅识别签名和程序身份匹配的 Current 游戏。开发窗口、资源和托管端口仍按原队列决定。试玩期间在准入和进场复查时限制并发。正式交付使用完整开发宿主 V4.2，仓库较早的队列只补入同范围的 QA 判断。


[制作索引](../../Docs/Production/README.md) · [工程工作流第 7 节](../../WORKFLOW.md#7-并行工作) · [调度实现](QueueV3.ps1)

项目内所有原生编译、链接、打包、大型 UE 制作、采集及长测都通过同一队列申请窗口。新脚本在实际重负载发生前入队。历史脚本由外面的统一入口接管。保持任务原有授权范围，默认不运行 UE、游戏或测试。日常构建目标仅为 `FPSGAMEEditor Win64 Development`。

## V3.5 入口与链接恢复

普通工作继续使用同一个 `QueueV2` 目录、同一执行窗口和原资产锁。票据保留 `Protocol=3`，使用 `Revision=3.5`，保留 `RetryOf`。旧进程自然完成，升级前后的不同策略不合并。不得挂起或终止其他进程，禁止改写 Pending、Leases、Batches 或 Results。

### V3.5 库存依赖与编译速度

- 只需要物品实例及其字段时包含 [ColdSteelItemInstance.h](../../Source/FPSGAME/UI/ColdSteelItemInstance.h)。只依赖物品的字段读取、盾牌、武器类别和占地尺寸等判断使用 [ColdSteelItemRules.h](../../Source/FPSGAME/UI/ColdSteelItemRules.h)。需要存档、玩家档案、配方任务、仓库提案或完整事务时再包含 [ColdSteelInventoryTypes.h](../../Source/FPSGAME/UI/ColdSteelInventoryTypes.h)。只有指针或引用声明的完整档案可以前置声明，读取字段的实现需要完整定义。不要批量替换包含关系。
- `Get-BuildStatus.ps1 -Json` 和 `-RequestId $id -Json` 提供实际完成动作数、C++ 编译动作数、每分钟速度和近 60 秒完成数。`ActionsPerMinute` 包括链接与写入目标元数据，`CppPerMinute` 只数 C++ 编译。完成后的分母使用原生构建用时。复用票不会把来源的工作量计入新票。活动票采用 UBT 的 JSON 事件时间。已运行至少一分钟、有足够进度且未进入末尾时才估计 `EstimatedActionSeconds`，不含排队和取证。速度变化、长文件及链接都会使估计失准。
- [BuildMetrics.ps1](BuildMetrics.ps1) 发现至少 100 个动作时在当前构建进程内启动低频采样，随 UBT 退出。样本在 `Saved/BuildEditor/build-<批次>.resources.jsonl`。约每 20 秒记录系统 CPU、处理器性能百分比、可用物理内存、剩余提交额度、换页、编译器与链接器占比和其他高 CPU 进程名。记录为全机快照，不等同于票据独占的精确用量。无资源权限时不影响编译结果。不会调整其他程序的优先级、进程数量或电源计划。
- 定位大型编译降速时，对齐逐步时间戳与同一构建的资源样本。先区分编译进程减少、单文件 CPU 工作量上升、CPU 争用以及收尾链接。避免把所有下降都归因于调度器。留存的 866 步追踪和分析见[恢复与诊断资料](F:/FPSGAMEData/ArtProduction/BuildQueueV35_20261228/README.md)。

### 调度边界

默认一项工作只取一次执行窗口。先由功能维护者判断依赖关系，不能根据任务耗时、脚本名、文件数或进程数量推断可拆分性。遇到无法确认的依赖，保留原有完整入口。

| 工作 | 同一窗口内完成 | 允许另行提交的条件 |
|---|---|---|
| 原生构建 | UBT 自行管理 UHT、编译、链接和目标元数据 | 一个完整目标已经结束。禁止自行按动作数切断构建、搬用旧对象或批量改写头文件 |
| 制作和发布 | 生成候选、回读、核对、正式替换及必要的恢复 | 已完成发布且下一项有自己的输入、输出、失败处理 |
| 联机工作 | 主机、客户机、重连、同一场次的收尾 | 已退出全部相关进程。新场次能从持久输入独立启动 |
| 其他后台脚本 | 默认沿用整个同步脚本，独立的离线准备可以先做 | 能在不同进程单独运行，前后任务不依赖同一内存、宿主、锁、临时目录或未提交写入 |

耗时告警用于查找瓶颈，不授权中断、拆分或自动重试。脚本列表只表达顺序，文件指纹只能证明已声明文件的内容是否变化。队列无法证明脚本没有隐藏依赖，也不替代各发布器对正式资产的备份、语义校验与恢复责任。

### 编译结果复用

[BuildReuse.ps1](BuildReuse.ps1) 仅处理普通完整的 FPSGAMEEditor Win64 Development。按以下四种情况记录。

1. 启动前按相邻票据、构建策略和资源要求合批。已合批的同一请求组仍共享实际动作。
2. 启动后抵达且在完成采样时已经排队的同类请求可以接收本轮成功结果。检查目标、引擎及 UBT、构建配置、资产锁类别、源码和模块规则、受管内容指纹、原生成功日志、正式目标回执、插件和工程 DLL、模块表及 BuildId。源码和 DLL 使用 SHA-256，大型 PDB 与受管地图资产比较路径、长度和修改时间。非工程引擎文件沿用安装引擎的版本与模块表。
3. 若中间只有只读场次，原批结束时逐票生成 `OnCompletion` 回执。有写入、旧协议或不兼容任务隔开时只留候选编号。轮到该票时重新采集输入和产物，仍匹配才走 `AfterBarrier`。候选仅限该批完成前已经登记的请求。
4. `Recent` 仅在原生成功的 60 秒内有效。受执行锁保护，只查最近批次，允许略过不持资产锁的 V3.5 只读场次，遇到写入、旧版、失败或不兼容批次停止。重新采集源文件指纹并核对原产物和模块表。复用不刷新时限，不能递归放大命中范围。没有完整证据时仍运行 UBT。

`Reused=true` 表示该票没有调用 UBT，`BuildSeconds=0`，`ReusedFrom`、`OriginalLog`、`OriginalActions` 和 `OriginalLinkedModule` 对应来源。没有链接动作的原生成功与重新链接的构建分别记录。模块单编、强制收集、恢复、完整错误采集、链接补编及嵌套构建不参加完成后复用。`-NoResultReuse` 可单独请求一次 UBT 判定，仍保留正常增量构建。

### V3.5 时间和回执

- 无复用来源时跳过候选文件读取。普通完整构建与全错误采集使用相同的头文件判断规则，后者仍单独运行 UBT。身份、产物或环境证据不足时按普通构建处理。
- 关联流程按一张票统计，`Stage=Together`、`WindowPolicy=Together`，步骤明细在 `Steps` 内。执行失败可查 `FailedStep` 及 `PublicationMayHaveStarted`。已有外层窗口时沿用外层回执，不能承诺每个内部步骤都有独立记录。

- 编译后恢复三项进程级 UBT 变量，原先不存在的变量用 CLR 空引用删除，保留原本存在的空字符串。构建环境继续参与指纹，无须更改机器环境或引擎 XML。
- 只有满足资源条件的队首编译在采样和收集请求期间预读源码，不持窗口、索引或端口锁。进场时预读超过 8 秒、摘要缺失或文件元数据变化都会重新读取。普通完整构建保留原生输入与产物证据，读不到就不对外复用。
- `PreReadSeconds` 计在排队中，`PreparationSeconds` 是获准后的准备时间，`ProofSeconds` 是收尾取证时间。后两项已计入 `RunSeconds`。看用户总耗时采用 `WaitSeconds + RunSeconds`，合批的工作量按批次去重。
- 可通过 `Get-BuildStatus.ps1 -Recent 30 -Json` 只读查询近期回执。按 `Delivery` 区分 `Linked`、`UpToDate`、`Merged` 与三种复用。单票详情可见 `WarmInputsUsed`、`ProofStatus` 和 `ReuseLookup`。没有链接记录的历史请求不据此推断已重链。超过 120 秒且无分段编号的 Commandlet 标记为 `LongSingleTask`，供维护者判断瓶颈。
- 源变更后的首次兼容补编可与相邻请求合并，沿用更小的并发上限。已有等待最多抵扣 60 秒的让行门槛，不能改变写入顺序或中断正在执行的任务。
- 占用检查在四个核心路径外从本工程正式 `FPSGAMEEditor.target` 提取工程及插件 DLL。只缓存清单路径，每次准入重新核对占用。读取失败保留核心检查。

### UE Python

外层脚本通过 [Invoke-UEPython.ps1](Invoke-UEPython.ps1) 或 [ue_python_queue.py](ue_python_queue.py) 的 `launch_ue` 提交。取得票据之后才启动 UE，同步等待进程退出，再释放窗口。只有事先得到授权的后台任务才可执行。不要把脚本运行指令写成裸调 UnrealEditor-Cmd、直接调用 Build.bat 或手工等进程归零后抢占窗口。

```powershell
& ./Tools/Build/Invoke-UEPython.ps1 -ScriptPath $script -Options $options -OutputPath $console
```

UE 进程内的发布脚本在加载或改写资产前调用 `require_ue_ticket(__file__)`，检查批次、租约和结果。进程内不能再等待排队，否则它本身就会占用主模块。Ferro R6 的正式入口为 [run_ue.ps1](../Weapons/DesertEagleFerro_20261227/Game_R6/run_ue.ps1)，按授权分别使用 `original`、`release`、`after`，保留 E 版归档。其他历史脚本及临时命令仍须使用外层入口。此机制没有改动全局引擎和操作系统启动方式，未接入的外部启动仍可能在获得控制之前短暂占用模块。

### 构建端

- 等待窗口和准入复查时检查编辑器、命令行工具、编译器及已存在的编辑器 DLL。输出检查仅短时请求可写权限，允许其他进程共享，不写入文件。输入收集后再次判断，若有并发占用则放弃本次启动并按普通队列重新提交一次。
- 构建有控制台输出时至多每 15 秒采样一次 UE 父进程链。状态中的 `OutsideWindow` 是当前观察，`ObservedDuringBuild` 是已完成构建期间的采样，不能代表完整进程历史。原生日志用共享读取，日志不可读时仍返回队列信息和 `LogReadError`。
- 仅对有文件占用证据的编辑器输出允许一次普通增量补编。保留首次失败回执和日志，释放执行锁和端口锁，重新排队。下一轮重新采集输入，由 UBT 决定哪些对象有效。不直接执行上次的链接命令。对缺库、源代码错误、一般链接错误、破坏性恢复、嵌套任务或资产写入不做此重试。输入变化与内存降档共用另一次补编额度，普通入口最多三轮，剩余排队预算按整分钟向上取整。
- `PreparationSeconds` 记录原生构建开始前的输入采集和占用复查。相同图指纹不重复写入 Graph.stamp。改造分级的枚举与声明保留在公共头，武器资源定义、分类及名称实现移入 [GunsmithModificationTier.cpp](../../Source/FPSGAME/Weapons/GunsmithModificationTier.cpp)。新武器实现请在源文件里引用，不把单枪资源头放回公共头。

## 从工程根选择入口

| 操作 | 入口 | 调度行为 |
|---|---|---|
| 普通编辑器编译 | [Build-Editor.ps1](Build-Editor.ps1) | 相邻兼容请求合批，符合条件的后到票复用本轮结果 |
| 专用编译、独立宿主、原生链接 | [Invoke-QueuedTask.ps1](Invoke-QueuedTask.ps1) 的 `Native` | 只在准入后启动，不与正式编译合并 |
| UE 命令行制作、导入 | [Invoke-UEHeavy.ps1](Invoke-UEHeavy.ps1) | 默认主工程，独立宿主传 `-ProjectFile`，需要 8000 端口互斥时传 `-AssetMutex` |
| 音频和动作导入 | [Invoke-PipelineImport.ps1](Invoke-PipelineImport.ps1) | 保留参数、环境、日志及新回执约束 |
| 联机、审片、性能场次 | `Invoke-QueuedTask.ps1 -Kind Review` | 一组主机及全体客机共用窗口，组内同步等待退出 |
| 旧版综合制作脚本 | `Invoke-QueuedTask.ps1 -Kind Commandlet` | 保留原脚本和自有输出，不自动重试 |
| 明确要求的打包 | [Build-Package.ps1](Build-Package.ps1) | 单独申请 Package，重试延时在窗口外 |
| 明确要求的交互编辑 | [Open-EditorQuick.ps1](Open-EditorQuick.ps1) | 检测到活动或等候任务时不抢窗口 |

旧入口 `Invoke-FpsV2Queue` 直接转发 V3。既有 V2 调用进程使用其已加载的函数继续工作。不得停止它们、重写旧票、另开第二个执行窗口或抢引擎锁。直接从系统外单独运行引擎、编译器或历史脚本无法由项目队列强制拦截。不要裸调这些程序，也不要通过额外的 Build.bat 进程“加速”等待。

### 常规命令

```powershell
& ./Tools/Build/Build-Editor.ps1
& ./Tools/Build/Get-BuildStatus.ps1 -List
& ./Tools/Build/Get-BuildStatus.ps1 -RequestId $id -Json
```

使用 `-ReceiptPath` 保存调用方独立的结果。主编译先保存源码，按回执状态判断成功。读取旧的同名日志不能确认新请求完成。

### 接管历史工具

新脚本首选用一个同步入口实现有关联的步骤。需要保留各步回执时，用 [Invoke-QueuedStages.ps1](Invoke-QueuedStages.ps1) 或统一入口的 `-Stages`。两者在 V3.5 中都只提交一张票。只传入已有授权的脚本和命名参数，使用绝对文件路径。旧脚本无需强行改写成步骤列表。

1. [TaskPlan.ps1](TaskPlan.ps1) 在开始前读取完整计划，核对脚本及参数名、预算、原始文件和预期新输出。按最高内存需求、最低并发上限和最严格的锁要求一次申请。计划只支持同步的 Commandlet 和 Review，原生编译和打包各走专用入口。
2. `Inputs` 和已有的 `Protect` 在提交时固定，排队后和交接时再次核对。每个非末步必须声明 `Creates`，要求本次新生成且非空。独立输出目录使用 `NewDirectory`，成功标记可用 `ExitFile`，须为本次生成且内容为 0。不要把将要被正式改写的文件作为全程只读输入。
3. 发布只能是最后一个 Commandlet，声明 `Publishes=$true` 和新的回读目录，并接收由计划提供的 `BeforePublish` 回调。回读退出后在正式写入前调用一次，核对本次退出标记、脚本、备份及候选文件。正式写入仍由发布器在替换前确认目标身份。不要独立调用发布阶段。
4. 任一步报错就不再启动后续步骤。保留原文件和工作目录，不自动换批次、重做已成功的步骤或重试发布。如有可能已开始发布，先依据该发布器回执确认实际状态，不以失败码推断已经回滚。

```powershell
$steps=@(
    @{Kind='Commandlet';Label='Prepare candidate';ScriptPath=$producer;Parameters=$makeArgs
      Creates=@($candidate,$exitFile);ExitFile=$exitFile;NewDirectory=$newRun},
    @{Kind='Review';Label='Read candidate';ScriptPath=$reader;Parameters=$readArgs}
)
& ./Tools/Build/Invoke-QueuedTask.ps1 -Stages $steps -Inputs @($recipe,$module) -RequiredMB 12000 -RequiredCommitMB 24000
```

[双枪](../../SourceAssets/BareSkinV10_20261226/ActionAudit/Closeout12/fix.ps1) 和[双枪修正](../../SourceAssets/BareSkinV10_20261226/ActionAudit/Closeout12/revise.ps1) 共用本次任务的资产锁直至发布结束。[枪托](../../SourceAssets/BareSkinV10_20261226/ActionAudit/Closeout12/stock_pair.ps1) 的候选生成和回读同票。[Topology11](../../SourceAssets/BareSkinV10_20261226/ActionAudit/Topology11/produce.ps1) 的制作、回读和绑定同票，旧批次目录不能只凭退出码自动续接。已有运行中的旧流程按原逻辑收尾。

### 只读查看计划

对已接入的制作驱动直接传 `-PlanOnly`，或在 `Invoke-QueuedTask.ps1 -Stages` 上传该参数。此模式不排队、不启动脚本中的制作步骤、不创建或复用输出，不可作为后续执行的授权。能查看共用窗口、输入清单、预期新目录和产物、退出标记及发布步骤。计划本身需要已有的输入，缺失或与先前批次冲突时会报告问题。正式执行重新读取输入。无需在每次运行前人工审批计划。

```powershell
& ./Tools/Build/Invoke-QueuedTask.ps1 -Stages $steps -Inputs @($recipe,$module) -PlanOnly | ConvertTo-Json -Depth 5
& ./Tools/Build/Get-BuildStatus.ps1 -RequestId $id -Json
```

判断能否另行提交时，维护者应能说清下一项由哪个持久输入启动、何时前一项已经完成、是否仍有进程或资产锁未退出，以及中途退出后谁负责恢复。任何一项存在疑问时，沿用完整任务。声明文件不全、发布器内部不遵守约定、外部未入队程序直接改写文件等风险，无法靠预览或调度器消除。

以下示例中的路径、参数数组和工作项由原工具提供。脚本内已入队时可直接调用。未内置队列的历史、临时、隔离工程任务使用这些入口或等价的 `Invoke-FpsV3Queue` 回调。命令参数以数组传递，不拼接执行字符串。

```powershell
$gate = './Tools/Build/Invoke-QueuedTask.ps1'
& $gate -Kind Commandlet -ScriptPath $oldScript -Parameters $namedArguments -Remaining $positional
& $gate -Kind Native -Program $compiler -ArgumentList $compilerArguments -RequiredMB 5120
& ./Tools/Build/Invoke-UEHeavy.ps1 -ProjectFile $hostProject -CommandletArguments $ueArguments -AssetMutex
```

只有已确认独立的场次才分别提交。独立场次的调度、资源等待和不依赖私有状态的离线处理留在队列外。每个场次的所有主客机在内部启动和收尾，不逐进程申请窗口。独立场次之间重新排队，遇失败停止本链后续步骤。

```powershell
foreach ($scene in $scenes) {
    & $gate -Kind Review -ScriptPath $oneScene -Parameters @{Run=$scene}
    if ($LASTEXITCODE) { throw "Review failed $scene" }
}
```

Python 独立进程在复制模块、占用端口或启动任何子进程之前调用 [fps_queue.py](fps_queue.py) 中的 `run_queued('Review', __file__)`。示例见 [炮塔专项](../Weapons/TurretFlightStress_20261228/run.py)。从 UE 内部执行的 Python 不应自行排队，由外层 UE 进程持票。子任务只能同步复用仍存活的父窗口。禁止分离子进程后提前返回，禁止在工作体中再次排队等待父进程，禁止在只读场次里夹带发布或编译。外部工具如果已有自己的端口锁，在外层拿队列再进入工具；需要由调度器统一拿端口锁时只在最外层传 `-AssetMutex`。

## 顺序、资源和等待

- [BuildWindow.ps1](BuildWindow.ps1) 保留 V2 的 `Saved/BuildEditor/QueueV2` 数据目录、索引和执行锁。票据、批次和结果增加 `Protocol=3`。同一 Windows 登录会话只允许一个重负载窗口。队列记录只存调度数据，只有原请求进程执行自己的任务。
- 新票默认按提交顺序。连续只读 Review 后的首个 Editor 或 Native 等满 60 秒，或等候期间已让两个只读场次入场，就有一次让行机会。让过一次的队首下一次优先。旧队首沿用原规则，写入、恢复、打包和旧协议构成边界。当前任务永不抢占，等待阈值不承诺开工时间。
- 普通 Editor 的默认合并时间 3 秒，内存采样与此时间重叠。`-MergeSeconds 0` 可取消主动延时。只合并严格兼容的连续请求，封批后新请求先排队，按上述条件判断复用。多次请求保留各自的等待秒数。专用编译、导入、写入和联机批次不合并。
- 从提交时计算等待上限，默认 120 分钟，打包沿用自己的时限。每个队列调用独立计时。到期只结束未获准的本次请求，返回 TimedOut 和退出码 75。已经运行或被纳入运行批次的任务不受排队超时中断。已加载的旧进程保留旧逻辑。
- 内存和提交余量连续采样三次，取得窗口后再次检查。按最低可用内存为每个动作预算 1.5 GiB，保留 1.5 GiB 物理内存及 4 GiB 提交余量。上限 16 路，同时受逻辑核心数、申请上限和内存分档限制。多次大量换出时降到两路。保留 UBA 运行时保护、UBT -WaitMutex、编辑器占用检查和 MCP 批次互斥。
- 状态查询不取执行锁。`-List` 显示已提交的全部请求和原因，Rank 是提交顺序。Next 是当前预计下一位，Priority 说明原因，ReviewTurns 记录前方已获准的只读批次，ReuseOffer 表示前序写入后待核对的候选。默认状态优先跟踪运行中的批次。WaitSeconds、RunSeconds 和 BuildSeconds 分别代表排队、执行窗口和实际构建耗时。LongWait 为等待满两分钟时的标记。遇到外部进程占用只能等自然释放。查询资源受限时显示 ResourceError。
- [BuildInputs.ps1](BuildInputs.ps1) 按照模块的 ConfigureHillsContentIdentity 识别会改变地图联机签名的 CPP。所有源码仍计入构建前后比较。普通小型非反射头只在文件增删时强制刷新依赖图，编辑仍计入完整输入指纹并由 UBT 处理依赖。反射与生成头、世界生成目录、超过 512 KiB 的头、构建规则、源文件增删和受管资产变化保留图刷新条件。无法取得内容摘要时保守处理。新图格式第一次可能触发重新收集。UBT 负责判定实际过期对象。普通编译在输入变化后最多重新排队一次，识别到内存不足时最多降档一次，编译错误和没有占用证据的链接错误直接报告。恢复模式不合并也不重放。
- V3.5 回退资料见[制作索引](../../Docs/Production/README.md)。等所有相关进程退出后按批次差异恢复，保留其他开发改动、排队记录及原始回执。

### 编译监视器协作中止与见错自动早停（2027-01-02）

- [Watch-BuildProgress.ps1](Watch-BuildProgress.ps1)（双击 `Watch-BuildProgress.cmd`）在原有三档调速（`游戏优先 / 自动平衡 / 极速吃满`）下方提供 **「见错自动早停」开关（默认开启）** 与 **「提前中止本轮」按钮**，配置与信号统一写入规范根路径 `Saved/BuildEditor/V4/{tuning.json,cancel-request.json}`（免疫私有开发道 `$fpsV2Logs` 作用域覆盖）。
- **协作式优雅中止**：点击「提前中止本轮」（仅在 `PREPARE/UHT/COMPILE/LINK/VERIFY` 阶段可用，`PUBLISH` 原子替换期禁用）后，仅写入带目标批次 ID 的 `cancel-request.json`；[Build-Editor.ps1](Build-Editor.ps1) 通过 `ProcessStartInfo` + `ReadLineAsync` 每 `250 ms` 轮询信号与早停计时，仅停止本轮 `Build.bat` 拉起的子进程树，正常走 `finally` 清理现场、`BuildIntegrity.py failed` 保护正式 DLL、立即释放 V4.2 队列锁，并跳过 [BuildV4.ps1](BuildV4.ps1) 的 `V4.2-catchup` 自动重试。
- **见错自动早停**：开启 `AutoFailFast`（默认 `true`，缓冲 `4s`）时，即使某次编译传入 `-CollectAllErrors` 或多路重型 Unity 文件仍在排空，检测到首个真实 C++/UHT 报错并等待 4 秒收齐报错上下文后即自动优雅中止（保留 `State='CompileError'` 以便 `BuildIntegrity.py::failed_compile_window` 在下轮自动复用已编好的有效 `.obj`），并在标准输出打印 `[V4.2 提前中止编译]` 中文诊断精要与完整日志路径，供发起会话立即修复；需要禁用早停时可在监视器取消勾选或设置进程环境变量 `FPSGAME_DISABLE_AUTO_FAILFAST=1`。
