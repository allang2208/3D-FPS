# 林道村庄夜袭源码恢复

本批覆盖 2026-12-01 至 2026-12-04 的 108 个工程源码、配置和开发工具路径。以当时已包含林图、补给、怪物及联机基础系统的项目副本为恢复起点。文件索引及顺序见 [integration.json](integration.json)。

1. 将 `integration.json` 的 `implementation` 所列四个新文件从 `Implementation/` 按相对路径放入恢复副本。它们实现普通、精英、领主名册和村庄攻城寻路队列。
2. 在匹配的恢复副本中先执行 `git apply --check --unidiff-zero <补丁路径>`，再合入[共享文件净差异](Integration/night-raid-shared.patch)，覆盖 87 个文件。每个差异只包含本批的增删及定位所需的上下文。
3. 按索引的 `ordered` 顺序合入其余 17 个共享文件的历史差异。编号保留了共享文件先后改写的顺序。对 `patch` 项可在恢复副本的工程根目录使用 `git apply --unidiff-zero <补丁路径>`。上下文不符时按具体代码块移植。
4. 遇到 `generatePatch` 项，从恢复副本的工程根目录运行 `python <批次目录>/Integration/convoy-context.py <stage>`。工具以该步骤的旧源码为输入，向标准输出写出 UTF-8 unified diff；将输出保存为 UTF-8 文件并合入后再继续。三个阶段分别处理停供与资格落盘、共享收据键、次日清怪后的玩家结算。脚本只读工程文件。

12 月 4 日的正式构建在 D 盘开发工程完成。本恢复批次保存当时的功能改动，Git 中较早的工程版本可能还需对应功能的前置批次。护士头文件的一次修改后续已撤回，索引将其列入 `cancelledEdits`。

`Implementation/` 另外保存 7 个已有夜袭核心文件在 12 月 4 日的完整版本。可按索引的 `coreSnapshot` 核对完成恢复后的内容。对已有后续改动的工作副本，按功能移植相应差异，保留该副本的其他功能。
