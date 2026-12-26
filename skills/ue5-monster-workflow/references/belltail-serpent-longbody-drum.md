# 钟尾棘蟒长身历史命中、巨钟共鸣与尸体三档 LOD（2026-12-27）

适用于多段骨骼、快速突进或摆尾的领主，以及带巨大机关钟的场地反击战。本例源码已发布、Editor 构建通过；真实地图联机、画面与音频未验收。

## 1. 普通身体命中也要历史回放
- 只有带 `UFPSCombatHealthComponent` 的目标才走通用 `GetLagPose` 胶囊回退。自行管理 `Health` 的怪物（如 `ABelltailSerpentLord`）没有该组件，不能假设通用回退存在。
- `FMonsterNetworkHitHistory` 不能只校验要害。在首次有效采样前从 `Mesh->GetPhysicsAsset()->SkeletalBodySetups` 读取与技能查询一致的 Sphyl/Sphere，并按 `BoneName` 追加到 `Bones`（本例 31 个物理体）；同一 ≤30 Hz、32 样本历史记录全部骨骼。
- `Resolve` 先按 `head→throat_core→jaw` 判断要害，再用全部物理体回放普通身体命中（`At / At-0.05 / At-0.10`）；客户端打的是渲染蒙皮，包络留 `+60 cm` 余量。死亡目标直接返回 false。
- 探测形状必须在第一份历史样本前建好；`PoseAt` 校验 Frame 索引，避免 Mesh/PhysicsAsset 晚就绪时 `Bones.Num()` 增长让旧样本越界。

## 2. 连续软体尸体三档 LOD
- `M14SoftBodyDeath` 仅在 `GetNumLODs() > 1` 时把 `UMonsterCorpsePoseableMeshComponent` 交给 `UHumanoidRagdollBudget::RegisterFrozenMesh`。重绑或重建尸体时先移除旧 LOD 却忘记重新生成，会让 105,937 顶点单档尸体永远不进冻结/远距降档预算。
- 绑定最终笼体后调用 `ConfigureCorpseLODs`（屏占比 0.42 / 0.17，面数比例 0.429 / 0.161，`MaxBonesPerVertex=8`、保留骨边界、不重算法线）并 `regenerate_lod(corpse,3)`；新进程回读三档顶点 `105,937 / 50,570 / 21,696`，Non-Nanite、材质与骨架不变。
- UE Python `regenerate_lod` 后不要留下模块级 `corpse` 全局包装；封装进函数并在结束前 `del corpse`，否则命令员退出阶段可能 `EXCEPTION_ACCESS_VIOLATION`。保存后另起进程读取磁盘资产，确认 LOD 已持久化。

## 3. 巨钟反击共鸣与尖啸联动
- 原地连环尾锤 10 拍，落点固定在施放开招时，不随根骨动画漂移；每拍用独立 bit 的 `CounterMask` 记录服务器收到且认可的直接钟壳/钟舌接触，窗口为落锤前 0.25 s 到后 0.25 s（半开区间），全队可接力。第 3 拍提前命中缓存至落锤帧才打断；漏拍清零；`EndDrum` 负责移除 50% 减伤与临时 `KnockbackImmune`。
- 伤害减半写在防御结算后，保留开发一击必杀及受控/死亡中断。尖啸镜头模糊只在服务器实际扣血且目标存活后由 owner-only RPC 通知对应客户端；客户端使用相机 post-process blendable，在到期、死亡、切换 ViewTarget 或领主 EndPlay 时移除。专服不创建声波/圆环组件，不加载音频和视觉资源，但保留动画时钟与骨骼查询。
- Nanite/LOD 取舍：蒙皮怪和半透明特效保持 Non-Nanite + 3 档；巨型石拱高面静态才开 Nanite，并回读 `UsedWithNanite=true`；有 3 档的刚体钟壳/钟舌不按面数机械改 Nanite。

## 4. 验证入口
- 源码：`Source/FPSGAME/Monsters/Belltail*`、`Dungeons/HedgeThornBell*`、`MonsterNetworkHitHistory.*`、`Development/BelltailCloseoutAuditCommandlet.*`。
- 工具与输入：`Tools/Monsters/BelltailSerpent/README.md`；最终复用输入在 `F:/FPSGAMEData/ArtProduction/BelltailSerpent/Closeout_V4_J_20261226/inputs/`。
- 无头 `BelltailCloseoutAudit` 7 项验证移动 504.1 cm / 177.0 cm 后旧身体与下颚命中仍按历史通过、旧时间戳的新位置与离身点被拒；离线 `check_reach.py` 保留 81 连招站位与 526 档直退速度。这些证据不等于真实地图联机或画面验收。
