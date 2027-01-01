# 手枪专项补查 · 运行证据与复核顺序

本次只核查 PI 系列。已结项的手枪制作源 49 项继续沿用 R19。未改游戏逻辑、改造数据、共享检查代码或正式资产。未启动交互编辑器、玩家存档、渲染或主客机联机组。

## 优先处理的三个检查入口问题

### 1. 换弹脚本把备用弹放到了旧字段

[现有弹药脚本](../../../Source/FPSGAME/Weapons/PistolAmmoAudit.cpp#L41)只创建枪械物品，把备用弹写进 `AmmoPouch`。第 66 行还把旧映射用于判断回传。现行 [V2 档案定义](../../../Source/FPSGAME/UI/ColdSteelInventoryTypes.h#L276)在物品数组中维护有效储备。[PouchCount](../../../Source/FPSGAME/UI/ColdSteelAmmoRuntime.cpp#L77)只统计背包或弹药隔间的可携带实体堆。[服务器](../../../Source/FPSGAME/Multiplayer/ColdSteelPistolAuthority.cpp#L69)在无可用弹、也不处于仅补机械动作时拒绝装填。

[原生回执](native/PistolAmmo.json)共 102 个断言，通过 27，未过 75。六枪左右手各 12 个样本都在首次普通换弹被拒。6 类检查各 12 次失败，另有双手共用 5 发储备、旧取消序号、非当前角色请求 3 条依赖前置装填的失败。不能直接归因为 75 个玩法缺陷。脚本调用生产端处理函数，没有经过网络传输。

后续若获准维护共享审查源码，先让检查档通过现行物品接口创建有效弹药堆，再按 `CarriedAmmo` 回读。分别保留零储备、普通换弹、弹种切换、中断、双手共用储备和旧快照回放。每次要先断言夹具中的初始弹量和容器有效。不要改正式弹药来源迁就脚本。

### 2. 双枪上身动作的加载次序

[双持体态入口](../../../Source/FPSGAME/Weapons/PistolThirdPersonReview.cpp#L62)关闭角色和身体组件更新。[检查最初三项](../../../Source/FPSGAME/Weapons/DualPistolStandardsReview.inl#L14)发生在装备循环之前。正式路径在[活动动作组切换](../../../Source/FPSGAME/Characters/FPSPlayerBodyComponent.cpp#L808)时绑定动作，双枪属于[手枪组](../../../Source/FPSGAME/Characters/FPSBodyClipGroups.h#L25)。初始三个上身动作键均未绑定，不能将这个现象等同于包文件丢失。

[双持原生回执](native/DualStandards.json)共 6,868 个断言，通过 6,315，未过 553。除开场 3 条外，右臂 405 条、左臂 145 条躯干深度超过 0.2 cm。最大值来自 M1911 主手、Pit Viper 副手向左移动，右臂 14.90 cm。体态检查采用 Jason，基于网格探针，没有渲染验收。加载问题会影响解读，不能断定正常游戏也有相同穿入量。

- 25 个原厂有序搭配及 8 个右手加件搭配分别通过双枪独立绑定，66 个左右手挂点均正确。
- 578 个动作条件的 1,156 次动作来源检查全部通过。武器、附件各 578 次躯干深度均为零，挂接距离和角度、有限变换、手臂长度与手腕角度均未触发阈值。
- [现有枪型数组](../../../Source/FPSGAME/Weapons/PistolReviewSession.h)和[左右手循环](../../../Source/FPSGAME/Weapons/DualPistolStandardsReview.inl#L18)只覆盖 M1911、G18、Pit Viper、715、RSH-12。沙鹰参与的 11 个有序搭配没有原生体态结果。异款原厂组合也没有逐对运行完整换弹轨迹。

复核应在装备生效后确认动作组和角色真实姿态，再取同一时刻的数据。先比较最大风险样本和互换方向。若仍复现，再定位具体手臂、片段及矫正层。不要直接抬高深度阈值。

### 3. 弹匣、弹壳和接触时钟

[装填与切组回执](native/LoneAndStaff.json)共 218 个断言，通过 178，未过 40。12 条为躯干深度，11 条为释放计数，11 条为落地，4 条为左轮局部装填，2 条为 G18 部件阶段可见性。

- [旧检查](../../../Source/FPSGAME/Weapons/PistolCompletionReview.inl#L121)按角色旧数组计数。现役[左轮弹壳](../../../Source/FPSGAME/Characters/FPSPlayerBodyRevolverReload.cpp#L224)已改由 `URevolverCaseSubsystem` 处理。计数不符时，落地标记从初始值就不成立，不能把两类告警加起来称为 22 次浮空。
- 双枪装填检查手动设置动作和时长。[弹匣唯一释放权](../../../Source/FPSGAME/Weapons/PistolDualWieldCombat.cpp#L296)由每次真实换弹重置，模拟入口没有等价地重新初始化。仅首次 M1911 普通换弹记录到两个新掉落物。其余未观测到新增掉落的实际原因还需用新入口确认。
- [检查脚本](../../../Source/FPSGAME/Weapons/PistolCompletionReview.inl#L30)写死 1.75 / 2.25 秒及固定可见性窗口。[实际时钟](../../../Source/FPSGAME/Characters/FPSPlayerBodyPistolMagazine.cpp#L119)按 MW19、X13 等分支处理。G18 的两条可见性告警须按实际左右手时钟复测。
- 两把左轮在两个槽组的局部装填前置检查仍使用旧备用弹字段。未见后续已成功逐发入膛的证据。

## 已取得的正向证据

[副手近战装备回执](native/OffhandEquip.json)覆盖六枪分别配尼泊尔弯刀、碳钢战斧和晶牙匕首。18/18 通过第一阶段让手、正确单手片段以及末端回待机。交接瞬间最大腕部位移 0.0188 cm，刀尖 0.0163 cm，手部夹角 0.0146°。实测中两把左轮都使用 `A_DW715_draw_first`。未把这些结论外推到配盾、魔法书和火把。

独左激活、切到空组清空、法杖配枪实例匹配、另一组不残留，五把枪在 6/8 与 9/11 两组共 40/40 通过。该组没有沙鹰。主手持书时，[装备槽](../../../Source/FPSGAME/UI/ColdSteelInventoryRules.cpp#L209)可放置副枪，[左枪启动](../../../Source/FPSGAME/Weapons/PistolDualEquipment.cpp#L544)、[服务器开火](../../../Source/FPSGAME/Multiplayer/ColdSteelPlayerHitValidation.cpp#L152)和[服务器换弹](../../../Source/FPSGAME/Multiplayer/ColdSteelPistolAuthority.cpp#L52)却不接纳这个主手类型。反向持书是不同路径。

## 保留的共享依赖

- 715 为 RSH-12 提供骨架和部分动作。已回读 102 条登记供体的源文件和哈希。独立握把、五发与六发、左右装填器及分手动作不可合并。五发左轮的五类前握把须分别核实独左双手支撑与单手使用时的收益限制。
- [沙鹰正式入口](../../../Source/FPSGAME/Weapons/DesertEagleAssets.h#L40)使用 R13 网格和检视，其他基础动作仍取 R12。半自动枪的 MW19 双枪与混持左枪分别取资源。M1911、Pit Viper、沙鹰混持时还有 [V5 左手冲刺分支](../../../Source/FPSGAME/Weapons/PistolPairSprint.h)。
- 68 个枪械手部宿主的材质清单都含 `BareSkinV10`。旧命名的裸手、手套适配骨架继续供多个宿主使用。六枪共用来自 G18 的标记发射器，红激光、祝福激光和手电分别按 RL01、BL01、FL01 的机型座取用。SD-01 独立过滤，不能据此排除实体小圆盾。
- 弯刀、匕首、战斧会共用改造目录键。弯刀和斧头部分纹章按实际刃面替换材质，晶牙匕首按刀身选择浮雕网格。盾的木材替换目标是木质盾身，盾缘和握带还会修改换弹收放时钟。法杖按独立目录读取。

上述入口在本次核验中均为只读。没有生产版本替换、依赖迁移或旧件清退。
