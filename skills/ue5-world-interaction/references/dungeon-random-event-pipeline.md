# 地牢随机事件全链路制作、随身支付与可复用 3D 机关规范

> 适用范围：地牢双池随机事件扩展、属性软边界检定、随身背包道具真实支付、零新包 3D 活火与满房毒雾机关，以及 Meshy 100k 事件道具 Blender 精修入库（参考实践：白崖深窟 4 通用 + 8 矿洞专属共 12 事件全收官，`QuarryCavernEventsCloseout20261205`）。

## 1. 双池洗牌袋路由与属性软边界检定

- **双池洗牌袋（`Source/FPSGAME/Dungeons/DungeonEventPoolRouter.{h,cpp}`）**：
  - 按 `30% 通用事件池 / 70% 区域专属事件池` 切分，单次地牢进程内采用无放回洗牌袋保证两池 `0` 重复；
  - 每次新增事件同步更新 `UDungeonEventSystemTools::RunAttributeCheckAndPoolSelfTest()`（`DungeonAttributeCheck.cpp`），以 1,000 种子压测确认两池占比均衡且 `univ_dup_runs = 0`、`excl_dup_runs = 0`。
- **软边界属性检定（`DungeonAttributeCheck.{h,cpp}`）**：
  - `[20%, 80%]` 区间保持线性直观映射，两端平滑渐近至 `[5%, 95%]` 软上下限，避免低属性 0% 绝望或高属性 100% 失去博弈感。

## 2. 随身探险道具真实支付契约

- 玩家支付类交互事件（如 `mineSpiritShrine` 矿道地灵供龛）扫描与扣减物品时，严格执行以下空间边界：
  - 仅允许扫描随身背包（`Place == 0`）与夹层（`Place == 5`）；火把等可持握道具可额外兼容已装备槽（`Place == 1`）；
  - **严禁扣除家中仓库/储物箱（`Place == 4`）**，防止玩家身处地牢却隔空消耗据点存货；
  - 客户端对话选项通过 `FRichChoiceSpec::bEnabled = false` 置灰红标缺货项；服务端 `ResolveChoiceOnAuthority` 必须再次复检随身库存，不足时直接返回失败且**不消耗节点**（允许离开搜齐后折返）；
  - 若消耗了 `Place == 1` 已装备物品，必须立即调用 `Char->ApplyColdSteelProfile(Model)` 刷新手持网格。

## 3. 零新包 3D 活火与满房空间毒雾复用模式

- **3D 体积活火复用**：无需新建材质/贴图/特效包，直接在 Blender 精修脚本中实测炭柴或铁火盆局部锚点坐标，运行时挂载既有 `SM_HearthFlameVolume`（错相缩放）+ `NS_CampfireTorchFire` + `ue5-lighting-workflow` 无影 `k = 8.0` 暖火微光（支持复制标志如 `bCampfireStoked` / `bShrineBrazierLit` 驱动动态点燃与旺燃，专用服 100% 跳过）。
- **满房毒雾机关复用**：复用既有 Mantaflow 烟雾基座派生调色 Niagara（如 `NS_DungeonEvent_ToxicRoomGas`），由生成器按房间真实内腔写入有向包围盒 `RoomHazardCenter/Rotation/HalfExtent` 与贴地发射点集；服务端按 `OBB + 贴地近距 + ECC_WorldStatic LOS 防穿墙` 判定停留并走共享 `UMaggotPoisonComponent::AddStack` 叠毒，离开房间即停止叠层。

## 4. Meshy 100k 事件道具 Blender 5.1 精修入库标准

- 三视图生成遵循「全实体贴地无悬浮火苗/无文字/主体与摆件分层清晰」；
- Blender 精修统一对齐 `+X` 正面朝向、底台微埋 `Z = -2.0 cm` 贴合起伏地形、BVH-360 校验 `0` 背面，细小亮点部位（如金丝雀黑曜石双眼）采用局部 Taubin 平滑 + 独立高光次材质槽；
- UE5 入库后统一满足：无损 Nanite（`fallback_percent_triangles = 1.0`）、2K PBR（`never_stream = False`）、4 凸包简单碰撞（`CTF_USE_DEFAULT`，禁止 `195k` 面复杂碰撞）、水密单面（`two_sided = False`），事件锚点与光柱交由 `ADungeonRandomEventNode` 统一管理（交互完成 100% 熄灭光柱）。
