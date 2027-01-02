# 近期收束台账操作

先读[近期工作流](../../../Docs/Production/CloseoutWorkflow.md)。主表固定为[唯一制作源收束台账](../../../Docs/Production/outputs/01a2c531-56c9-7e02-be13-bb10765ae3aa/FPSGAME_唯一制作源收束台账.xlsx)，不要另建待办 Excel。用户只需说明工作范围，由执行会话准备下列文件和命令。示例不构成开工指令。

## 只读核表

物品 ID 和带连字符的项目编号按完整标识匹配。型号末尾的数字不能再接数字，避免 M24 命中 M249。普通词和目录仍可局部匹配，命中行须回看原始回执及使用角色。

每次开工或接续都先查正式 Excel，汇报前再按同一对象回读。用下文的随附 Python 执行 `python -B -X utf8 Tools/AssetHygiene/CloseoutBoard/lookup.py ue_m24 LG-SR03 BeforePublish`，按任务替换关键词。无关键词时只显示版本和未结任务。多词任意匹配，按工作表和行号定位。默认列出全部命中，`--limit 20` 只限制显示。工具只读，不申请锁、不写表、不改资产。查到后回到原行及其证据，按[核表步骤](../../../Docs/Production/CloseoutWorkflow.md#开工和汇报前先核表)判断能否列为新候选。

## 每次操作

在 `FPSGAME` 工程根执行。采用本会话表格技能提供的 Codex 随附运行库，将其 `dependencies` 目录作为下方 `$Deps`。Python 必须与 Node 配套。首次启用使用桌面版 `26-1221-1159-0`。若旧缓存运行库导致历史步枪公式重算结果变化，停止发布并换用随附桌面版本，禁止修改历史公式或放宽比对。

```powershell
$Py = Join-Path $Deps 'python/python.exe'
$Tool = 'Tools/AssetHygiene/CloseoutBoard/manage.py'
$Request = "Work/CloseoutBoard/$env:CODEX_THREAD_ID/request.json"
& $Py -B -X utf8 $Tool list
& $Py -B -X utf8 $Tool prepare $Request
# 读取回执及本会话 preview-*.png，核对后使用上一步打印的 32 位批次 ID
& $Py -B -X utf8 $Tool publish $Batch
```

- `list` 只读。工作簿历史页另行查阅。先按当前用户指令及历史项拟定数组，保存为 UTF-8 的 `request.json`。各会话只使用自己的 `CODEX_THREAD_ID`，工具从进程环境读取，禁止手填其他会话 ID。
- `prepare` 读取主表快照，应用增量并将候选、快照、变更、预览与回读记录放在 `Work/CloseoutBoard/<会话>/<批次>/`。运行库联接位于本会话临时目录。复用同会话已有的 `node_modules` 联接时，可把其父目录设为 `FPS_BOARD_RUNTIME_DIR`，目录路径须含当前会话 ID 且指向配套运行库。
- `publish` 核对证据哈希与最新主表，先备份并回读至 `F:/FPSGAMEData/RetiredSources/待转存NAS/收束台账/<原表哈希>/`，再一次替换。沙箱需要批准 F 盘写入或创建运行库联接时按当前工具权限流程处理。只认正式表和 `published.json`。每次登记、变更、打勾都须完整走一轮。一次可包含多条同阶段操作。
- 若文件忙、变更冲突、旧页数据变化、未能保存或缺少回执，不能宣称登记成功。保留本地清单，刷新后重新判断哪些增量仍需提交。不要循环重试旧批次。只在写表时使用短锁，其他工具也必须遵循同一锁和版本比对。锁文件留存无妨，锁由操作系统管理，不靠删除文件解锁。
- `init` 仅供首次建页，本项目已完成，禁止再运行。已核销或历史页不由该命令重建。表内“手枪”A12 是范围说明，原始 49 项结论不变。

## 登记与认领

生产项写清实际物理目录或完整文件名。相对路径从工程根解析，`Content/` 自动解析到 F 盘。自己的受影响源和输出进入 `writes`，公共输入进入 `reads`。专项核验仅填写 `reads`。不要把整个工程列作自己的写入范围，不要塞入模糊通配符。示例中的项目和文件仅说明格式。

```json
[
  {
    "op":"add", "id":"WP-EXAMPLE-BODY-R01", "name":"示例武器的枪身",
    "kind":"制作收束", "scope":"收束认可枪身，保留共用骨架及其他分支",
    "base":"认可修订号和正式入口",
    "writes":["SourceAssets/Example/Body"], "reads":["SourceAssets/Shared/ExampleRig"]
  },
  {
    "op":"add", "id":"WP-EXAMPLE-BIND-R01", "name":"示例武器的绑定",
    "kind":"专项核验", "scope":"对照该分支正式绑定和共用骨架",
    "base":"认可修订号和绑定表", "reads":["SourceAssets/Shared/ExampleRig","SourceAssets/Example/Body"]
  }
]
```

先发布完整计划。再对一项提交 `[{"op":"start","id":"WP-EXAMPLE-BODY-R01"}]`。已有“待安排”行可以按指令直接 `start`，不再 `add`。路径重叠时先保留计划，推进不冲突的项目。已计划、进行中、受阻只能由原会话更新。已完成行只读。已计划不占用生产资料，进行中和受阻保护已登记范围。

- `block` 用 `note` 记录受阻位置、保留范围和缺失条件，再次 `start` 前重新核定现场。
- `release` 只允许原会话对已经停工的受阻项或未开始的计划项使用，必须填写 `note` 说明交接现场，不清除明细。由用户授权的下一会话再认领。
- `result` 用于分批登记手枪专项明细。每行需有真正的观察或排除依据。举例 `[{"op":"result","id":"PI-DUAL","results":[{"case":"HG01-HG02","receipt":"Docs/Production/Example/pair.json"}]}]`。回执 JSON 需包含同一 `id`、非空的证据文件路径数组 `files` 和 `cases` 映射，例如 `{"HG01-HG02":"通过"}`。结论限定为“通过”“确认排除”“受阻”。记录到文件中的编号必须能追至对应原始证据。待判定不能算排除。
- `done` 发布一项的结论，如 `[{"op":"done","id":"WP-EXAMPLE-BODY-R01","receipt":"Docs/Production/Example/closeout.json"}]`。同一专项可以在最后一批 `result` 后接 `done`。工具回读该任务所有关联明细、证据路径，并在正式表核对勾和汇总。不要直接手填勾。

## 结项回执

保存于该功能的正式证据目录。下方示例的路径须换为真实文件。两类任务共同必需 `id`、原行逐字对应的 `base` 与 `scope`、`files`、`passed`、`blocked`。专项核验只用这六项和可选的 `note`，明细另按上文登记。制作收束还需其余阶段字段。

```json
{
  "id":"WP-EXAMPLE-BODY-R01",
  "base":"认可修订号和正式入口",
  "scope":"收束认可枪身，保留共用骨架及其他分支",
  "files":["Docs/Production/Example/consumers.json"],
  "passed":true, "blocked":[],
  "backupVerified":true, "sharedChecked":true,
  "isolated":true, "officialVerified":true,
  "migration":"已迁移", "retirement":"已人工清退",
  "stages":{
    "backup":"F:/FPSGAMEData/RetiredSources/待转存NAS/示例/批次/回读.json",
    "migration":"Docs/Production/Example/migration.json",
    "rebuild":"Docs/Production/Example/isolated.json",
    "official":"Docs/Production/Example/official.json",
    "retirement":"Docs/Production/Example/manual.json"
  },
  "note":"说明保留的公共依赖、消费者和恢复位置"
}
```

迁移可填写“已迁移”或“无替换”。处置可填写“已人工清退”“无需清退”或“已移交 trash”。各状态都需要证据。工具校验结构、归属和主表回读。执行人另行核对实物和移交结果。对话被打断时以最后一次主表发布为准。

## 同卷移交

按[收束工作流](../../../skills/fpsgame-storage-cleanup/references/closeout.md)，确认退役后当次人工清退。用户明确要求手动删除、不要 NAS 时，使用 `publish <批次> --local-trash`，主表改前快照改存同卷 `trash/CloseoutBoard/<会话>/<原表哈希>/`。此选项不移动任何制作资料。发布前照常比对主表、证据和其他工作表。

“已移交 trash”的 `stages.retirement` 指向 trash 外的 JSON。记录同一任务 `id`、`verified=true`、`pendingUserDeletion=true`、`releasedBytes=0`。非空 `items` 逐件填写实际绝对路径 `source`、`target`、`bytes` 和 `sha256`。核对同卷文件身份和目标散列后才可核销。此勾表示移交完成，磁盘空间由用户删除后才释放。
