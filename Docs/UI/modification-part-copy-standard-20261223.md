# FPSGAME 武器与装备改造件统一规范与术语标准

> 生效日期：2026-12-23
> 适用范围：全游戏 7 大改造品类（枪械 / 弓 / 近战剑刀斧 / 双手战锤 / 副手盾牌 / 长杖 / 生产工具），覆盖全部 3 个玩家展示面：
> 1. 物品固定详情浮窗 `改造项目` 与悬停 `改造亮点`（`ColdSteelItemTooltip*` / `ColdSteelPinnedEquipment.cpp`）
> 2. 工匠 / 枪匠改造台 `改造件介绍` 与 `数值总览`（`M4GunsmithSelectedDetails.cpp` / `M4GunsmithOverview.cpp` / `M4*Gunsmith.cpp`）
> 3. 改造台部件选件卡药丸与悬浮摘要（`M4GunsmithLayout.cpp` / `ArtisanRefitTray.cpp`）

---

## 一、核心原则（三条铁律）

物品浮窗遵循[装备浮窗标准第 12 节](../../Docs/UI/ui-cold-steel-design-system.md#12-装备浮窗摘要与固定详情)。武器「特殊性质」从 `traits` 选取蓝色 `special`。改造件「特殊效果」使用 `special_effects`，附魔规则仍按原交互展开，两者均不套用蓝色筛选。子卡正文按扣除缩进后的可用宽度换行。

1. **三层严格分离，禁止混写**
   - **Layer 1 · 常驻数值修正（`effects`）**：只放直接、常驻、可量化的数值修正（绿增 / 红减）与极少数形态标签（如 `射击模式 锁定半自动`、`光学倍率 2×`）。**严禁**塞入条件触发长文、外观描写或尾部括号解释。
   - **Layer 2 · 特殊效果分列（`special_effects`）**：所有条件触发、叠层、光环、技能变更、槽位互斥规则**必须**独立放入 `special_effects`，**强制采用 `效果标题｜规则说明` 格式**（全角竖线 `｜` 分隔）。所有 UI 均以独立分节（标题徽标 + 正文分列）渲染，绝不与数值行混排。
   - **Layer 3 · 外观与简介（`description` / `appearance`）**：仅描述材质、工艺与结构外观；物品浮窗中**严禁**在数值缺失时把外观简介冒充数值效果展示（仅纯外观无数值无特效件例外）。

2. **单一词汇权威（Single Source of Truth）**
   - 全游戏同一数值概念只允许存在**唯一中文术语**，登记在 `Source/FPSGAME/UI/ColdSteelWeaponText.h` 与 `Source/FPSGAME/Weapons/GunsmithOptionText.h`。
   - 继承并扩展 `Docs/ItemTooltipStandard20260928.md` 的单位规范：
     - 句式统一：`<规范术语> <±数值><单位>`（术语与符号间保留 **1 个半角空格**；符号统一半角 `+` / `-`；整数不带 `.0`，小数保留 1 位）。
     - 单位间距：`%`、`×`、`°` 紧贴数字；`ms`、`s`、`m`、`cm`、`m/s`、`发`、`层` 前留 1 个半角空格（如 `弹匣容量 +10 发`、`命中宽容半径 +15 cm`、`近战命中减魔冷 -0.5 s`）。
     - 语义色统一：`benefit = +1`（翡翠绿 · 增益）、`benefit = -1`（珊瑚红 · 代价）、`benefit = 0`（中性灰 · 形态说明）。

3. **数值与实算 100% 同步**
   - 任何带 `stats` 的改造件均不得出现「有属性无展示」（典型旧缺陷：`bow-gunsmith.json` 全 25 项弓件此前缺失 `effects`）。
   - `Weapons/GunsmithOptionText.h/.cpp` 作为统一格式化与校验引擎，在目录加载时自动补全并归一化 `FGunsmithOption::Effects` 与 `SpecialEffects`，消除手写漂移。

---

## 二、全游戏统一词缀术语对照表（已清理旧漂移）

### 1. 通用与伤害类
| 规范术语 | 对应字段 | 废弃旧写法（禁止再使用） | 单位 / 方向 |
| --- | --- | --- | --- |
| **基础伤害** | `damage_mult` | `伤害`、`基础物理伤害`（改件卡） | `%` / 高优 |
| **物理伤害** | `physical_damage_mult` | `物伤` | `%` / 高优 |
| **物理攻击力** | `physical_attack_mult` / `physical_attack_add` | `物理攻击` | `%` 或点 / 高优 |
| **魔法伤害** | `magic_damage_mult` | `玩家魔法伤害` | `%` / 高优 |
| **魔法攻击力** | `magic_attack_mult` | `魔法攻击` | `%` / 高优 |
| **暴击率** | `critical_chance_add` / `melee_critical_chance_add` | — | `%` / 高优 |
| **暴击伤害** | `crit_damage_bonus` / `melee_critical_damage_bonus` | `近战暴伤`、`暴伤` | `%` / 高优 |
| **物理护甲穿透** | `physical_armor_penetration` | `物理穿透`、`护甲穿透`、`物理防御穿透`、`改造物理防御穿透` | `%` / 高优 |
| **魔法消耗** | `magic_cost_mult` / `mana_cost_mult` / `magicMpCostPercent` | `魔耗`、`玩家魔法消耗`、`法术耗蓝增减` | `%` / 低优 |

### 2. 枪械专属（Firearm）
| 规范术语 | 对应字段 | 废弃旧写法 | 单位 / 方向 |
| --- | --- | --- | --- |
| **子弹伤害** | `shot_damage_mult` | `伤害` | `%` / 高优 |
| **子弹物理伤害** | `physical_damage_mult` | — | `%` / 高优 |
| **弹匣容量** | `mag_delta` | `弹容量` | ` 发` / 高优 |
| **开镜耗时** | `ads_percent` / `ads_mult` | `开镜` | `%` / 低优 |
| **后坐力** | `recoil_mult` | `后坐`（总览实值行用 `后坐力指数`） | `%` / 低优 |
| **枪械稳定性** | `stability_mult` | `稳定性`、`枪械稳定度`、`稳定` | `%` / 高优 |
| **开火抖动** | `shake_mult` | `抖动` | `%` / 低优 |
| **腰射散布** | `hip_spread_mult` | — | `%` / 低优 |
| **弹丸散布** | `pellet_spread_mult` | — | `%` / 低优 |
| **有效射程** | `range_mult` | `射程` | `%` / 高优 |
| **子弹速度** | `bullet_speed_mult` | `子弹初速` | `%` / 高优 |
| **换弹耗时** | `reload_mult` | `换弹时间` | `%` / 低优 |
| **空仓换弹** | `empty_reload_mult`（独立于普通换弹时） | — | `%` / 低优 |
| **射击间隔** | `fire_interval_mult` / `fire_interval_seconds` | `基础射击间隔` | `%` 或 ` ms` / 低优 |
| **拔出速度** | `equip_speed_bonus` | — | `%` / 高优 |
| **暴击硬直** | `critical_stun_seconds` | — | ` s` / 高优 |

### 3. 弓箭专属（Bow）
| 规范术语 | 对应字段 | 说明 | 单位 / 方向 |
| --- | --- | --- | --- |
| **单箭伤害** | `shot_damage_mult` | 整箭面板伤害倍率 | `%` / 高优 |
| **穿心箭伤害** | `piercing_damage_mult` | 穿心箭专属倍率 | `%` / 高优 |
| **拉弓速度** | `draw_speed_bonus` | 加算速度（统一消除 `拉弓速度加成` 漂移） | `%` / 高优 |
| **拉弓耗时** | `draw_mult` | 拉弓时间倍率 | `%` / 低优 |
| **搭箭耗时** | `nock_mult` | 搭箭时间倍率 | `%` / 低优 |
| **节拍判定窗口** | `rhythm_window_bonus` | 节拍放箭窗口扩展 | `%` / 高优 |
| **持续拉弓耗体** | `charge_stamina_mult` | 满弓维持每秒耗体 | `%` / 低优 |
| **瞄准晃动强度** | `sway_mult` | 蓄力准星晃动 | `%` / 低优 |
| **子弹速度** | `speed_mult` | 箭矢飞行速度（沿用 `ProjectileSpeed`） | `%` / 高优 |

### 4. 近战与战锤专属（Melee / Warhammer / 1H Knife & Hatchet）
| 规范术语 | 对应字段 | 废弃旧写法 | 单位 / 方向 |
| --- | --- | --- | --- |
| **攻击速度** | `attack_speed_mult` | `攻速`、`挥击速度` | `%` / 高优 |
| **最大攻击距离** | `range_mult` | `有效射程`（严禁用于近战！）、`距离`、`攻击距离` | `%` / 高优 |
| **体力消耗** | `stamina_mult` | `体力` | `%` / 低优 |
| **普攻体力消耗** | `normal_attack_stamina_mult` | `普攻体耗` | `%` / 低优 |
| **重击体力消耗** | `heavy_release_stamina_mult` | `重击体耗`、`重击出手体力消耗` | `%` / 低优 |
| **格挡体力消耗** | `block_stamina_mult` | `格挡体力` | `%` / 低优 |
| **格挡伤害减免** | `block_reduction_mult` | `格挡减伤` | `%` / 高优 |
| **闪避体力消耗** | `dodge_stamina_mult` | `闪避体力` | `%` / 低优 |
| **奔跑体力消耗** | `sprint_stamina_mult` | `奔跑体力` | `%` / 低优 |
| **韧性伤害** | `toughness_damage_mult` | `削韧倍率`、`削韧`（总览实值行用 `韧性伤害倍率`） | `%` / 高优 |
| **命中硬直时间** | `hit_reaction_mult` | `硬直时间`、`造成硬直时间` | `%` / 高优 |
| **攻击击退距离** | `knockback_mult` | `击退效果`、`攻击造成击退` | `%` / 高优 |
| **重击伤害** | `heavy_damage_mult` / `heavy_damage_add` | — | `%` / 高优 |
| **重击蓄力速度** | `heavy_charge_speed_bonus` | `蓄力速度`、`重击蓄力速度加成` | `%` / 高优 |
| **重击韧性伤害** | `heavy_toughness_mult` | `重击削韧` | `%` / 高优 |
| **快速近战伤害** | `quick_combat_damage_add` | `快速近战倍率` | `%` / 高优 |
| **快速近战击退** | `quick_combat_knockback_mult` | `快近击退` | `%` / 高优 |
| **快速近战韧性伤害** | `quick_combat_toughness_mult` | `快近削韧` | `%` / 高优 |
| **弹反判定时间** | `parry_window_mult` | `弹反窗口` | `%` / 高优 |
| **所有技能冷却** | `skill_cooldown_mult` | `技能冷却` | `%` / 低优 |
| **武技冷却** | `martial_cooldown_mult` | `武技冷却时间` | `%` / 低优 |
| **武技判定范围** | `martial_range_mult` | `武技范围` | `%` / 高优 |
| **魔法技能冷却** | `magic_cooldown_mult` | `魔法冷却`、`魔法技能冷却时间` | `%` / 低优 |
| **击杀恢复体力** | `kill_stamina_max_ratio` | `击杀回体力` | `%` / 高优 |
| **近战命中减魔冷** | `cooldown_reduce_seconds_per_hit` | — | ` s` / 高优 |

### 5. 副手盾牌专属（Shield）
| 规范术语 | 对应字段 | 废弃旧写法 | 单位 / 方向 |
| --- | --- | --- | --- |
| **物理防御 / 魔法防御** | `physical_defense_mult` / `magic_defense_mult` | `盾牌防御力`、`盾牌魔法防御` | `%` / 高优 |
| **防御体力消耗** | `guard_stamina_mult` | `防御时体力消耗` | `%` / 低优 |
| **防御远程耗体** | `guard_ranged_stamina_mult` | `防御远程攻击时体力消耗` | `%` / 低优 |
| **防御魔法耗体** | `guard_magic_stamina_mult` | `防御魔法攻击时体力消耗` | `%` / 低优 |
| **防御时伤害减免** | `block_reduction_add` | — | `%` / 高优 |
| **防御反伤近战** | `guard_melee_reflect_ratio` | `防御时返还20%近战伤害`、`防御时返还近战伤害` | `%` / 高优 |
| **近身盾技伤害** | `non_throw_shield_skill_damage_mult` | `非飞盾盾系武技伤害` | `%` / 高优 |
| **盾技冷却** | `shield_skill_cooldown_mult` | `盾系武技冷却时间` | `%` / 低优 |
| **复仇飞盾冷却** | `shield_throw_cooldown_mult` | `复仇飞盾冷却时间` | `%` / 低优 |
| **全动作体力消耗** | `action_stamina_mult` | `所有动作体力消耗` | `%` / 低优 |
| **全武技冷却** | `martial_cooldown_mult` | `所有武技冷却时间` | `%` / 低优 |
| **举盾与收盾速度** | `guard_raise_speed_mult` | — | `%` / 高优 |
| **防御时移动速度** | `guard_move_speed_mult` | — | `%` / 高优 |

### 6. 生产工具专属（Tool）
| 规范术语 | 对应字段 | 废弃旧写法 | 单位 / 方向 |
| --- | --- | --- | --- |
| **采集产出** | `harvest_yield_mult` | — | `%` / 高优 |
| **采集伤害** | `harvest_hits_add` | — | `%` / 高优 |
| **采集距离** | `harvest_reach_mult` | — | `%` / 高优 |
| **命中宽容半径** | `harvest_radius_add_cm` | — | ` cm` / 高优 |
| **额外产出几率** | `bonus_harvest_chance` | `额外产出概率` | `%` / 高优 |
| **攻击速度** | `attack_speed_mult` | `挥击速度`（彻底废除！） | `%` / 高优 |
| **最大攻击距离** | `combat_reach_mult` | `攻击距离` | `%` / 高优 |

---

## 三、附魔效果标准化与浮窗交互规范（全 18 条附魔）

1. **浮窗合并呈现（绝不隐藏核心/实时参数）**：
   - 固定详情右翼 `附魔效果` 卡片**上半区始终常驻显示**常驻数值词条（两列对齐）与实时计算参数（如 `感电的` 当前等级闪电伤害与衰减、`涡轮增压` 射速爬坡、`苍龙` 蓄能/增幅等）；
   - 右上角按钮统一使用纯 ASCII 符号 **`完整规则 +`** ↔ **`收起规则 -`**（严禁使用 `Noto Sans SC` 易缺字的 `▴`/`▾` 三角符号）；点击展开时在**下方追加**完整规则子卡，**严禁替换或隐藏上方基本数值**。
2. **附魔描述与术语统一规格（`Content/ColdSteelData/enhancement.json` 与 `items.json` 卷轴同源）**：
   - 全部附魔 `description` 强制采用 **`短标题｜标准说明`** 分段结构（如 `常驻加成｜...` / `放电触发｜...` / `击杀连锁｜...` / `周期与清除｜...`），浮窗与附魔台均自动按 `◆ 短标题` + 缩进正文分列排版，禁止出现大段无分段散文墙。
   - 术语、单位与符号 100% 沿用本文第二节改造件规范：距离统一 `m`（禁 `米`）、时间统一 `s`（禁 `秒`）、倍率统一 `×`（禁 `倍`）、暴击伤害统一 `%`、法力统一 `魔法值`（禁 `蓝`/`法力`）、枪械稳定统一 `枪械稳定性`（禁 `武器稳定性`）、符号统一半角 `+`/`-` + 单空格。
   - 适用范围由 `restriction` 徽标统一承载，`enhancement.json` 正文不再重复“仅限某某武器”废话。

---

## 四、数据校验门禁

新增或修改任意改造目录 JSON 或 `enhancement.json` 后，必须运行 `python Tools/UI/validate_modification_copy_standard.py` 并全部满足：
1. 所有含非平凡 `stats` 的改造件，加载后 `FGunsmithOption::Effects` 均非空且与真实 `stats` 同步。
2. 改造件 `special_effects` 与附魔 `enhancement.json` 的 `description` 中 **0 条**缺少 `｜` 分隔符（全部为 `效果标题｜规则说明`）。
3. `effects[].text` 与附魔描述中 **0 处**禁用旧词/非标单位（如近战 `有效射程`、工具 `挥击速度`、`削韧倍率`、`枪械稳定度`、`弹容量`、`换弹时间`、`近战暴伤`、`盾牌防御力`、`米`/`秒`/`不耗蓝`/`武器稳定性` 等），且全部遵守 `<规范术语> <±数值><单位>` 格式。
