---
name: ue5-fluid-vfx-workflow
description: 为 FPSGAME 制作和优化 UE5 流体特效，包括枪口烟、火焰与爆燃余烟、水花与涟漪、毒液与毒池、血液及冰系冷雾；贯通 Mantaflow 烘焙、Niagara、材质、SVT 和运行时性能预算。用于同类效果新增、自然度和可见性调整、透明方块修复及全水体接入；技能数值、枪械动作和怪物 AI 仍走对应领域技能。
---

# 共用规则入口

**第一条（FPSGAME）　文件位置与引用路径。** **收尾只保留各在用分支的最新认可版、必要公共输入和恢复凭据。** 开发中可暂存旧版，收尾前完成依赖迁移，确认退役后直接逐件删除。无法直接删除但可安全移动，或用户指定手动删除时，集中移到对应实盘的 `trash/<批次>/`，保留相对路径并交用户处理。详见[收束工作流](../../skills/fpsgame-storage-cleanup/references/closeout.md)。 从当前工程的[制作目录与功能索引](../../Docs/Production/README.md)和[存储规则第 4.1 节](../../WORKFLOW.md#41-存储分配与文件操作边界)查找对应功能。先确定制作源、正式资产和输出目录，再创建或引入文件。工程 Content 资产用 `/Game/...` 包名引用，制作脚本从工程根或已配置的制作源根解析相对路径。交付时在同一功能条目登记实际位置、引用及备份状态。

**第二条　游戏数据调整同步至桌面总库（用户确定，2026-12-30）。** 后续凡涉及任何游戏数值或数据配置调整（怪物属性/技能、武器公式/改造件、附魔/强化/换弹、随机事件、Buff/Debuff、材料/食物/素材/配方、宝箱/营地奖励等），须先更新对应权威源表或 JSON，再运行 `python -X utf8 Tools/DesignDatabase/build_game_database_xlsx.py` 与 `python -X utf8 Tools/DesignDatabase/validate_game_database_xlsx.py` 过检，并**强制同步更新至桌面主表 `C:\Users\allan\Desktop\FPSGAME_游戏设计数据库.xlsx`**（同时保持工程库 `Docs/Database/FPSGAME_游戏设计数据库_20261230.xlsx` 一致）；后续查阅与更新统一以该桌面文件为准（写入前检查是否被 Excel/WPS 占用，占用时不强关进程）。新建或更新本项目的 `SKILL.md` 时，把本条规则紧随第一条固化于正文开头。

**命中粒子与多次爆发。** 由同一事件的编号和时间派生运动种子。固定网格与顶点程序共同维护 UV 编码、位移包围盒和寿命。每个缓存槽重置独立参数，预算只影响装饰细节。见[追猎脉动粒子与近景预算](../../Docs/Publication/G18Pulse18_20261230/Integration.md#粒子与近景预算)。

本工程实践见[圣泉、溪流与喷泉的水面绑定和联机预算](references/clearwater-surface-lifecycle.md)。

共用流程读取仓库发布快照：[ue5-fluid-vfx-workflow](../_shared/ue5-fluid-vfx-workflow/SKILL.md)，不要叠加旧镜像流程。 为什么：共用流程只维护一个来源，避免工程镜像与个人版本给出相互冲突的步骤。

工程专属规则以当前 AGENTS.md、WORKFLOW.md 和本次用户要求为准。维护源不可用或需要查找未合入的工程经验时，读取[整理前工程资料](LOCAL-HISTORY.md)及原 references；其中历史测试与协调条款不构成执行授权。 为什么：当前用户授权决定操作范围，历史测试与协调记录不能自动成为新任务授权。

本入口随仓库提供共用规则快照；日常修订仍回到个人维护源，发布时更新快照。 为什么：相对链接支持换机阅读，单一维护源避免两套规则分叉。

## 遮住出怪设施内部

需要黑色门腔、隐藏刷怪细节和低成本雾幕时，读取 [黑色遮蔽与雾幕](references/transparency-and-visibility.md#出怪门内的黑色遮蔽与廉价雾幕)。持续遮挡与雾气装饰分别保留，远距关闭装饰不能露出内部。 为什么：「黑色遮蔽与雾幕」已有专属约束与实现入口，集中查阅可避免复制另一套不一致的处理方法。

洞口纯黑半透明烟雾出现夜间自动曝光泛白、高度雾冲淡或外侧漂散过绘时，读取 [洞口纯黑雾幕抗曝光与低过绘预算规范](references/portal-black-mist-exposure-and-budget.md)（`EyeAdaptationInverse` 1:1 抵消曝光、关雾、`48` 枚分层网格入口集中、关 Lumen 卡片与 4 档距离/视锥 Tick LOD）。 为什么：无曝光逆补偿的 Unlit 黑烟在夜间会被自动曝光放大成发光纯白，且广撒面片会浪费大量半透明像素填充率。

## 龙息体积喷流

持续喷火、三维温度场、喷射坐标、主体过白和旧 Sprite 方案归档时，读取 [龙息体积喷流制作与失败经验](references/dragon-volume-production.md)。 为什么：退役判断需要替代物和恢复记录，文件日期或名字不足以证明可删除。

- [武器附着火焰与脚下火环](references/attached-flame-and-fire-ring.md)：2026-10-18 本轮实现经验与恢复边界，按问题读取；不授权自动测试。 为什么：「武器附着火焰与脚下火环」已有专属约束与实现入口，集中查阅可避免复制另一套不一致的处理方法。

## 地面火场与撞击

焚化炉短时黑烟、燃烧声、晚加入时钟与登记／音效预算，读取 [炉体烟火与声音](references/furnace-forge-presentation.md#焚化炉短时烟火与声音)。 为什么：「炉体烟火与声音」已有专属约束与实现入口，集中查阅可避免复制另一套不一致的处理方法。

陨星式爆燃、火环或火焰高度整齐、碎石抢主体时，读取 [地面火场与撞击层次](references/meteor-ground-impact.md)，保留当前制作供体与服务器阶段时钟。 为什么：「地面火场与撞击层次」已有专属约束与实现入口，集中查阅可避免复制另一套不一致的处理方法。

## 折射玻璃能量盾与清泉水盾

制作或扩展零贴图（`+0 MB VRAM`）液态玻璃×水下焦散×流幕×碎裂独立发光护盾（`M_ArcaneGlassShield` V3 / `UArcaneGlassShieldComponent`）或融合水体与翻倍扩散波的清泉水盾（`M_DN_Ward` / `WardSplashISM`），读取 [液态玻璃与清泉水盾规范](references/arcane-glass-shield-and-hydro-ward.md)（中心视野可读窗、`DepthFade 18–20 cm`、`[0.45, 1.75]` 逆曝光钳位、40 槽 ISM 池、专服零开销、Reliable 破盾 `BreakDir` 定向与 `attenuation=null` 3D 衰减门禁）。 为什么：无中心可读窗的折射护盾会糊住怪物出招轮廓，未携带 `BreakDir` 与衰减设置的破盾多播会导致客机碎晶朝向失真与全图 2D 爆音。

## 60 Hz 恒定拓扑 `DNW2` 液柱喷流与四象限 3D 贴地体积雾

制作或升级怪物高速喷流 `UDNWaterSurface`（如 `DA_SC_AbyssFlow` / `M_SC_AbyssFluid`）或分区分色贴地房间烟雾（`M_WhisperQuadrantVolumeFog`，`MD_Volume` 复用丘陵 3D 贴图 `+0 MB VRAM`），读取 [60 Hz DNW2 流体招式与四象限 3D 体积雾规范](../ue5-monster-workflow/references/powered-ragdoll-v3-and-stelecantor-patterns.md#2-中轴裂颅绑定零跳变-60-hz-动作与-dnw2-液柱规范)（`CustomSampleRateHz=60`、`frozen_A_eq_B=0` 亚帧插值与速度拉丝、比尔-朗伯厚度吸收、局部坐标抗远距 `CurlNoise` 拉伸、内侧衔接边 `+220 cm` 单位分解互侵与稳态 MID/Niagara 脏缓存）。 为什么：20 Hz 换帧液柱易呈固体卡顿感，世界坐标 `CurlNoise` 在 `X≈300 m` 地牢会产生条纹拉伸，无单位分解柔边的多区体积盒会在中心留下空缝或硬盒亮脊。

## 写实子弹击水特效（WaterImpactV2）与无头 Niagara 验收

制作或升级子弹击中水面的五层写实水花（`+0 MB VRAM`、`TLM_SURFACE` 防远距/无光照体积黑环、双阶桥接水柱、`User.Ballistic` 脚步分流、5 层水体零火花隔离、4 声道空间水花音与客机复播水花）或在 UE 5.8 无头命令列验证 Niagara 仿真与实拍，读取 [写实子弹击水特效（WaterImpactV2）与 UE 5.8 无头 Niagara 验收避坑规范](references/water-bullet-impact-v2-and-headless-niagara.md)。 为什么：`TLM_VOLUMETRIC_*` 在 50m 外或无光照体积场景会渲染纯黑，命令列缺 `World->FXSystem`、漏强编 `CompileRain(true)` 或 BC7 图集未驻留会导致无头验证出现假阴性与冷加载丢发射器。

## UE 5.8 无头 3A 武器喷流/马赫锥/尾烟 VFX 规范

制作或升级带马赫钻、折射气鞘、加力炭黑尾烟与多 Niagara 系统的 3A 级武器喷流特效时，读取 [UE 5.8 无头 3A 武器 VFX 制作、着色器与联机硬红线](../ue5-weapon-workflow/references/legendary-irons-overheat-firelance-v2-aaa-vfx.md#4-ue-58-无头-3a-武器-vfx-制作着色器与联机硬红线)（静态网格 VFX 禁 Custom 内 `Texture2DSample()` 防 HWRT ClosestHit 报错、`TemporalResponsivenessOutput` 须删资产重建、Niagara CPU VM 用 `smooth()` 并在批量删建间插 `collect_garbage()`、ACES 蓝白驻波低红高蓝配比、`BLEND_ALPHA_COMPOSITE` 炭黑浓烟与 `WeaponTransientFX` 1P→3P 隔离）。 为什么：SM6 硬件光追下 Custom 节点采贴图与未删资产重建 TSR 自定义输出会导致材质静默崩坏或退化棋盘格，无炭黑对比度的加色火焰会在夜间过曝发白。
