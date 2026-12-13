# FPSGAME 玩家方向闪避（2026-09-13）

- 左 Shift 与 Sprint 共用现有输入，短按不超过 0.2 秒后松开闪避，按住仍奔跑；动作中的新点按不排队。默认时长 0.3 秒、距离 300 cm，在玩家默认值 `FPS Movement | Dodge` 调节。 原因：同一输入可能跨动作结束继续存在，取消和恢复时必须保留明确的输入归属。
- 使用原生 CharacterMovement 的 Root Motion Source Override，锁定触发时的水平输入方向；无输入用镜头水平朝向，归一化斜向。解析积分 `p(t)=2t-t²`，以区间差得到每帧位移；保留重力和原 40 cm 台阶，不用无 Sweep 的位置赋值。 原因：高频显示路径会放大重复计算，按变化刷新才能保留同样内容而减少无效工作。
- 无敌状态属于移动组件，在 Actor TakeDamage 事件前拦截伤害，健康组件提供 IsInvulnerable 给中毒／恐惧的施加入口复用；不删除已有状态。完成、取消、传送、销毁均清理本次 Root Motion Source。
- 这是单机接入，没有复制第三方完整移动组件或实现网络输入预测。GitHub 经验和具体文件见工程 `Docs/player-dodge-20260913.md`。
- 按用户规则，未主动运行测试或验收；开发所需构建与运行测试分开报告。 原因：构建只生成可加载产物，不能说明玩法和视觉已经经过用户体验。

## 体力与技能接入

- 后续体力由 `UColdSteelStatusModel` 拥有；`Content/ColdSteelData/stamina.json` 调节初值，`FPSStaminaModel.cpp` 处理按秒消耗、延迟恢复与旧档迁移。实时体力更新仅广播 `OnStaminaChanged`，不逐帧保存或重新装备武器。
- 300 cm 是基础距离；实际距离叠加闪避等级 × 10 cm，消耗为基础体力 × (1 − 等级 × 0.015)，初始 Lv.1、满级 20。成功开始动作才扣体力/获得使用经验，等级变化不改变已启动动作的距离。
- `EnemyAttackDamage.h` 区分敌方近战/远程直击；无敌拦截位置判定成功闪避，并排除持续毒伤、环境来源。每次动作每类奖励一次；技能经验走原有保存事务。新增技能升级通知须依据该通知的 Icon 加载图标，不能复用固定的步枪图标。 原因：持久化需要对应已经完成的业务状态，提前或重复保存会遗漏结果或重复应用收益。
- 具体配置、UI、存档与未测试说明见 `Docs/UI/stamina-dodge-plan-20260913.md`。

## 滑铲下坡最低坡度与最高速度封顶（2026-12-09）

- 随机地牢与丘陵含大量连续微斜坡高度图；若不设触发坡度门槛和速度封顶，玩家可在低缓长坡无限滑铲叠加极速。
- 下坡续滑必须设置合理的最低坡度角门槛（仅达到真实下坡角度才续延滑铲，微坡正常衰减退出）并锁定有效最高滑铲速度 `EffectiveSlideMaxSpeed()`，在保持长陡坡流畅滑行手感的同时彻底封死无限加速漏洞。
- 联机预测必须保持确定性：`FSavedMove_FPSCharacter` 同步保存/重放 `SavedSlideAge`、`SavedSlideRemaining`、`bSavedSlideDownhill`，`UpdateSlide(DeltaSeconds)` 在 `UFPSCharacterMovementComponent` 自治代理与服务端权威同源执行；`FPSDodgeNetwork.cpp` 中的服务端权威滑铲跳起跳水平速度同样按 `EffectiveSlideMaxSpeed()` 钳位，杜绝客机/服务端速度分叉或超速弹射。
