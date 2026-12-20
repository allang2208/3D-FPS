# 水岸据点、采石场边坡地表与湖溪鱼群生态标准实践

本参考沉淀自白崖采石场坡地/入口升级（`QuarryLakeSlope-R59 .. R62`）、多马车防卡死、翠影湖钓鱼小屋（`FishingCabin-R63 .. R83`）与湖溪鱼群生态系统的工程与美术实践。

## 1. 边坡/空地地表与碎石防悬空地编
- **避免机械直线边坡与纯平空地**：重构高度图时沿湖岸/道路曲线叠加中频地形起伏与浅坑微地貌，坡度与周边路网同源平滑过渡。
- **碎石/装饰物防悬空与接地**：布设贴地碎石（如 `SM_ubxbejwda_tier_2`）与营地摆件前必须沿最终烘焙高度图逐点采样地表法线与最低支撑点，并将石块适度下嵌地表（嵌入底座并结合泥土/苔藓覆盖过渡），杜绝陡坡处底面漏缝或悬空；清理风格不符的高饱和异色贴片/瓷砖，统一采用项目认可的营地色相与对比度基线。

## 2. 临水双态据点屋顶挡雨、灯光复用与联机门禁
- **屋顶挡雨碰撞门禁**：建筑主壳（如 `SM_FC_FishingCabin[_Wild]`、`SM_QRY_WorkerShelter`）采用 `CTF_USE_SIMPLE_AS_COMPLEX` 时，除墙体、地面与护栏外，**必须覆盖完整屋顶坡面简单碰撞盒**（例：钓鱼小屋 26 盒、木栈桥 25 盒），防止雨天粒子穿透屋顶落入室内。
- **灯光与材质复用**：新据点室内外灯光直接复用城镇已审定灯具参数与暖色温衰减标准，避免重复造轮子或出现过曝/死黑；不透明刚体建筑与家具 100% 启用 Nanite（`fallback_pct=1.0`, `explicit_tangents=True`），含半透明玻璃窗的门叶（`M_Tailor_WindowGlass`）与纯玻璃分件保持 Non-Nanite 并配 3 级 LOD。
- **动态摆动小件渲染护栏**：类似风干咸鱼（`ForestHangingFishSway`）这类 45 Hz 轻摆刚体，必须关闭阴影、关闭光追可见与距离场影响（`SetCastShadow(false)`、`SetVisibleInRayTracing(false)`、`bAffectDistanceFieldLighting=false`），并做距离降频（远距 12 Hz、超 38 m 停 Tick 复位）。

## 3. 多据点马车城门零互撞通道设计
- 当伐木场、采石场、铁矿场多辆马车并行进出城门时，若车体互相阻挡易在门洞卡死。
- **标准通道方案**：所有马车主体与承重碰撞盒统一设为 `ECC_WorldDynamic`、`SetCollisionResponseToAllChannels(ECR_Ignore)`，仅对 `ECC_Pawn` 保留 `ECR_Block`（及载具交互箱对 `ECC_Visibility` 保留 `ECR_Block`），从而彻底消除马车之间及马车 NPC 间的相互卡死，同时保留玩家登车与阻挡交互；配合错峰到村时刻表与 M 键统一金色动态路线（不叠加多余三角箭头）。

## 4. 客户端湖溪鱼群 Boids 生态与零开销距离休眠
- **架构要点（`UForestAquaticEcosystemComponent`）**：
  - 纯客户端表现，零联机带宽；`BeginPlay` 使用三重专服判据（`NM_DedicatedServer || IsRunningDedicatedServer() || GI->IsDedicatedServerInstance()`）直接关闭 Tick 与生成。
  - 基于 1 m 序列化河湖水深/流速网格构建 4 层生态概率分布（栈桥浅湾、中湖架、深水主槽、东溪深潭），结合零分配 `O(1)` 空间哈希（256 桶）实现 3D Boids 分离/对齐/凝聚、惊扰涟漪扩散、溪流逆流顶水（Rheotaxis）与多触须水深避岸防搁浅。
  - **关键性能优化（必做）**：初始化时缓存全部鱼群的 2D 包围盒 `AquaticBoundsMinXY/MaxXY`；在 `TickComponent` 入口先算视点到水域包围盒距离，超过活动半径（135 m）时**隐藏全部鱼一次并将 Tick 降频至 `0.5 s` 直接返回**，彻底跳过每帧 `RefreshSchoolForageTargets`、`RebuildSpatialHash` 与鱼体遍历；全部鱼体 `USkeletalMeshComponent` 使用 4-LOD、关闭阴影/RT/DF/贴花、启用 `bEnableUpdateRateOptimizations=true`、`OnlyTickPoseWhenRendered` 及 `SetCachedMaxDrawDistance(135 m)`。
