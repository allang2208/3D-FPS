# 1P 投掷物 GMod `STUDIO_DELTA` 重定向、刚性握锁与 COD 拔栓卡肉力量感标准

> 覆盖路径：`SourceAssets/Weapons/Throwables/`、`Source/FPSGAME/Weapons/Throwables/FPSThrowableComponent.{h,cpp}`。

## 1. Source MDL v49 `STUDIO_DELTA` 解码与 V9 裸手防扭曲重定向
- **完整还原微抖待机层**：解析 GMod Source MDL v49 动作时，除主序列外必须同步解码并叠加 `STUDIO_DELTA` 自动待机层（如 `c_frag.mdl` `a_idle_static`），才能保留原版左瞄准手微摆与右手握持微张力，避免静态死板。
- **前臂零扭曲与 V9 裸手舒适腕角**：
  - 保持刚性上/前臂骨长与 `0.00°` 前臂轴向误差；轴向自转 `>88°` 时启动溢出分担，令全部可见帧 `lowerarm_twist_01` 误差 `>0.5°` 帧数为 `0`。
  - 针对 V9 裸手手持待机/移动动作，使用 `align_elbow_to_hand` 将右手尺桡偏折收敛至解剖舒适区（`~8.7°`，而非原版硬套导致的 `45°–60°` 折腕），同时 100% 锁定 `c_frag @deploy[5]` 五指零空隙包覆（全帧漂移 `≤ 0.0005 cm`）。
  - 接入源动态掌骨拱曲（`j_meta*`）并修复高速甩臂阶跃跳变；所有 `Draw → Idle → Release/Cancel` 衔接接缝与循环接缝压至 `0.000 cm / 0.00°`。

## 2. 1P 手臂单时钟刚性握持锁（根治换装/压缩导致的浮动脱手）
- `UThrowableArmsMeshComponent` 复用 `SK_FrostSword_Arms` / `ModularOutfit` `"FrostArms"` 自动继承手套/衣袖/裸手。
- **零浮动三连守则**：
  1. 关闭组件独立 Tick（`SetComponentTickEnabled(false)`），完全由 `UFPSThrowableComponent::TickComponent` 单时钟驱动。
  2. 先算移动/转镜惯性与落地回弹，再采样骨骼姿态，帧内立即调用 `UpdateChildTransforms()` 消除 1 帧滞后。
  3. 在 `FinalizeBoneTransform` 中将 `WPN_root` 刚性锁至实时 `hand_r` 变换，并用局域骨空间五次缓动 `CapturePoseBlend` 完成跨剪辑平滑切换，彻底根除动画压缩与转镜甩动下的手雷浮动错位。

## 3. COD 级拔栓「卡肉力量感」与双段镜头抖动
力量感不得靠统一改 `PlayRate`，必须用**非均匀时间曲线 + 波形对齐 + 肌力反冲 + 双段震屏**闭环实现（参考 `FPSThrowableComponent.cpp` `MapPinPullClipTime`）：
1. **C1 连续单调时间扭曲曲线**：
   - `[0.000, 0.3435s]`：`1.00×` 抬手挂指；
   - `[0.3435, 0.3675s]`：`1.00× → 0.20×` 迅速吃劲咬阻；
   - `[0.3675, 0.4220s]`：`54.5 ms` `0.20×` 金属开口销重阻「卡肉蓄力」；
   - `[0.4220, 0.4480s]`：`0.20× → 2.20×` 爆发弹脱，墙钟 `t = 0.4480s` 精确命中动画脱销帧 `clip = 0.4000s`；
   - `[0.4480, 0.5280s]`：`2.20× → 1.00×` 惯性抽甩收势并在 `0.5280s` 归零相位漂移，零影响后续 `CookIdle / QuickThrow` 交接。
2. **波形精确踩点**：`PinStrainStartTime = 0.308s` 触发 `S_XM108_PinPull.wav`，使其 `0.140s` 金属摩擦→弹脱瞬态峰值与 `t = 0.448s` 脱销帧毫秒对齐。
3. **1P 物理反冲与拉环位移**：卡肉期叠加高频等长肌力微颤与 `HeldPinRingOnBody` `5.5 mm` 销孔爬出；弹脱瞬间对右臂施加牛顿第三定律向右上方的瞬时抽弹回冲。
4. **客户端专属双段 CameraShake**：蓄力段 `UThrowablePinStrainCameraShake`（`0.15s` 微频紧绷抖）→ 弹脱段 `UThrowablePinPullCameraShake`（`0.28s`，`+1.55° Roll / -0.95° Pitch / +0.90° FOV` 顿挫冲击），严禁在专用服触发。
