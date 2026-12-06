# 新手教程专用服/客机隔离与即时冲刺滑铲联机预测规范

本文沉淀 `NewPlayerTutorial20261204`（含联机/专服终审）与 `MovementDualWieldTuning_20261202`（2026-12-06 即时冲刺滑铲续调）中的可复用联机与移动网络契约。

## 1. 专用服（`NM_DedicatedServer`）空档案防误启新手教程铁律

- **根因**：`NM_DedicatedServer` 没有本机人类玩家，其 `UColdSteelStatusModel` 默认空白档案（`SavedStage == 0`）。若启动逻辑或视角/任务查询直接把“本地档 `Stage == 0`”当作“首次进图需要开启新手教程”，专用服会在开服时生成封锁空气墙、冻结 `AFPSWeatherManager` 世界时钟、刷出教程僵尸与光柱，并触发 `PreLogin` 拒绝所有玩家加入。
- **硬性守卫**：
  1. 教程自动启动（`AutoBeginIfNeeded` / `TemperateHillsWorld`）、活跃判定（`IsTutorialActive`）、本地存档落盘（`PersistStageToLocalProfile`）及视觉光柱生成（`SpawnBeacon`）必须显式屏蔽 `NM_DedicatedServer`（`World->GetNetMode() == NM_DedicatedServer`）与 `NM_Client` 的本地档回退。
  2. 单人/主机教程推进至终态 `Completed (255)` 后，`Tick()` 必须在首行零开销快返（完成一次性空气墙/光柱/残留怪清场后不再执行任何世界查询）。

## 2. 房主新手教程期联机客机三层禁入与双端对称强制对话

- **统一权威查询**：由单一入口 `UNewPlayerTutorialSubsystem::ShouldBlockMultiplayerGuestJoin(World, &OutReason)` 统一覆盖「活跃教程、房主待完成教程、F6 新玩家测试沙盒」三类场景，并串联三层防线：
  1. **握手前拦截**：在基类 `AFPSGAMEGameMode::PreLogin`（自动覆盖 `ATemperateHillsGameMode` / `AFPSNetGameMode`）直接拒绝远端客机并返回明确原因，杜绝生成 Pawn/PlayerState 与状态污染；
  2. **兜底退房**：在 `UColdSteelNetWorldSubsystem::OnPostLogin`（主机放行之后）兜底拦截无缝切图或异常晚连客机并退回主菜单，不创建影子档；
  3. **入口门禁**：在主菜单联机主机入口 `UTransitLoadingSubsystem::MenuHostRoom` 禁止未完成教程账号开启联机房。
- **强制脚本对话的双端对称放行**：当教程推进需要在远距离强制展开 NPC 对话（如城门击杀第二波增援后升级 Lv.2 强制打开铁匠加点引导）时，客户端弹窗入口与服务端/组件距离校验 `UChapelDialogueComponent::InReach()` **必须对称认可该教程阶段的距离豁免**，且客户端打开对话前须主动收起已打开的 HUD 抽屉或技能树，防止遮挡对话卡片或触发单端校验失败。

## 3. 即时冲刺滑铲（`FLAG_Custom_2`）零首帧拉回与闪避防误触

- **消除 `NM_Client` 首帧拉回**：`FPSGAMECharacter::StartSlide()` 与 `StopSlide()` 改变本地 `bIsSliding` / `bIsSprinting` 状态时，**必须立即在同一函数内同步写回 `UFPSCharacterMovementComponent::bWantsToSlide` 与 `bWantsToSprint`**，绝不可等待下一帧 `Tick()` 同步。否则滑铲触发当帧发出的首包 `FSavedMove_FPSCharacter` 会携带旧的 `FLAG_Custom_2 = 0`，服务端拒绝进入滑铲并在下一包把客机强行拉回 1 帧。
- **零时长门槛同帧响应**：取消持续奔跑时长门槛（`SlideRequiredSprintDuration = 0.0f`，进入地面 `bIsSprinting` 即允许 `CanStartSlide()`）时，必须在 `SprintPressed()` 内立刻调用 `RefreshMovementState()`，保证玩家同一帧同时按下 `Shift + C/Ctrl` 时 `bIsSprinting` 已置位不漏判。
- **清除 `SprintPressedAt` 防极速滑铲跳误触闪避**：冲刺与轻按 `Shift` 闪避共享按键时，`StartSlide()` 入口必须同步重置 `SprintPressedAt = -1.0`，避免玩家执行“瞬时冲刺 → 滑铲 → 跳跃 → 立即松开 `Shift`”连招时落入轻按时间窗而误触发一次额外闪避。
