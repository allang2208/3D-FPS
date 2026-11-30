# NPC 常驻不透明材质、瞬态溶解与 8K 贴图瘦身规范

本参考沉淀自 `MagicShopWitchHutPlanA_20261130`（精灵学徒、精灵魔法师与女巫小屋研究员三角色重做与磁盘瘦身），适用于所有常驻村庄 NPC 与带一次性出场/离场溶解效果的角色。

## 1. 常驻 `BLEND_OPAQUE` + 瞬态溶解替换（禁止常驻 `BLEND_MASKED`）

- 仅用于一次性 1–2 秒营救/传送淡出的溶解材质，**严禁**让常驻 NPC 长期挂载 `BLEND_MASKED` 材质（会持续增加 BasePass/Early-Z/VSM 遮罩像素成本）。
- **标准架构**：
  1. 角色所有常驻材质（如 `M_EA_*`、`M_EM_*`）统一保持 `BLEND_OPAQUE`，并暴露标准纹理参数 `BaseColorTex`。
  2. 仅维护一份共享瞬态溶解主材质（如 `/Game/WorldGeneration/TemperateHills/VillageMagicShop/Characters/M_ElfRescueDissolve`）。
  3. 仅在淡出窗口通过轻量控制器（`FElfRescueFadeController`）提取各槽位的 `BaseColorTex` 并动态替换为溶解 MID，淡出结束或 `ReleaseAppearance()` 时清空 MID 引用。

## 2. Meshy/扫描头模与 8K 皮肤贴图瘦身红线

- **严禁对缝合后的 Meshy 精雕头模执行 Blender `DECIMATE`**：会直接破坏眼睑、唇线与耳廓拓扑；高模减面只作用于普通大面积配饰或通过 UE 端 `DA_BakerLOD` 自动生成 4 级渲染 LOD。
- **重导保留骨架与兼容链路**：重导角色 `USkeletalMesh` 时必须保留原骨架资产、既有动画序列及 `CompatibleSkeleton`（如 `SK_ElfMage_Skeleton` 兼容 `metahuman_base_skel` 以便复用玩家持杖/施法动作）。
- **8K 皮肤法线降尺**：检查并压缩无真实高频细节的 8K 皮肤法线贴图（`8192 → 1024`），保留面部细节漫反射/法线 `2K`（`BILINEAR` 重采样）即可保持近景清晰度，同时将三角色总资产占用由 `968.78 MB` 压降至 `325.27 MB`（净减 `643.51 MB` / `-66.4%`）。
