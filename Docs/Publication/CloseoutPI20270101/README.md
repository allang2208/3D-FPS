# FPSGAME 收束、观者和树精、手枪专项

2027-01-01。发布范围限本轮的制作、规则以及可归属的源码差分。UE 正式包、作者工程、商用原素材、私有 Excel、存档和移交目录留在项目实盘。Git 版本用于源码和流程交接，完整资产仍由项目本地的授权资料提供。

## 使用入口

- [收束工作流](../../../skills/fpsgame-storage-cleanup/references/closeout.md)与[分支核对](../../../skills/fpsgame-storage-cleanup/references/branch-checks.md)说明制作、保留和同卷移交。共享台账按[项目流程](../../Production/CloseoutWorkflow.md)管理。
- [沙鹰标准动作](../../../Tools/AssetHygiene/DesertEagle-B02-20270101/README.md)以 R12 七段母版和 R13 检视数据组装。需另有已核准的本机母版与纹理。独立重建和正式入口复取的两个分支均通过。
- [观者贴地](../../Monsters/watcher-ground-rootseer-v11-20261230.md)、[树精 V10](../../Monsters/rootseer-v10-motion-20261230.md)、[死亡木块](../../Monsters/rootseer-timber-fall-20261230.md)和[紫雾](../../Monsters/rootseer-violet-mist-20261230.md)沿用本机正式资源。已移交的 V11 到 V13 不能充当 V10 的重建输入。没有随此发布推送游戏包或二进制资产。
- M4 动态手套试点维持撤回，仅保留本机技术储备。未将储备接入仓库游戏模块。

## 手枪已接入主线源码

主线基线为 [7e093bcd4](https://github.com/allang2208/3D-FPS/commit/7e093bcd467efb71ba06ad7ba690c4304b2c0e86)。现在直接使用 [角色动作](../../../Source/FPSGAME/Characters/FPSPlayerBodyAnimInstance.cpp)、[装备规则](../../../Source/FPSGAME/UI/ColdSteelPistolPairRules.h) 和 [手枪检查入口](../../../Source/FPSGAME/Weapons/PistolThirdPersonReview.cpp)。旧补丁仅存在于该基线的历史记录中，禁止再次套用。逐文件比较见 [PistolSources.json](PistolSources.json) 的 mainline 部分。根部 members 对应原分支的输入和结果，mainline 下的散列对应集成前后的主线，均按 UTF-8、LF 比较。

原补丁有 6 个新增、21 个修改。在这 21 个修改中，4 个文件的基线相同，14 个与远端内容不同，3 个缺少改动前的文件。按文件逐一检查，14 个无法直接应用，其中 11 个上下文冲突，3 个缺少底稿。只把所需行为移植到远端实现，保留主线已有的其他武器、服装、物品和存档逻辑。

|范围|主线原有情况|本次接入|
|---|---|---|
|角色动作与联机|已有动作配置和每手复制字段，缺少部分动画图和采样赋值|恢复双手动作轨道、源动画混合和腕部交接。G18 弹鼓按侧处理，左轮退出装填即回握。Pit Viper 核对实例、网格和可见部件，再使用激光。换弹起点只在同手、同实例、同供弹方式的连续动作中沿用。|
|装配与时间|服务器已有 MW19 时间表，客户端仍有旧固定时间|双持客户端共用原时间表，左右手分别绑定枪型、动作和供弹状态。补入检视、收枪逻辑以及 Pulse18 双持网格路径。|
|库存与旧档|主线将物品分类函数放在 ColdSteelInventoryTypes.h，库存仍为弹药袋 V1|直接使用现有分类接口。拖放、快装、仓库与隔层均阻止主书副枪，保留主枪副书。合法旧档先尝试放入背包，背包放不下时仅互换两件物品的槽位。检查样本通过正式 AddAmmoToState 写入，按所在分支选用库存读取接口。|
|专用检查|缺 PistolReviewSession.h、PistolDualReview.cpp 和 PistolPairPlaybackReview.inl 的底稿。旧主线直接加载 clips|恢复三份代码并补齐检查类声明、双枪及副手刀入口。使用主线已加载的动作键，缺项记录为失败。沙鹰保留追加编号和 11 个有序组合。区分双手同步检视与交替让位。|

### 依赖范围和检查结果

- 27 个原清单文件已按主线接口接入，另有 9 个支撑文件。查验了对应的头文件引用、检查入口、装备规则、换弹时刻和 9 处五参数射击调用。原动作配置无须改表。本机逐路径确认 20 个身体动作、12 个左右手基础网格、368 个动作包以及 2 个 Pulse18 网格。仅核对路径和源码，不随 Git 发布这些资产。
- G18 标记弹的选择与发射依赖独立的 G18HuntComponent。主线有发射器描述，缺该控制器。保留端口定位和检测，缺控制器时相关检查明确失败。Ferro 专用弹丸及联机检查要求另一版射击 RPC、逐弹丸记录和音频映射，主线使用五参数协议。显式请求 Ferro 或 FerroWire 时报告不支持。没有引入临时的成功结果，也未修改协议或全局弹药存档格式。
- 本机既有双持 36 组和旧档满包 48 组、864 项断言属于原分支的历史证据。本次没有对 Git 集成候选执行 UE 编译、运行时或联机回归，不能据此推断整库可独立构建或验收通过。
