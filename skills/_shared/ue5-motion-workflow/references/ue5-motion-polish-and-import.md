# Blender 5.1 60fps 精修与 UE 5.8 流畅度接入参考

## 1. Blender 5.1 自动化精修参数矩阵（`run_blender_polish.ps1`）

| 动作类型 | 推荐参数组合 | 说明 |
|---|---|---|
| **NPC 待机 / 呼吸 / 对话手势** | `-Fps 60 -RootMode in_place -SmoothWindow 9 -FootLock -SecondaryMotion -Loop` | 锁定双脚防漂移，柔和去抖，脊柱/头颈带自然微惯性，首尾无缝循环 |
| **行走 / 奔跑循环** | `-Fps 60 -RootMode in_place -SmoothWindow 5 -FootLock -Loop -LoopBlendFrames 10` | 保持步频利落不发糊，强锁支撑脚消除滑步 |
| **攻击突进 / 闪避 / 转身（根运动）** | `-Fps 60 -RootMode root_motion -SmoothWindow 5 -FootLock -SecondaryMotion` | 将平面位移写入 `root` 骨骼，导入 UE5 时设置 `enable_root_motion: true` |
| **受击 / 倒地死亡** | `-Fps 60 -RootMode pelvis -SmoothWindow 3 -SecondaryMotion` | 保留完整 3D 骨盆下坠与倒地冲击，极小滤波窗口保留爆发力 |

### 骨架映射校准
- 脚本默认自动识别 FPSGAME UE5 人形骨架命名（`pelvis` / `spine_01..05` / `neck_01` / `head` / `clavicle_l/r` / `upperarm_l/r` / `lowerarm_l/r` / `hand_l/r` / `thigh_l/r` / `calf_l/r` / `foot_l/r` / `ball_l/r`）及 Mixamo/SMPL 别名。
- 若个别角色骨架命名特殊或面朝方向偏差：
  - 使用 `-YawOffsetDeg 90` / `180` / `-90` 修正面朝方向；
  - 传入 `-BoneMap path/to/bone_map.json` 显式覆盖局部映射；
  - 导出同时追加 `-OutputBlend ...` 可在 Blender 核对约束与姿态。

## 2. UE 5.8 后台导入规范（`run_ue_import.ps1`）

导入清单 `import_spec.json` 示例：
```json
{
  "animations": [
    {
      "source_fbx": "D:/FPS3D/FPSGAME/SourceAssets/ChapelNunMotion/R1/Masters/A_ChapelNun_Greet.fbx",
      "destination_path": "/Game/NPCs/ChapelNun/Animations",
      "asset_name": "A_ChapelNun_Greet",
      "skeleton": "/Game/NPCs/ChapelNun/SKEL_ChapelNun",
      "preview_mesh": "/Game/NPCs/ChapelNun/SK_ChapelNun",
      "fps": 60,
      "loop": false,
      "enable_root_motion": false,
      "force_root_lock": true,
      "metadata": {
        "Source": "HY-Motion-1.0 + Blender 60fps Polish"
      }
    }
  ]
}
```
- 包装脚本自动持有互斥锁 `Local\CodexUeMcp-Port-8000` 并等待 UBT/`cl.exe`/`link.exe`/同工程 `UnrealEditor-Cmd.exe` 退出，避免文件锁冲突。
- 内部自动关闭 `Interchange.FeatureFlags.Import.FBX 0` 确保 UE 5.8 `FbxFactory` 稳定按 `custom_sample_rate=60` 采样。

## 3. UE 5.8 运行时流畅度检查清单（AnimBP / Control Rig）

动画资源本身精修到 60fps 后，在引擎侧配合以下 4 项可将流畅度直接拉升到 3A 级：
1. **Inertialization（惯性混合）**：在 AnimGraph 根部放置 `Inertialization` 节点，状态机过渡切换为 `Inertialization`，消除任意状态打断时的硬切抽搐。
2. **Additive 呼吸 + Look-At 叠加**：村镇 NPC 在基础待机上叠加一层极轻幅呼吸与玩家注视（`Look At` / Control Rig 颈部+头部软限位），对话打开时自然抬头。
3. **Foot Placement / Slope Warping**：山地村庄斜坡与楼梯地形启用 Control Rig 脚部贴地，避免悬空或穿地。
4. **Root Motion + Motion Warping**：突进攻击与转身优先采用 `enable_root_motion=true` 并绑定目标朝向/距离扭曲，杜绝脚步与位移脱节。

## 4. 非标准缩放骨架、手腕防扭与分段连招衔接（2026-12-01 突变体 V3 实战沉淀）

- **FBX 导出缩放选项须与原骨架一致**：带非标准根骨缩放的怪物骨架（如 `SK_Mutant3_Claw` 的 `100×` 根缩放）导出时必须传入 `--fbx-scale-options FBX_SCALE_UNITS`（沿用原骨架作者脚本的 `apply_scale_options`）；不可盲用默认 `FBX_SCALE_NONE`，否则 UE5 导入后骨骼尺寸会错位 100 倍。
- **手腕轴向扭曲清理（Swing-Twist 分解 + 参考手轨还原）**：HY-Motion / SMPL-H 重定向到缺少前臂 Twist 骨的骨架时，极易在 `Hand` 骨产生 `110°–176°` 轴向拧转或侧视图反折。精修须对 `Hand` 做骨轴 Swing-Twist 分解，将超出解剖限值（`>22°`）的轴向扭转分摊回 `ForeArm` 旋前/旋后；若原动作的爪型/手型已被认可（如 `ReferenceRake`），优先直接还原原手骨轨迹并在衔接边界做平滑过渡。
- **分段连招锚定真实在用资产与落地前腿部动力学**：替换多段动作中的部分段落（如蓄力→腾空→落地）时，必须先核对 `Content/` 中**当前实际在用版本**（切勿误读旧日期 `.blend`）；衔接首尾帧须对齐至 `0.00°` 连续。腾空末段严禁出现单膝 `1°` 僵直木桩、对侧膝 `>145°` 折夹、脚尖下戳或落地前提前悬空跪姿定格，应做骨盆单调下坠 + 微屈伸腿迎地，落地首段 `0.15–0.20s` 用 2-Bone IK 死锁双脚完成 `15–20 cm` 弹性下压缓冲，再衔接起身。
- **UE 5.8 无头导入跨宿主互斥**：`Tools/MotionPipeline/run_ue_import.ps1` 须等待命令行匹配任意 `FPSGAME\.uproject` 的 `UnrealEditor-Cmd.exe`（包括 F 盘独立制作宿主），防止并发访问共享 DDC 或资产引起 Windows Error Code 32。
