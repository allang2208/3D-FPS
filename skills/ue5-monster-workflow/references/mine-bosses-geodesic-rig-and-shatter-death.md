# 矿洞首领闭合流形测地绑骨、1:1 剪影解析碎裂死亡与 UE 5.8 无头实拍避坑

本文沉淀 `MagicCrystalConstruct`、`GantryWinchJuggernaut (V1–V5)` 与 `MagicCrystalObelisk (ShatterDeathV11)` 开发与收尾审计中经过 D3D12 实拍验证的可复用工程方法。

## 1. Meshy 重甲+柔体混合模型的闭合流形测地绑骨规范（`GantryWinchJuggernaut V5`）

- **问题根因**：Meshy 导出的 GLB 常沿 UV 接缝拆成数千离散碎片（开放边界高达 10 万+），直接减面或盒式空间切割绑骨会导致背部装甲错位分解、肘关节衔接缺口以及胸腹边缘误绑手臂引发攻击拉丝。
- **标准四步法**：
  1. **减面前重合顶点焊合**：在 Blender 中先做小阈值 `remove_doubles`（保留 UV 边界与硬边），把数千碎块归并为单一闭合流形，再减面与烘 LOD0–LOD3。
  2. **刚体机械/装甲整块锁定**：铁栅、钢甲片、背部绞车架、背脊魔晶与手持刚体武器整块 100% 锁定单一刚性骨骼（如 `spine_02`、`lowerarm_r/l`），禁止盒式硬切跨骨架边界。
  3. **拓扑 BFS 测地四肢归属**：从左右手/脚尖出发沿真实网格邻接做 BFS 测地分割，配合躯干 `X` 边界硬锁，彻底阻断胸口/胁下边缘误入臂骨权重；外侧钢质肘部铰链耳完整划归前臂刚体。
  4. **柔体关节定向平滑**：仅对腋下、斜方肌、腰腹与膝肘柔体肌肉做 24–32 轮拓扑拉普拉斯权重扩散，保持刚体零形变同时实现极限姿态自然过渡（最大边拉伸从 79 cm 收敛至 `<12 cm`）。

## 2. 固定/晶石首领 1:1 剪影采样解析碎裂爆炸死亡（`MagicCrystalObelisk ShatterDeathV11`）

- **适用场景**：替代“原地往地下沉”或“原件消失刷几颗通用菱形”的低廉死亡表现；适用于晶石、雕像、构装体与重型静态/半静态首领。
- **核心架构**：
  1. **Blender 真实体积切片采样**：直接读取正式 `SM_*_LOD0.fbx` 各高度切片轮廓，采样 120–160 块碎片初始局部坐标、朝向、缩放、最小贴地半高 `RestRadius` 与分层抛射速度，生成轻量 `constexpr` C++ 常量表；同步从真实底座切割出锯齿状破损残基网格（如 `SM_MCO_ShatterPlinthRemnant`，保留断晶残根与发光残坑）。
  2. **双槽对比材质**：外立面复用本体深色材质（低过冲、快回落），新鲜崩裂内断面使用独立 `M_*_ShatterCore`（高炽热发光并随 `exp(-k*t)` 冷却暗化），避免碎片像均匀发光冰块。
  3. **低开销 6 桶 ISM + 闭式 3 次弹跳解析物理**：所有碎片合并至 `≤6` 个 `UInstancedStaticMeshComponent`（Non-Nanite、双 LOD、`NoCollision`、细碎屑关阴影），引爆时做 1+4 点 `ECC_WorldStatic` 采地高，由闭式解析三段弹跳 + 二次减速滑动公式驱动落定与停转（零 Chaos 抖动、零穿地/浮空）。
  4. **单时间戳联机同步**：完全由已复制的 `CollapseAt` 驱动三阶段（过载震颤与早期剥落 → 爆裂冲击环 + SM6 Niagara + 3 层音效 + 本地震屏 → 落地冷却与错峰渐隐），0 额外 RPC、晚进秒同步、专用服零开销。

## 3. UE 5.8 无头实拍与批量导入高频暗坑

1. **Niagara 真 60 Hz 实拍铁律**：静止编辑器世界（`UnrealEditorSubsystem.get_editor_world()`）不会正常推进 GPU/CPU Niagara 粒子；必须构造 `EWorldType::GamePreview` 临时 `UWorld` + `World->FXSystem = FFXSystemInterface::Create(...)` + 逐帧调用 `SetLastRenderTime(NowT)`、`World->Tick(LEVELTICK_All, 1/60)`、`FNiagaraWorldManager::FlushComputeAndDeferredQueues(true)` 与 `FNiagaraGpuComputeDispatchInterface::FlushAndWait_GameThread()`；命令列必须显式带 **`-d3d12 -AllowCommandletRendering`**；清理阶段必须先 `Actor->Destroy()` 再 `World->DestroyWorld(false)`，避免 `UMonsterCombatComponent::EndPlay` 访问已销毁世界崩溃。
2. **Niagara CPU VectorVM 禁 `smoothstep`**：在 Niagara HLSL 表达式中严禁调用 `smoothstep(...)`，须使用自定义展开 `smooth(lo, hi, val)` 宏。
3. **无头 `StaticMeshEditorSubsystem` 返回 `None` 暗坑**：在 UE 5.8 `-run=pythonscript` 无头命令列下，`unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)` 会返回 `None`；若脚本写成 `if sm_sub: import_lod(...)` 会静默跳过 LOD 生成导致网格退化为 `1 LOD`。脚本必须写作 `sm_sub = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem) or unreal.StaticMeshEditorSubsystem()`，并在保存后重载核验 `get_lod_count(sm)`。
