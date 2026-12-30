# 钟尾棘蟒生成时的相机护盾重名 · CameraShieldR1_20261229

> [定稿、保留依赖和恢复](../Publication/HedgeCombatFinal20261230/README.md)以 2026-12-30 清单为准。以下是制作当时的记录，试听、旧导出和临时日志路径仅用于追溯。

## 原因

在蛇的网格异步加载前，`BeginPlay` 经 [RegisterBody](../../Source/FPSGAME/Monsters/BelltailPursuit.cpp) 先登记身体包络。骨骼护盾等待网格可用。原 [AssetsReady](../../Source/FPSGAME/Monsters/BelltailSerpentLord.cpp) 自行创建名为 HeadCamShield 和 NeckCamShield 的球体。随后的身体刷新进入 [EnsureCameraShields](../../Source/FPSGAME/Movement/EntityBodyContact.cpp)，通用头骨分支再次用 HeadCamShield 创建胶囊体。在同一个角色下，UE 不允许用另一种类型替换同名对象，导致生成时退出。调用栈中 Work/V4/Dev 是编译时的源路径。

## 修订

- 蛇的网格装配完毕后，使用现有 ContactProfile 刷新登记。此时不解除或重建玩家穿越租约，不再由角色单独实例化头颈球体。
- 共享接触系统在通用头骨分支之前识别钟尾棘蟒。头部按 throat_core、备用 head 定位，半径 36 cm。颈部按 neck_collar 定位，半径 33 cm。半高等于半径，保持球形范围。两个护盾与躯干防穿模组件使用同一套创建、复用和注销逻辑。专服不创建相机护盾。
- 共享创建入口在原名已经被占用时申请唯一对象名。空闲名称不变。保持只响应 ECC_Camera，未修改受击查询、移动碰撞、技能、音效及网络数据格式。

## 恢复

修订位于 [EntityBodyContact.cpp](../../Source/FPSGAME/Movement/EntityBodyContact.cpp) 的护盾创建与蛇形角色分支，以及 [BelltailSerpentLord.cpp](../../Source/FPSGAME/Monsters/BelltailSerpentLord.cpp) 的网格就绪处理。两处配套保留。无需重新导入资产。

[正式构建回执](F:/FPSGAMEData/ArtProduction/BelltailSerpent/CameraShieldR1_20261229/build_receipt.json) 对应项目 V4.0 批次 `0639341229950078652-159818042803482aae1e3d37de1993c2`。BelltailSerpentLord.cpp 和 EntityBodyContact.cpp 分别为第 9、30 个动作，第 153 步重新链接 UnrealEditor-FPSGAME.dll。共 154 步，正式发布至 green。发布后外层脚本写入自定义回执目录失败，已建目录并从同一批次 QueueV2/Results 原样复制回执，不重复发布。未启动编辑器复现或执行生成与联机测试，本轮按用户要求只在本机隔离。
