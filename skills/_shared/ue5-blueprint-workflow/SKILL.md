---
name: ue5-blueprint-workflow
description: UE5.6-UE5.8 Blueprint graph workflow for feature implementation, input events, node wiring, and graph validation. Use when requests involve adding Blueprint logic, keyboard input behavior, function chains, event graph edits, or pin-level connection guidance.
---

# 蓝图编辑工作流

**第一条（FPSGAME）　文件位置与引用路径。** **收尾只保留各在用分支的最新认可版、必要公共输入和恢复凭据。** 开发中可暂存旧版，收尾前完成依赖迁移，确认退役后直接逐件删除。无法直接删除但可安全移动，或用户指定手动删除时，集中移到对应实盘的 `trash/<批次>/`，保留相对路径并交用户处理。详见[收束工作流](../../../skills/fpsgame-storage-cleanup/references/closeout.md)。 以含 `FPSGAME.uproject` 的当前工程根为准，先读 `Docs/Production/README.md` 和 `WORKFLOW.md` 第 4.1 节。先确定制作源、正式资产和输出目录，再创建或引入文件。工程 Content 资产用 `/Game/...` 包名引用，制作脚本从工程根或已配置的制作源根解析相对路径。交付时在同一功能条目登记实际位置、引用及备份状态。

**第二条　游戏数据调整同步至桌面总库（用户确定，2026-12-30）。** 后续凡涉及任何游戏数值或数据配置调整（怪物属性/技能、武器公式/改造件、附魔/强化/换弹、随机事件、Buff/Debuff、材料/食物/素材/配方、宝箱/营地奖励等），须先更新对应权威源表或 JSON，再运行 `python -X utf8 Tools/DesignDatabase/build_game_database_xlsx.py` 与 `python -X utf8 Tools/DesignDatabase/validate_game_database_xlsx.py` 过检，并**强制同步更新至桌面主表 `C:\Users\allan\Desktop\FPSGAME_游戏设计数据库.xlsx`**（同时保持工程库 `Docs/Database/FPSGAME_游戏设计数据库_20261230.xlsx` 一致）；后续查阅与更新统一以该桌面文件为准（写入前检查是否被 Excel/WPS 占用，占用时不强关进程）。新建或更新本项目的 `SKILL.md` 时，把本条规则紧随第一条固化于正文开头。

- 只在用户要求蓝图实现、修改或排障时使用本流程；后台制作和必要编译遵守[开发规则](../ue5-auto-assistant/references/editor-open-development.md)，不自动运行检查、PIE 或验收。原因：图编辑授权不包含运行游戏或额外测试。
- 先确定目标资产、图和已有输入方式，再用“事件 → 条件/调用 → 状态与输出”说明本次改动。原因：目标图与输入上下文决定节点应该接在哪条执行链上。
- 沿用项目已有的按键或 Enhanced Input 入口；需要新输入系统时使用项目实际支持的 `UInputAction`、`UInputMappingContext`。原因：重复入口或两套绑定同时生效会让同一次输入触发多次。
- 工具名称、操作和参数以当前已读 schema 为准；工具确实支持专用输入节点及复用参数时使用它们。原因：历史 `blueprint_modify`、`add_input_key_event` 等名称不保证在当前桥中存在，硬编码会阻断合法的编辑路径。
- 复用已有变量、函数和入口，只添加本次行为需要的节点；不规定逻辑节点的最少数量。原因：直接调用一个已有函数也能完成需求，凑节点只会增加图的复杂度。
- 按实际节点签名连接执行引脚和数据引脚；重载、类型转换和潜伏节点按该节点语义处理。原因：相同显示名称的节点可能具有不同引脚和异步时序。
- 需要成功与失败两条路径时分别连接，并保留原有状态写入与副作用的先后次序。原因：统一改成“先写状态再调用”可能改变现有失败回滚或异步行为。
- 保存实际修改的蓝图；必要的蓝图编译属于资产制作，用户未要求时不追加引脚巡检、输入去重检查或运行验证。原因：保存与编译用于产物落盘，运行效果仍需单独证据。
- 交付说明修改资产及最终执行链，并注明未测试；若遇到无关编译错误或资产锁，只报告具体阻塞并继续独立工作。原因：用户需要知道已保存的范围及尚未完成的接入，不能把无关问题扩成整项目改造。

## 按故障读取的 API 线索

以下是定位入口，具体签名以工程使用的引擎和插件为准；不承诺未来 UE 小版本的工具能力。原因：接口存在性和工具暴露范围由实际安装版本决定。

| 场景 | 入口 | 保留原因 |
| --- | --- | --- |
| 普通键盘与函数事件 | `UK2Node_InputKey`、`UK2Node_CallFunction`、`UK2Node_CustomEvent` | 帮助区分输入节点、函数调用与自定义事件的职责。 |
| Enhanced Input | `UK2Node_InputActionEvent`、`UEnhancedInputLocalPlayerSubsystem`、`UEnhancedInputComponent` | 输入资产、上下文注册和组件绑定是不同的触发环节。 |
| 引脚连线失败 | 当前节点类型、真实引脚名称、类型与重载 | 对应关系明确后才能修复连接，不需要猜测节点类。 |
| 用户要求排查输入不触发或重复触发 | 当前输入上下文、焦点、入口及绑定路径 | 这些路径直接决定事件是否分派及分派次数。 |
