# UE5 Python 场景组装、0 悬空落地与空组件清理规范

本参考沉淀自 `MagicShopWitchHutPlanA_20261130`（女巫小屋 R6 家具贴地与魔法商店 R10 组件清理），适用于使用 UE 5.8 Python 批量组装建筑、室内陈设与外围据点的离线流程。

## 1. UE Python `unreal.Rotator` 位置参数陷阱（红线）

- `unreal.Rotator(a, b, c)` 的位置参数顺序是 **`(roll, pitch, yaw)`**，不是 `(pitch, yaw, roll)`。
- 写成 `unreal.Rotator(0.0, yaw, 0.0)` 会把偏航角写进 **Pitch**，直接导致床铺、桌椅、灯笼倾斜与 `+60 cm` 悬空。
- **强制规则**：所有新建或修改的 UE Python 组装脚本一律使用命名关键字参数：`unreal.Rotator(pitch=0.0, yaw=float(yaw), roll=0.0)`。

## 2. 室内外家具 0 悬空 / 0 重叠放置与审计

- **局部桌面坐标系**：往桌子/台面摆设多件小道具时，优先选用真实平顶网格（避免把自带烘焙厨具杂物或曲面顶的模型当承托桌），使用局部偏移函数 `st_pt(along_cm, depth_cm)` 基于实测 `get_bounding_box()` 高度 `table_top_z` 逐件贴面，禁止手猜世界偏移。
- **内嵌件防重复**：复用现有家具（如 `LoftNightstand_R4`）前先核查网格是否已自带烛台/托盘等部件，避免叠加双烛台或火苗错位。
- **自动化着地门禁**：保存地图前对全部地面/桌面摆件跑包围盒底面高度核验，断言 `max_air_gap_cm == 0.0` 与高对比/纯白禁忌材质命中 `0`。

## 3. 空僵尸组件清理与小物件剔除距离

- 多次迭代重建大型建筑 Actor（如 `Village_07_MagicShop`）时，脚本反复增删子组件易遗留 `static_mesh is None` 的空 `StaticMeshComponent` / `HISM`（实测曾累积 247 个空组件）。
- 收口前须遍历非根网格组件，销毁所有 `static_mesh is None` 的僵尸节点（断言 `remaining_empty_zombies == 0`），并核查小型室内摆件的 `ld_max_draw_distance`（如补齐 `3600 cm`），避免 `0`（无限绘制距离）拖累远景渲染。

## 4. 据点布局变更与 C++ 寻路/锚点同步

- 只要建筑底座、法阵高台或工位坐标在离线脚本中发生平移，**必须在同一批次同步更新 C++ 运行时区域判定与兜底锚点**（例如 `WitchHutOutpostSubsystem.cpp` 的 `bOnDais` 圆心/半径与 `EnsureFallbackHutAnchors()`），防止角色上下台阶绕路错位或卡在旧坐标。
