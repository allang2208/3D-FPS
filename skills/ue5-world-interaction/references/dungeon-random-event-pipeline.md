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
- UE5 入库后统一满足：无损 Nanite（`fallback_percent_triangles = 1.0`、`explicit_tangents = True`）、2K PBR（`never_stream = False`）、4 凸包简单碰撞（`CTF_USE_DEFAULT`，禁止 `195k` 面复杂碰撞，且**必须回读断言 `convex_elems >= 1`**，防 `-NullRHI` 下漏建碰撞导致 `[E]` 无法聚焦）、水密单面（`two_sided = False`），事件锚点与光柱交由 `ADungeonRandomEventNode` 统一管理（交互完成 100% 熄灭光柱）。

## 5. 环境房型绑定、零 Tick 材质状态联动与伏击预载（`2026-12-09`）

- **环境主题小房专属绑定**：如 `karstMineralSpring`（喀斯特滴水石泉）仅应刷在潮湿/溶洞过渡小房，需在 `mine_cavern_catalog.json` 标注 `bIsWetKarstRoom`（12 间：`M3/M9/M10/M12/M16/M17/M19/M20/M23/M24/M25/M26`），并在 `MineCavernDungeonGenerator` 主调度与单房兜底双路径强制校验与改道，配合 40+ 种子审计确认 `0` 违规。
- **零 Tick HLSL 材质状态随信标联动**：如 `lanternCode`（矿灯暗号）拆分菲涅尔灯罩为独立槽 1（`M_CAV_LanternCode_Lens`），由材质内 `Time` 驱动零 CPU Tick 的 `· · · —` 摩斯脉冲，通过单一 `SignalActive` 参数与 `SetBeaconActive(bool)` 绑定——事件完成熄灭金色光柱时灯罩同步切为暗色烟熏玻璃（专用服跳过 MID 创建）。
- **新增伏击怪同步入预载池**：事件分支引入新精英伏击怪（如 `lanternCode` 顺光失败刷新 `ABlueCrystalOreSpider`）时，必须同步写入 `MonsterPreloadRegistry::GatherQuarryCavernPaths`，避免首次伏击触发同步加载卡顿。

## 6. 洞壁表皮原生裂隙、深颈全封闭洞室与 2 Draw Calls 金币山规范（`2026-12-11`）

- **OpenVDB 附生藏宝洞室三铁律（参考 `treasureVault` V2，`M9 / M10 / M11 / M19`）**：
  1. **严选纯岩壁宿主房 + 深颈基岩隔离**：淘汰带木支架或侧壁采空副室的复杂过渡房（如 `M1`），选用纯喀斯特无水外凸岩壁房，主洞室推深至 `u >= 235 cm` 并强制断言与主厅间基岩隔离厚度 `>= 150 cm`，杜绝主洞室反穿主厅漏空；
  2. **置换后硬雕刻通行走廊（根治水平岩层横梁封门）**：OpenVDB 壳体在施加 `sin(Z)` 水平层理置换（`±40–60 cm`）后，必须在颈道内执行**后置换硬清空** `sdf_vol = min(sdf_vol, d_walk_clear)`（`184 × 232 cm`，`u ∈ [-30..+390]`），并强制通过 **`63/63` 站立通行射线零阻挡**与 **`1,272` 射线零漏空（含 `Z=206..282` 顶拱带）** 双重 BVH 门禁；
  3. **原位表皮原生裂隙切片（告别“硬塞独立岩块”）**：直接从宿主房未开洞精确等值面 `D_closed_disp` 切出同曲率、同层理、同 `M_CAV_VDB_TriplanarKarst` LINEAR 顶点色（注意 `VC.g = 0.25` 为深暗裂隙 AO、`1.0` 为明面，勿写反）的表皮裂壁；计算 `sin(u*pi)^p` 裂口轮廓前**必须 `np.maximum(0.0, sin(...))`**，防止 float32 `sin(pi) = -8.7e-8` 开幂变 `NaN` 把裂壁上半截整体截平；裂口周边装饰直接融合进同一体积 SDF，避免贴低面平直多边形块。
