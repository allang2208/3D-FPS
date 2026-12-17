# 随机场景收尾的证据边界

从[制作索引](../../../Docs/Production/README.md)和[存储规则](../../../WORKFLOW.md#41-存储分配与文件操作边界)定位本批版本。仅在用户要求相应检查时执行。案例见[树篱与水体收尾](../../../Tools/Fluids/HedgeWaterCloseout/README.md)。

1. 服务器先求解候选布局，成功后才清除旧场景、发布新种子。客户端首包可能早于 BeginPlay，种子回调与已复制的首领通关标志可能同批到达。清理本地几何不能抹掉服务器已经下发的玩法状态。留意晚加入、重连和同种子重建。
2. 分开记录扫描库、目录和关卡引用、实际生成器组件三个集合。去重按包名，明确事件子 Actor、共享依赖与后备件边界。求解、生成、碰撞查询及真实双机各自记录，批量接口存在上限时分批累加并保留种子范围。
3. UE 保存后重新打开独立宿主回读。核对源面数、各级顶点和三角面、插槽与组件覆写、天气替换材质、碰撞模式及碰撞 LOD。检查额外导入级别有没有新增默认格子材质。Nanite 的回退面数单列，不能等同于运行时可见面数。
4. 高面数稳定结构优先评估 Nanite，特殊视差、透明水面及强动态网格按兼容性决定手工分级。极简墙芯与连续可行走面可有理由保留单级。把策略接回导入器，避免重导后消失。直接维护源见[分级策略](../../../Tools/Fluids/HedgeWaterCloseout/mesh_policy.py)。
5. 只将回读无误且正式原件未被并行改写的包发布，记录发布前后散列。独立宿主结果与正式包用文件哈希串联。无界面回读不能证明视觉、帧率或多人体验。
6. **固/视两阶段构建解耦与客户端 NavMesh 收敛**：程序化场景组件若先建 `BlockAll` 实体 ISM 再等异步视觉资源（如 `WallDetails`），必须拆分 `LastSolidHash`（含 `Site.Ground` 与 `Site.Axis`）和 `bHasBuiltVisual`——视觉就绪时仅增量追加客户端视觉/贴花/灯具，严禁 `ClearAll()` 二次销毁重建实体碰撞与主机 NavMesh；实体 ISM 仅 `Owner->HasAuthority()` 写 NavMesh，专用服显式隐藏渲染网格，`ClearAll()` 销毁动态组件前先调 `Owner->RemoveInstanceComponent`。
7. **复用 Nanite 掩体的 `Complex-as-Simple` 碰撞/回退膨胀排雷**：新布局复用既有 Nanite 资产作 `BlockAll` 掩体时，收尾回读必核 `fallback_target` 与 `lod_tris[0]`；若为 `PERCENT_TRIANGLES(1.0)` + `CTF_USE_COMPLEX_AS_SIMPLE`，Chaos 物理会在双端吃满万级源面。改 `RELATIVE_ERROR(2.5)` 并关闭冗余 `explicit_tangents` 可在不损凹面轮廓下压降 ~85–95% 物理与回退面数。
8. **城镇停电联动与软路径常驻打包门禁**：村庄新增运行灯具须接 `TownEnergy::Online(GetWorld())` 以响应魔晶停电；C++ `FSoftObjectPath` 软路径引用且未被关卡静态直引的目录须在收尾核对并补入 `Config/DefaultGame.ini` 的 `DirectoriesToAlwaysCook`，同时剔除已废止枚举的死预载。
9. **UE 5.8 Python 骨骼 LOD 回读接口**：无头核查 `SkeletalMesh` LOD 数量使用 `SkeletalMeshEditorSubsystem.get_lod_count(sk)`，不使用 UE 5.8 已移除的 `lod_info` 属性。
