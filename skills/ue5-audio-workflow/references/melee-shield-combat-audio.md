# 近战与副手盾牌战斗音频：拟音母带、多人子系统与性能优化规范

**第一条（FPSGAME）　文件落盘与引用路径。** 先查[制作目录与功能索引](../../../Docs/Production/README.md)与[存储规则第 4.1 节](../../../WORKFLOW.md#41-存储分配与文件操作边界)，确认制作源、正式包、回执与归档位置；游戏内一律使用 `/Game/...` 包名，制作脚本从工程根或已登记源根解析相对路径。

本参考沉淀自 `WoodenBucklerAudioV2_20261201`（副手木质小圆盾全套 10 类战斗音效、`UShieldAudioSubsystem`、R7 瞬发撼地冲击波及联机四态闭环），适用于后续近战武器、盾牌与专精冲击波音频开发。

---

## 1. 声音设计与母带硬红线

1. **禁止硬变调复用单音**：不得通过 `0.48×–1.08×` 剧烈压低/拉高音高去把同一条 SoundWave 复用到不同事件（如挥盾、撞人、撞墙、冲击波）；必须按物理事件拆分独立母带，运行时仅允许 `±3%` 以内的微幅防疲劳抖动。
2. **禁止可听正弦合成振子**：厚重钝击、格挡锁盾与冲击波禁止叠加 `synth_sub_drop` / `synth_modal_body` 类正弦扫频振子（易产生空心鼓/电子合成感），全部采用项目自有棚录或 Freesound CC0 1.0 实录拟音做多频段塑形与分层合成。
3. **声画时序零延迟匹配**：
   - 凡视觉为 `0 ms` 瞬发爆发的特效（如 `0.24–0.30 s` 冲击波气罩、顿地尘环），音频必须 `0 ms` 瞬发起音、能量主峰落在 `0.00–0.25 s`、总时长收束在 `0.65–0.85 s`。
   - 严禁把带 `250 ms` 倒放吸气前导的蓄力型音效直接挂到瞬发技能上；严禁在同一帧把 `WallBossStop`（`100–112%`）与 `Shockwave` 叠播造成低频相位打架与双爆听感。
4. **母带规格与许可隔离（`WORKFLOW.md §5`）**：
   - 空间战斗音效统一 `48 kHz / 24-bit PCM Mono`、`FORCE_INLINE`、峰值上限 `-1.3 ~ -1.5 dBFS`、前导裁剪 `< 6 ms`、`>4 kHz` 高频严格收暖避免尖刺。
   - 凡按用户明确指令对外部参考片段直接精修派生的音频，必须在 `provenance.json` 标记 `local_user_directed_reference_derived`，仅存本地工程与 F:/Y: 备份，**严禁提交或推送到公开 Git 仓库**（`.gitignore` 屏蔽 `/SourceAssets/**/*.wav` 与 `*.uasset`）。

---

## 2. `UWorldSubsystem` 多人近战音频架构（`UShieldAudioSubsystem` 范式）

- **零 Tick / 异步预载 / 防 GC**：
  - 继承 `UWorldSubsystem`，零 Tick、纯事件驱动；`Initialize` 与 `PlayerSkillAssets::Gather` 通过 `UAssetManager::GetStreamableManager().RequestAsyncLoad` 预载整组 SoundWave、`USoundAttenuation` 与 `USoundConcurrency`。
  - 音频资产除分桶数组 `Bank[CueCount]` 外，同步登记至 `UPROPERTY(Transient) TArray<TObjectPtr<USoundBase>> RetainedSounds` 锚定 GC；移除组件 `BeginPlay` 中对同一音频的冗余同步 `LoadObject`。
  - 凡 C++ 软路径加载的音频目录，必须写入 `Config/DefaultGame.ini` 的 `+DirectoriesToAlwaysCook=(Path="/Game/...")`。
- **三重专用服铁墙**：
  - 所有预载与播音入口必须同时拦截 `World->GetNetMode() == NM_DedicatedServer || IsRunningDedicatedServer() || (GI && GI->IsDedicatedServerInstance())`（覆盖独立专用服与 PIE 专用服），做到零加载、零播音、零句柄。
- **零嵌套堆分配与死 Actor 清理**：
  - 用单层 `TMap<FObjectKey, FActorAudioState>` 替代嵌套 `TMap<FObjectKey, TMap<...>>`，内嵌固定栈数组 `TStaticArray<int8, CueCount>`（相邻不重复变体索引）与 `TStaticArray<TWeakObjectPtr<UAudioComponent>, 3>`（3 通道：`StanceOrMotion` / `Impact` / `Shockwave`，同通道新声触发旧声 `40 ms FadeOut` 防自叠）。
  - 条目超过 `16` 时在播音登记处惰性清理 `!Key.ResolveObjectPtr()` 的已销毁 Pawn 键，防长局内存增长。
- **本地 2D 与远端 3D 分流**：
  - 本地玩家 1P 走 `SpawnSound2D(..., Concurrency=nullptr)`——**不与远端队友争抢全局 `USoundConcurrency` 并发槽**（单人 3 通道防叠已将主角并发硬锁在 `≤3` 声），彻底杜绝多人混战时主角音效被队友 3D 音顶掉；绝不同时播 2D+3D。
  - 远端观察者与 ListenServer 看客机先做 **`falloff_distance + 150 cm` 距离早筛**（如 `2750 cm`），超距直接返回（零 `UAudioComponent` 分配、零并发槽污染）；范围内移动类动作走 `SpawnSoundAttached`，瞬发撞击/冲击波走 `SpawnSoundAtLocation`（挂 `ATT_*_3D` 与 `CON_*`）。

---

## 3. 联机四态同步合同（零双播、零漏播）

1. **动作姿态类音效（举盾、破防、挥动、起冲、刹车）**：
   - 复用已有复制状态边沿（如 `ReplicatedState.ShieldPose`）在远端 3P 触发，零新增 RPC。
   - **跨状态连招防泄漏**：退出任意持续动作状态（例如冲撞 `PoseMode==8` 取消直切盾牌猛击 `PoseMode==7`）前，**必须先统一释放上一个动作的尾流槽与一次性标志**，再分流到新姿态分支。
2. **命中、撞击与服务端驱动的专精冲击波**：
   - 复用角色上已开启复制的组件（如 `UMeleeGuardComponent`）承载单一轻量 `NetMulticast, Unreliable`（带 `bool bOwnerAlreadyPredicted`）：
     - **单机**：`NM_Standalone && bOwnerAlreadyPredicted` 直接跳过，零 RPC 开销。
     - **已本地预测事件**（BashHit / ChargeImpact / WallBossStop / GaleBlast / 本地预测撼地）：传 `bOwnerAlreadyPredicted = true`，发声者跳过防双播，远端队友收到 3D 音画。
     - **纯服务端结算/被动触发事件**（铁壁余震、招架反击波、冲撞挡伤反震、逆势蓄震）：Host 传 `bPlayLocalFX = true`，服务端代客机结算时传 `bPlayLocalFX = false` → **联机客机自动补齐 2D 音画、远端队友同步收到 3D 音画**，无须为每个专精单建 RPC。
   - 服务端回包触发未预测到的硬阻停（如 Boss 阻停 `NotifyShieldChargeServerResult`）时，必须同步校验当前专精状态（是否触发撼地冲击波），避免写死回退 `WallBossStop`。