- **2 Draw Calls 零浮空金币山与 UE 5.8 Python 材质硬门禁**：
  - 藏宝室内地形高度图统一压平下沉至 `-10 cm` 平盆（`calm = 1.0` 清零宏起伏），彻底杜绝灰岩地面穿帮吞没金币前坡；开放单面网格（如金币丘）在 Blender 导出前必须断言 `sum(f.normal.z) > 0` 防背面剔除；
  - UE 5.8 Python 构建材质时：对 `TextureSample` 必须使用 `"RGB"` / `"R"` 等显式引脚名（不能用 `""`）、`MaterialExpressionCustom` 默认输出引脚为 `""`（不能写 `"return"`）、`srgb=False` 的 `TC_GRAYSCALE` 高度图**必须使用 `SAMPLERTYPE_LINEAR_GRAYSCALE`**（错用 `SAMPLERTYPE_GRAYSCALE` 会导致 SM6 编译静默回退 `WorldGridMaterial` 棋盘格），且每根连线外包 `must_wire(...)` 断言；
  - 底层 POM 金币丘保留 Non-Nanite + 3 LODs，表层高密不透明静态 3D 立体散币（`SM_CAV_TreasureVault_HeroCoins`，`100k+` 三角、无 WPO/POM）开启 **无损 Nanite ON + `used_with_nanite=True`**，兼顾近距立体感与 GPU 光栅性能。

## 7. 绑定优先零重复事件匹配、实景镜面剪影与矿洞 R12 多首领池（`2026-12-11`）

- **绑定优先 Kuhn 二分图匹配 + 全局零重复路由（`DungeonEventPoolRouter.cpp`）**：当事件库同时包含专属房型绑定事件（如潮湿溶洞/纯岩壁藏宝库/祭坛）与通用事件（如 `eerieMirror`）时，先对有房型约束的候选做 Kuhn 二分图最大匹配锁定宿主房，再维护全图 `UsedEventIds` 集合按洗牌袋分配剩余通用房间，确保全 23 事件在任意随机种子下 `0` 越界、`0` 重复。
- **实景剪影镜面事件（`eerieMirror` + `UEerieMirrorReflectionComponent`）**：静态雕花高模镜框（`80,908` 面、不透明）开启无损 Nanite（`explicit_tangents=True`、`fallback=1.00`、`used_with_nanite=True`、`CTF_USE_DEFAULT`）；镜面与裂镜片（`270 / 504` 面）保持 Non-Nanite 并全关阴影/RT/DF/Decal/碰撞；剪影反射仅在非专服由 `IsLocalController()` 驱动 `160×256` `SceneCapture2D` RT，按视距与视线自动在 `12 Hz / 2.8 Hz / 1.3 Hz` 梯度降频，空闲 `15 s` 自动释放 RT；由镜面诞生的 `AMirrorPhantomBoss` 在专用服与独立调试兜底中使用 `GetPlayerControllerIterator()` 替代 `GetFirstPlayerController()`。
- **矿洞最终首领池（R12）多首领随机抽取规范**：新增标准矿洞最终首领（如 `AScorchedFireMage` 与 `ABlueCrystalKnight` 同入 `GetStandardMineBossPool()` 按 `Seed ^ 0x52313242` 50/50 随机抽选）时，必须同步完成四件事：① 隐藏首领（`AMagicCrystalConstructBoss`）仍严格保持独立契约覆写不混入常规池；② `R12` 决战目标标题/提示按实际抽中首领动态生成，`R_Conv` 进门前常规提示去具体首领名防剧透；③ 统一首领等级档位（Lv.8）、`EMonsterRank::Boss` CDO 查询与 `OmniSight`；④ 将新首领及其服装/武器/技能资产同步写入 `MonsterPreloadRegistry::GatherQuarryCavernPaths`。

## 同房强制交谈与双信物试炼（2026-12-13）

- 试炼类房间分别保存「已花掉选项」「正在等交谈」「全队结盟」三种事实。生成失败先撤回本次增量，不应消耗事件或锁门。生成成功也要等档案提交后才封门。以交谈解锁的试炼不能把投降者记入待击杀名单。
- 强制交谈由服务器按房间和存活状态维护参与者。只在等待确认期间复查名单，加入或退出时分别通过本人控制器发可靠请求。给新参与者一并发送交谈分支，避免控制器 RPC 比事件配置先到。先更新完整名单再调用 RPC，监听主机可能同步回调。确认时重验房间、存活和名单，结算幂等，超时、销毁及切图清定时器。退场通知按事件实例匹配，避免关闭其他房间的对话。
- 多件信物各有独立复制标记，生成新局时一起清零。决战读标记组合，只将实际首领计为目标；分别给友军找不重叠的战位。延迟退场回调再次检查各自存活状态。单一标记、双标记、无标记以及交谈期间离场/死亡是独立场景。
- 本机实现可查 [矿洞双信物](../../../Docs/Dungeons/lost-spellbook-20261212.md)。以上是实现与审查要点，双端运行结果仍须单独记录。
