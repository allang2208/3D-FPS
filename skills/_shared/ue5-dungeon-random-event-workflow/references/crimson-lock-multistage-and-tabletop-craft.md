# 红标事件预锁门闸、多阶段防逃逸联机同步与高精桌面道具工艺规范

本参考沉淀自树篱迷宫专属红标事件 **「诡异的深渊断桥 (`hedgeCursedBridge`)」**、**「午夜无人茶会 (`phantomTeaParty`)」**、全 10 项红标过渡房预锁闭环与 **「入口营地 V3.2」** 升级（2026-12-25～26，均已完成编链与 UE 5.8 `-NullRHI`/D3D12 无头核验、`runtime_tested=false`），适用于后续所有高危红标事件、多轮递增抉择事件及近景高精桌面/流体交互道具开发。

---

## 1. 过渡房红标事件预锁 Exit 门闸与可重复伏击保护

1. **只锁出口（Exit）、绝不锁入口或跨路通道**：
   - 凡满足 `IsHighRiskCrimsonEvent() && !IsMimicCaller()` 的过渡房红标事件，房间生成时由权威端调用 `BindCrimsonEventRoomLock(RoomCode, Node)`：置位 `Node->SetLocksExitGate(true)`，仅对非 `IsEntryOnlyGate()` 且属于出口方向的 `AMineCavernPortcullisGate` 调用 `SetCrimsonEventLocked(true)`；
   - 严禁锁死入口门或横向分流门，确保晚进/落后队友仍可汇合且不软锁相邻路线；同步维护 `RepCrimsonLockedRooms` 供晚加入客机在 `OnRep` 即刻还原落闸状态。
2. **订阅 `OnEventResolved` 的战斗互斥守卫**：
   - `HandleCrimsonEventResolved(RoomCode)` 必须先判 `if (LockedEncounterRooms.Contains(RoomCode)) return;`：若红事件在结算瞬间触发伏击战斗，严禁解封出口铁闸，交由清怪完成回调统一处理。
3. **可重复红事件（如 `hedgeCursedBridge`）清怪后保持封门**：
   - 在 `UnlockRoomAfterEncounter(RoomCode)` 中，战斗清空后若同房关联的红标节点仍为 `!bConsumedOnServer`（例如断桥失败开战后尚未修通），出口铁闸必须继续保持 `CrimsonEventLock` 锁定，直至玩家真正完成/通过该红事件；同时全部伏击清怪轮询必须并用 `UFPSCombatHealthComponent::IsDead()`，兼容非 `IMonsterAIContract` 怪物（如 `AHandBrainMonster`）防止清怪后软锁。

---

## 2. 多轮递增事件、首轮禁免责离席与共游模态同步

1. **首轮禁免责离席（`PreventsFreeEscape()`）**：
   - 若事件要求玩家首次坐下/触发后必须先做出至少一次选择方可离席（如 `phantomTeaParty` Stage 0），由 `PreventsFreeEscape()` 按 `EventSubStage == 0` 拦截 `ESC` 与右上角关闭按钮，同时在选项末项提供显式主动强行离席项（如 `ChoiceIndex = 3`「强行推椅离席」）直接触发战斗；
   - `UColdSteelDungeonEventDialogue::NativeTick` 必须包含**玩家死亡自动关窗守卫**，防止角色在禁逃逸弹窗期间阵亡导致 UI 死锁。
2. **无信标事件 `HasPendingSubStageChoices()` 禁门控 `!bBeaconSuppressed`**：
   - **高危暗坑**：无光柱事件（如 `IsPhantomTeaParty()`、`IsInvertedHourglass()`）在 `SetBeaconActive()` 中会主动置 `bBeaconSuppressed = true`。若 `HasPendingSubStageChoices()` 误以 `!bBeaconSuppressed` 作为守卫，将导致多轮事件在 Stage 1/2 永远无法进入下一轮选项；
   - 正确判据为 `!bConsumedOnServer && !bDynamiteDetonated && CompletedPlayerKeys.IsEmpty()`（并结合当前 `EventSubStage`）。
3. **多人共游多阶段结果卡自动同步与瞬时视觉切换**：
   - `UColdSteelDungeonEventDialogue::NativeTick` 在 **`bShowingResult && !SubStageChoices.IsEmpty()`** 状态下也必须持续观测节点权威状态：一旦队友抢先完成事件、触发伏击开战或推进了 `EventSubStage`，须立刻安全关闭或刷新当前卡面，避免队友停留在旧轮结算结果页内被伏击却卡住模态输入；
   - 客户端收到推进回包调用 `ApplyClientSubStageHint()` 时，须同步驱动阶段视觉态（如人偶转头/桌面掀翻/烛火变色），不等下一轮 Actor 属性复制到达即可零延迟呈现。

---

## 3. 复用项目认证 `ClearwaterV2Rain` 制作桌面写实液体（红茶/饮品/盆水）

1. **局部克隆、绝不污染共享母材**：
   - 复制 `/Game/Fluids/ClearwaterV2Rain/M_CWR_Cup` 至事件专属目录（如 `/Game/Dungeons/HedgeMaze/PhantomTeaParty/Materials/M_HM_PTP_CrimsonTeaWater`）并创建实例 `MI_*`；
   - 桌面小容器液体须清零 `Foam` 与 T3 芦苇蒙版（`HM41_Reeds = 0`），按 Beer-Lambert 吸收/散射参数（`NativeAbsorptionPerCm`、`NativeScatteringPerCm`）调出宝石红琥珀红茶/深泉色泽与微弱液面涟漪；
   - 液面所附宿主容器网格保持 **Non-Nanite + 3-LOD**（`SingleLayerWater` 不走 Nanite 管线），并在容器内壁预留真实厚壁与略低杯沿的液面高度，避免侧面穿帮。

---

## 4. 近景英雄级桌面道具防拉伸 UV、高度图糕点与暗面哑光金属工艺

1. **曲面茶具零拉伸等弧长 UV**：
   - 茶杯、茶壶、花瓶等旋转曲面若直接套柱面投影会导致中部雕花/描金带严重拉伸变形；建模脚本须沿子午线累计真实表面弧长归一化为 `V`，沿当前圆周真实周长等比映射为 `U`，并在 Blender 与 UE 实拍中微距核验雕花环带 1:1 比例。
2. **小型食物/糕点引入高度图 PBR（复用 `ue5-food-cooking-workflow`）**：
   - 桌摆马卡龙、司康、水果塔等近景小糕点，采用 2K 平铺写实 PBR 图集 + 语义高度图（`T_*_HMask` 派生精细 Sobel 法线与微凸表面起伏）配合适度釉面高光，在控制面数与显存的前提下显著优于纯程序化单色几何。
3. **古旧锡器/哑光银器暗面防发灰发亮（BVH 接触 AO × 双向粗糙度对比）**：
   - 塔盘、银壶、烛台等金属道具容易在暗面显得油亮失真；在 Blender 烘焙 **28 射线 BVH 接触 AO** 后，同步写入三路控制：① 压暗缝隙/底面 BaseColor；② 显著抬高暗面/凹槽 Roughness（抑制油光）并压低氧化区 Metallic；③ 仅对高 AO 且朝上的边缘施加微弱高光提亮，确保暗面沉稳收敛、受光棱边含蓄有层次。
