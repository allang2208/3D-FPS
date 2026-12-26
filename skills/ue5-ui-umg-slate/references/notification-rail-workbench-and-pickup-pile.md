# 右下角统一冷钢提示栏、工作台主题、仓库脉冲、改造导光与拾取堆叠规范（2026-12-26）

**第一条（FPSGAME）　文件位置与引用路径。** 从当前工程的[制作目录与功能索引](../../../Docs/Production/README.md)和[存储规则第 4.1 节](../../../WORKFLOW.md#41-存储分配与文件操作边界)查找对应功能。先确定制作源、正式资产和输出目录，再创建或引入文件。工程 Content 资产用 `/Game/...` 包名引用，制作脚本从工程根或已配置的制作源根解析相对路径。交付时在同一功能条目登记实际位置、引用及备份状态。

---

## 1. 右下角统一冷钢提示栏（方案 A：`ColdSteelToastTypes.h` / `ColdSteelToastRailWidget.{h,cpp}`）

- **物理像素与锚点红线**：外包 `SDPIScaler`（`1 / LiveViewportScale`）保持 1:1 物理像素；卡片 `372×116 px`，固定避让右侧导轨与右下弹药区（`RightPad=92 px`、`BottomPad=148 px`），`82×82` 凹槽原比例图标走 `UColdSteelDataIconCache` + 增量纹理缓存（零拉伸、零重复显存），4 行阶梯字号超长自动降阶省略。
- **方案 A 队列与暂停契约**：
  - 严格 FIFO 顺序弹出，`0.38 s` 错峰入场，同时最多显示 `3` 张，旧卡以 `128 px` 步距平滑上推，溢出在底部显示 `队列待播 +N 条` 胶囊；常规停留 `4.2 s`、鱼王与传说图纸 `5.0 s`。
  - 全程 `HitTestInvisible + IsFocusable=false`，空闲自动 `Collapsed` 零重绘开销。
  - 背包/仓库/商店/技能树/世界地图/NPC 对话/小游戏打开时自动暂停倒计时与出队，关闭后零丢卡顺播。
- **五大事件源与联机防雷**：
  1. 钓鱼收获（迁入提示栏并去重顶栏，图标路径指向 `ColdSteelData/Icons/Fishing/`）；
  2. 解锁配方（装备/改造/炼金图纸与酒馆烹饪菜谱，仅在真实新学成功时推卡；**客机连点解锁必须用 `TMap<uint32, FName> PendingUnlockRecipes` 追踪在途请求**，严禁单序号变量被连续请求覆写漏弹）；
  3. 修复建筑（17 座村庄建筑与野外营地 + 城镇能量水晶启用/修复）；
  4. 升级城防（4 阶防线 + 33 项攻城工坊升级 + 能量水晶升阶）；
  5. 升级营地（8 营地 32 项升级，自动屏蔽同帧修营地自带 1 级冗余卡）。
  - **晚进防幽灵提示**：复制态观测器（`0.25 s`）设基线静默期（单机 `0.35 s` / 客机 `1.25 s`），并对可能延迟复制到达的独立 Actor（如 `AChapelShrine`）维护独立基线标记 **`bHasEnergyCrystalActor`**，首次发现该 Actor 只记录当前态而不推卡。
  - **120 Hz Tick 零扫描**：`UColdSteelHUDWidget` 缓存 `CachedToastPC` / `CachedToastDialogue` 弱指针，严禁在 `NativeTick` 每帧调 `FindComponentByClass`。
  - **专服守卫**：`NM_DedicatedServer || IsRunningDedicatedServer()` 全程跳过控件构建、图标解码与观测器轮询。

---

## 2. 全工作台统一冷钢主题（`ColdSteelWorkbenchTheme.{h,cpp}`）

- **结构分层**：统一调用 `BuildDivider` / `UpdateDividers` 与 `BuildInsetFrame` / `UpdateInsetFrames` 对分区做明确分隔线与嵌入式方框隔离，严禁把多段参数、材料表与状态说明裸堆在同一背景中。
- **自然图标与舒适行距**：材料与产物卡片采用单行横栏 + `库存` 简洁表述；所有图标槽必须保持原图自然比例（如 `2:1` 面料布匹用 `54×27`，绝不塞入正方形暴力压扁）。
- **竖排边缘凸舌**：工作台侧边展开/升级控件统一使用竖排格式（关闭态 `« 升/级`，展开态 `» 收/起`），箭头方向严格随抽屉开闭状态翻转。
- **多玩家本地城镇供料判定**：`IsInTownSupply` 优先使用宿主控件 `UUserWidget::GetOwningPlayer()`，缺失时遍历 `GetPlayerControllerIterator()` 定位 `IsLocalController()`，严禁无条件读 `GetFirstPlayerController()`。

---

## 3. 仓库存入脉冲、浮窗改造精简段与改造台导光锚点

- **仓库存入自动切页 + 3 圈金色脉冲（`ColdSteelWarehouseDepositPulse.{h,cpp}`）**：向仓库存入装备时立即切换至新装备所在页签并触发顺时针 3 圈金色边框脉冲；短时间连续存入时仅最新装备保留特效，旧卡片脉冲立即取消；与 `ShadowModel` 同步隔离，避免网络镜像刷新误触发。
- **悬停浮窗改造段（方案 B：`ColdSteelItemTooltip*.cpp`）**：缩略浮窗改造区取消冗长优势/劣势条，统一显示 `X/6` 与按稀有度分色（特殊金 / 传说红等）的已装改造名录；副手盾牌同步接入一行精简 `0/6` 格式。
- **改造台全武器标点匹配与导光脉冲（`ArtisanRefitAnchors.{h,cpp}` / `ArtisanRefitProjection.cpp`）**：所有武器（含原厂与传说枪身）按实测部件锚点投影标点；标点脉冲从点位闪动并沿导引线向外传导；改造费率全武器统一（普通 `解锁 500 / 更换 100`、特殊 `1000 / 200`、传说 `2000 / 500`）。

---

## 4. 宽容拾取与 8 行滚轮扎堆选项卡（`ColdSteelWorldInteraction.{h,cpp}` / `ColdSteelHUDInteractHint.cpp`）

- **宽容准星判定**：拾取交互不再要求像素级死盯物体，使用带距离与夹角宽限的锥形筛选；客户端准星候选与服务端权威校验必须**共用同一套 `CanInteractWithPickup`（`GetReachViewPoint`）边界逻辑**，防止前端亮框但服务端拒拾。
- **8 行可滚动扎堆选项卡**：多件地面物品聚集时展示最多 `8` 行可见项，支持鼠标滚轮上下滚动翻阅未进屏条目，列表底部显示剩余件数提示，拾取当前项后剩余物品自动顺位补入。
