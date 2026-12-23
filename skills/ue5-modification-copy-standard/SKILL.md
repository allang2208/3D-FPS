---
name: ue5-modification-copy-standard
description: FPSGAME 全 7 大品类武器与装备改造件统一文案/词缀规范、特殊效果分列标准与浮窗附魔详情规则。凡新建或修改枪械、弓、近战剑刀斧、战锤、副手盾牌、法杖、生产工具的改造件目录 JSON、加载器、改造台介绍/总览、物品浮窗或附魔卷轴时自动激活。
---

# FPSGAME 改造件统一规范、术语标准与附魔详情规则

**第一条（FPSGAME）　文件位置与引用路径。** 从当前工程的[制作目录与功能索引](../../Docs/Production/README.md)和[存储规则第 4.1 节](../../WORKFLOW.md#41-存储分配与文件操作边界)查找对应功能。先确定制作源、正式资产和输出目录，再创建或引入文件。工程 Content 资产用 `/Game/...` 包名引用，制作脚本从工程根或已配置的制作源根解析相对路径。交付时在同一功能条目登记实际位置、引用及备份状态。新建或更新本项目的 `SKILL.md` 时，把这条规则保留为正文第一条。

完整权威标准见：[改造件统一规范与术语标准](../../Docs/UI/modification-part-copy-standard-20261223.md) 与 [配件详情编写标准](../_shared/ue5-weapon-workflow/references/attachment-detail-presentation.md)。

## 四条硬门禁（新增/改动改造件、装备或附魔必守）

1. **三层严格分离，禁止混写**
   - **`effects`（常驻数值修正）**：只放直接、常驻的量化修正与极少数短形态标签（如 `射击模式 锁定半自动`）；**严禁**塞入条件触发长文、外观描写或尾部括号解释（如 `（50%→65%）`）。任何含非平凡 `stats` 的改造件（尤其是弓、近战符文）均不得遗漏 `effects`。
   - **`special_effects`（特殊效果分列）**：所有条件触发、叠层、光环、技能改造与槽位互斥规则**必须**独立写入 `special_effects`，**强制采用 `效果标题｜规则说明` 格式**（全角竖线 `｜`），在物品浮窗 `改造项目` 与改造台 `改造件介绍` 均以独立 `特殊效果` 分节逐条分列呈现。
   - **`description` / `appearance`（外观简介）**：仅描述材质工艺与外观特征，绝不在数值缺失时冒充改造数值。

2. **单一词汇与统一排版**
   - 唯一词源：`Source/FPSGAME/UI/ColdSteelWeaponText.h`；统一格式化/拆分引擎：`Source/FPSGAME/Weapons/GunsmithOptionText.h/.cpp`（目录加载器统一调用 `ColdSteelGunsmithText::NormalizeOption(Part, Domain)`）。
   - 句式铁律：**`<规范术语> <±数值><单位>`**（术语与符号间留 1 个半角空格，ASCII `+`/`-`；`%`/`×`/`°` 紧贴数字；`ms`/`s`/`m`/`cm`/`m/s`/`发`/`层` 前留 1 空格）。
   - **禁用漂移旧词**：近战/工具严禁写 `有效射程`（须用 `最大攻击距离`），工具严禁写 `挥击速度`（须用 `攻击速度`），全品类禁用 `削韧倍率`（→`韧性伤害`）、`稳定性/枪械稳定度`（→`枪械稳定性`）、`子弹初速`（→`子弹速度`）、`弹容量`（→`弹匣容量`）、`换弹时间`（→`换弹耗时`）、`物理穿透/护甲穿透/改造物理防御穿透`（→`物理护甲穿透`）、`近战暴伤`（→`暴击伤害`）、`盾牌防御力`（→拆为 `物理防御` + `魔法防御`）、`魔耗/法术耗蓝增减`（→`魔法消耗`）、`额外产出概率`（→`额外产出几率`）。

3. **附魔卷轴与固定详情「完整规则 + / 收起规则 -」合并规范**
   - 新增或调整附魔卷轴时，须在 `Content/ColdSteelData/enhancement.json` 完整填写 `restriction` 与结构化 `description`（**强制使用 `短标题｜标准说明` 分段**，与改造件同享 `m`/`s`/`×`/`%`/`魔法值`/`枪械稳定性`/ASCII `+`/`-` 统一术语单位，同步更新 `items.json` 对应卷轴 `desc`）。
   - 固定详情右翼 `附魔效果` 卡片采用**常驻数值在上 + 完整规则在下追加展开**：点击 **`完整规则 +` / `收起规则 -`**（禁易缺字 `▴`/`▾`）只展开/收起下方完整规则，**绝不隐藏上方常驻属性与实时计算技能数值**。

4. **改表必过离线校验门禁**
   - 修改 `Content/ColdSteelData/` 下任意改造目录 JSON 或 `enhancement.json` 后，必须执行：
     ```powershell
     python Tools/UI/validate_modification_copy_standard.py
     ```
     确认 `violations=0 bad_spacing=0 nopipe=0 missing_bow=0 enchant_violations=0` 且零误改 `stats` / `effects`。
