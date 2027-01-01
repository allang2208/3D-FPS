---
name: dsh-delegate-workflow
description: FPSGAME 与 DeepSeek Harness（DSH 桌面端）协同工作流。由主控代理制定策略、约束与 L0 自动校验规则并生成暂存任务包，用户一键粘贴至 DSH 桌面端使用 workbuddy 等模型批量执行文案编写、本地化、数值调参与数据审计并在 DSH 内自检返工，主控代理零全文回读验收并安全合入正式文件。
---

# FPSGAME · DSH 桌面端协同工作流

**第一条（FPSGAME）　文件落盘与引用路径。** **收尾只保留各在用分支的最新认可版、必要公共输入和恢复凭据。** 开发中可暂存旧版，收尾前完成依赖迁移，确认退役后直接逐件删除。无法直接删除但可安全移动，或用户指定手动删除时，集中移到对应实盘的 `trash/<批次>/`，保留相对路径并交用户处理。详见[收束工作流](../../../skills/fpsgame-storage-cleanup/references/closeout.md)。 新建任务、接手已有功能或直接调用领域技能，都先从[制作目录与功能索引](../../Docs/Production/README.md)找到该功能的正式入口，再按[工程存储规则第 4.1 节](../../WORKFLOW.md#41-存储分配与文件操作边界)确定制作源、正式输出和工作文件的位置。游戏内项目资产使用 `/Game/...` 包名，制作脚本从工程根或已配置的源目录拼接相对路径。交付时在同一功能条目登记实际位置和恢复版本。

**第二条　游戏数据调整同步至桌面总库（用户确定，2026-12-30）。** 后续凡涉及任何游戏数值或数据配置调整（怪物属性/技能、武器公式/改造件、附魔/强化/换弹、随机事件、Buff/Debuff、材料/食物/素材/配方、宝箱/营地奖励等），须先更新对应权威源表或 JSON，再运行 `python -X utf8 Tools/DesignDatabase/build_game_database_xlsx.py` 与 `python -X utf8 Tools/DesignDatabase/validate_game_database_xlsx.py` 过检，并**强制同步更新至桌面主表 `C:\Users\allan\Desktop\FPSGAME_游戏设计数据库.xlsx`**（同时保持工程库 `Docs/Database/FPSGAME_游戏设计数据库_20261230.xlsx` 一致）；后续查阅与更新统一以该桌面文件为准（写入前检查是否被 Excel/WPS 占用，占用时不强关进程）。新建或更新本项目的 `SKILL.md` 时，把本条规则紧随第一条固化于正文开头。

## 1. 适用路由（何时用 DSH，何时主控直接做）

- **强烈推荐交由 DSH 执行（省主控 85%–92% token）**：
  - 批量文案编写、润色、中英本地化（道具描述、NPC 对话、任务文本、Lore、UI 提示）。
  - 结构化数值表批量调参、掉落权重矩阵、装备/怪物成长曲线填表与 Python 平衡推演。
  - 大范围字段核查、格式标准化、批量文本/JSON 审计。
- **不建议外包，主控直接完成**：
  - 几行内的单次微调（建包与交接开销大于直接修改）。
  - UE5 二进制 `.uasset` / 蓝图 / 复杂 C++ 联机或渲染管线排查 / D3D12 实拍验收。

## 2. 推荐模型选择（用户打开的 DSH 桌面端）

- **批量文案 / 本地化 / 常规填表 / 数据审计（`--mode copy` / `audit`）**：推荐 `workbuddy / deepseek-v4.1-flash`（思考强度 `max`）。
- **复杂数值建模 / 多表平衡推演（`--mode balance`）**：推荐 `workbuddy / deepseek-v4-pro`（思考强度 `max`）。
- **可选 L1 跨模型盲审**：在 DSH 切换异构模型（如 `workbuddy / kimi-k3.1-pro` 或 `deepseek-v4-pro`，思考强度 `max`）粘贴 `REVIEW_PROMPT.txt`。

## 3. 核心铁律（防“假省钱”与安全边界）

1. **方案 A 暂存隔离**：DSH 只写 `D:/FPS3D/FPSGAME/Work/DshDelegate/<task_id>/outputs/`，禁止直接改 `Source/`、`Content/`、`Config/` 等正式文件。
2. **传路径与契约，不粘全文**：`TASK_SPEC.md` 只给只读源文件路径、公式/文风规则与输出路径，不在对话里粘贴整份大文件。
3. **L0 零主控 token 自检返工**：DSH 写完后必须在 DSH 内自己跑 `validate.cmd`，若 `PACK_STATUS: FAIL` 直接在 DSH 内修复并重跑，直到 `PACK_STATUS: PASS` 再交回主控。
4. **L2 主控禁止默认全文回读**：主控收口时只运行 `validate_pack.py` 看摘要（~150–300 token）并用 `promote_staged.py` 合入看 `git diff --stat`。仅在校验卡死或用户明确要求抽检时，才按行号读取报错片段或不超过 5% 的随机样本。
5. **不碰渠道绕过与后台构建**：不通过脚本修改或绕过任何上游模型服务的渠道/鉴权检测；DSH 任务内不触发 UE 编辑器启动或 `FPSGAMEEditor` 全量编译。

## 4. 标准三步执行流程

### 第一步：主控出包（生成任务单 + L0 校验规则 + 剪贴板启动词）

先按具体任务编写/精修 L0 规则 JSON（或由脚手架生成后补齐 `numeric_fields` / `formulas` / `monotonic_groups` / `text_fields` / `baseline_file`），再调用：

```powershell
python "D:/FPS3D/FPSGAME/Tools/DshDelegate/prepare_dsh_handoff.py" `
  --task-id "<task_id>" `
  --mode copy `
  --title "<任务标题>" `
  --goal "<清晰目标>" `
  --input "Content/ColdSteelData/items.json" `
  --output "items.json=Content/ColdSteelData/items.json|<rules.json>" `
  --spec-file "<可选详细规范.md>" `
  --copy-clipboard
```

出包后向用户提供：
- 推荐 DSH 模型与思考强度；
- 已复制到剪贴板的 1 句 `START_PROMPT`（同时在回复中附短代码块方便手动复制）；
- 任务单路径 `Work/DshDelegate/<task_id>/TASK_SPEC.md`。

### 第二步：用户在 DSH 桌面端执行与自检闭环（0 主控 token）

- 用户切到已打开的 DSH 桌面端，确认模型与最高思考强度后 `Ctrl+V` 回车。
- DSH 写产物至 `Work/DshDelegate/<task_id>/outputs/`，自动执行 `validate.cmd` 并自修至 `PACK_STATUS: PASS`。
- （可选 L1 盲审）若需文风/平衡二次把关，用户在 DSH 换另一模型粘贴 `REVIEW_PROMPT.txt` 只读审查。

### 第三步：主控低 token 复核与方案 A 安全合入

用户回报“好了 / 验收合入”后，主控执行：

```powershell
# 1) 复跑 L0 校验，只看紧凑摘要并刷新 report.json（含防篡改 SHA-256）
python "D:/FPS3D/FPSGAME/Tools/DshDelegate/validate_pack.py" --stage-dir "D:/FPS3D/FPSGAME/Work/DshDelegate/<task_id>"

# 2) PASS 后安全合入（自动备份原文件、写 promote_receipt.json、输出 git diff --stat）
python "D:/FPS3D/FPSGAME/Tools/DshDelegate/promote_staged.py" --stage-dir "D:/FPS3D/FPSGAME/Work/DshDelegate/<task_id>" --from-manifest
```

- 涉及 `player_body.json` 等多任务共享配置时，合入前须额外遵循[共享配置写入与发布](../../Docs/Workflow/player-body-config-publication.md)，不整文件覆盖他人并行改动。
- 完成后仅向用户汇报：校验结果、合入文件清单、备份回执路径及 `git diff --stat`。

## 5. L0 校验器常用规则速查（`validate_artifact.py`）

- **通用**：`format`（`auto`/`json`/`csv`/`text`）、`records_path`（JSON 嵌套键如 `"items"`）、`id_field`、`min_records` / `max_records`、`required_fields`、`non_empty_fields`、`forbidden_substrings`。
- **基线保护**：`baseline_file`、`preserve_all_baseline_ids: true`、`forbid_new_ids: true`。
- **数值类**：
  - `numeric_fields`: `{"damage": {"min": 10, "max": 250, "max_rel_delta": 0.35}}`
  - `formulas`: `[{"name": "dps", "expr": "damage * fire_rate", "min": 60, "max": 450}]`
  - `monotonic_groups`: `[{"group_by": "tier", "order_by": "level", "field": "damage", "direction": "non_decreasing"}]`
- **文案类**：
  - `text_fields`: `{"desc": {"min_chars": 8, "max_chars": 120, "unique": true, "preserve_placeholders_from_baseline": true, "forbidden_terms": ["TODO"]}}`

## 6. 数值平衡调参与大范围数据审计实战流程（2026-12-03 R2 沉淀）

对于跨多张 JSON 表（如 17 份改造表 + 3 份基础公式表）的系统性数值重构或全库数据审计，按以下四段闭环执行：

1. **只读事实提取器先行（`Tools/DshDelegate/extract_*.py`）**：
   - 先用本地 Python 脚本从正式数据 + C++ 公式提取结构化事实包（如各武器 `+10/属性60` DPS/TTK 包络、叠乘上限、品级倒挂、槽位支配关系与 C++ 硬编码常量核查），把紧凑摘要放入 `inputs/`。
   - **禁止**让 DSH 靠猜推断 C++ 运行时公式或直接通读全量源码。
2. **定制 L0 确定性校验器 + `SPEC_EXTRA.md`**：
   - 通用 `validate_artifact.py` 只管结构/单字段上下限；复杂跨表平衡必须配任务专属校验器（例：`Tools/DshDelegate/validate_gunsmith_rebalance_r2.py`），硬校验叠乘上限、同槽无支配、无品级倒挂、`effects[]` 文案与数值 `stats` 零漂移、禁止删改保留条目（如 M249 侧插换弹与现网特殊条目）。
   - 把具体边界与不变量写进 `SPEC_EXTRA.md`，DSH 内自跑 `validate.cmd` 直至 `PACK_STATUS: PASS` 且 0 警告。
3. **L2 主控收口四项必检（合入前防 DSH 机械产物）**：
   - **小数洁癖修整**：将 DSH 机械求解产生的 4 位小数（如 `0.9317`）收口为干净 2 位小数并同步刷新 `effects[]`。
   - **防反向惩罚与传说趋同**：检查通用握把/后托是否被为凑不支配而拉出 `recoil_mult > 1.0` 反向后坐或负体耗，检查传说件是否被压成同质模板；必要时回弹并向用户列出待拍板边界项。
   - **C++ 运行时耦合审计**：同步核查 C++ 消费端是否存在绕开 JSON 的硬编码兜底值（如旧版 `RuneboundHammerTuning.h` 硬写 `1.1`）或漏解析的新字段（如 `WarhammerGunsmith.cpp` 漏读 `normal_attack_stamina_mult`）。
   - **三方合并保并行改动**：合入前用 `before_base` 与当前正式文件做三方比对，保留并行会话新增/更新的条目（如 `iron_sturgeon_red_ridge`），绝不整文件盲覆。
4. **合入后卫生收尾**：
   - `promote_staged.py` 成功并验收后，仅保留回执与改前备份（`promote_receipt.json`、`report.json`、`before_base/`、`backup_before_promote_*/`），将一次性暂存产物（`outputs/`、`rules/`、`TASK_SPEC.md`、`SPEC_EXTRA.md`、`validate.cmd` 及已过时的一轮审计包）归档至 `trash/<task>/`；可复用的提取/校验脚本保留在 `Tools/DshDelegate/`。
