# 钟尾棘蟒制作工具（终版）

正式资产：`/Game/Monsters/BelltailSerpent/` → `Content/Monsters/BelltailSerpent/` → `F:/FPSGAMEData/Content/Monsters/BelltailSerpent/`。运行源码位于 `Source/FPSGAME/Monsters/Belltail*.cpp/.h`、`Source/FPSGAME/Dungeons/HedgeThornBell*.cpp/.h` 与 `Source/FPSGAME/Development/BelltailCloseoutAuditCommandlet.cpp/.h`。

## 正式制作链

[当前版本与导入顺序](../../../Docs/Publication/HedgeCombatFinal20261230/README.md) · 正式攻击仅用 V5.1，较早的采样供重建使用。

- **六怪收尾**　[音效、联机和网格结论](../../../Docs/Monsters/hedge-combat-closeout-20261230.md) · [只读工具](Closeout20261230/)。先用项目队列在 NullRHI 下运行 read_assets.py、read_topology.py，再用独立 Python 运行 summarize.py 和 density.py。

- **攻击与状态衔接**　[六招和状态排查](../../../Docs/Monsters/belltail-combat-alignment-20261230.md)。[awaken.py](V5/awaken.py) 生成 V5 苏醒。[read_alignment.py](V5/read_alignment.py) 提取原版基线，[import_awaken.py](V5/import_awaken.py) 导入并提取新苏醒，[combat_alignment.py](V5/combat_alignment.py) 对照正式动作并生成横扫锤轴。

- **V5 第四期**　[受控、死亡、金色胶囊与咆哮致残](../../../Docs/Monsters/belltail-motion-v5-phase4.md)。使用 [phase4.py](V5/phase4.py) 的 `bake` 和 `export` 生成七条动作和三档胶囊网格，队列调用 [import_phase4.py](V5/import_phase4.py)。V5.1 攻击包继续使用。

- **V5.1**　[六招出手与波峰材质](../../../Docs/Monsters/belltail-motion-v51-impact.md)。使用 [impact.py](V5/impact.py) 和 [attack_snap.py](V5/attack_snap.py)，六条攻击使用 `A_BT51_`，待机和移动仍为 V5。原 V5 的起手帧和命中窗口以 V5.1 帧表为准。

- **V5 第三期**　[波峰和喉部](V5/import_phase3.py)只导入新版表面，砸地和咆哮由 V5.1 一并导入。

- **V5 第二期**　[采样来源](../../../Docs/Monsters/belltail-motion-v5-phase2.md) · [phase2.py](V5/phase2.py) 的 bake 保留早期攻击采样，正式攻击走 [V5.1](V5/import_impact.py)。

- **V5 第一期**　[来源、时间表与恢复](../../../Docs/Monsters/belltail-motion-v5-phase1.md)。待机、缓行、追击、起步、收身、近咬使用 [V5](V5/) 下的制作脚本和 `/Animations/V5/` 独立序列，转向由运行时路径和头颈、尾锤跟随共同解算。下方 V4 J 普通咬击回执仅对应旧版，V5 双牙按 [contact_data.py](V5/contact_data.py) 生成。

- **共鸣咆哮**　[声部](V4/roar_voice.py) · [命中后处理与声音导入](V4/install_roar.py)。波峰取 V5。

## 早期制作依赖与历史审查

保留共用绑定、原始运动供体、软体输入及圆环。以下 V3、V4 路径记录早期流程，不作为当前动作发布入口。

- **模型、绑定与三档蒙皮**：`V2/bake.py` 读取 `F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/BelltailSerpent/{Rig/*_V1.blend,Textures,MeshyRaw}`，经 `V2/paths.py`、`choreography.py`、`solve.py`、`blender_io.py` 生成 `Motion_V2_20261224`（母版、采样、三档 FBX）。
- **V3 动作与 UE 接入**：`V3/run.py bake` / `export`（`author.py`、`acting.py`、`attacks.py`）生成 `Motion_V3_20261224`；`import_v3.py` 导入 `SK_BelltailSerpent`、三档 LOD、21 条动作、材质与物理体。
- **V4 战斗动作**：`V4/run.py` 加 `--B` / `--C` / `--D` 依次复用 `hunt.py`、`sweep_b.py`、`combo.py`、`slam_d.py`，`master.py` 生成 60 fps Blender 母版、锁根 FBX、`Motion_V4_D_20261224/attack.json` 与 `import_spec.json`。V4 审片与视频脚本已退役；`lenses.py` 仅作为 `combo.py` 的相机计算依赖保留。
- **尖啸与连环尾锤**：`V4/shriek_mesh.py` + `install_shriek.py` 生成 `/Shriek/` 三档半透明波面与后处理材质；`V4/drum_i.py` + `drum_ring.py` + `install_drum.py` 生成 `A_Belltail_TailDrum`（15 秒、10 拍）与 `/TailDrum/` 三档圆环。
- **连续软体尸体**：`V4/corpse_g.py` 从 `Closeout_V4_J_20261226/inputs/CorpseV3` 拟合最终绑定；`V4/install_corpse_g.py` 读取 `Closeout_V4_J_20261226/inputs/CorpseG` 重建并绑定 `/SoftCorpseG/`，安装后自动配置并重生成三档非 Nanite LOD。

## 终版核对与输入

- `python -B -X utf8 Tools/Monsters/BelltailSerpent/V4/check_reach.py`：读取 `F:/FPSGAMEData/ArtProduction/BelltailSerpent/Closeout_V4_J_20261226/inputs/ue_tracks.json`，写入同目录 `reach.json`。终版结果：普通咬击、突袭、重砸双咬与尖啸的真实攻距误差 `≤0.499 cm`、81 个连招站位、526 档直退速度通过。
- `V4/read_reach_ue.py`：UE 5.8 无头回读五条正式动作到同一 `inputs/ue_tracks.json`。
- `BelltailCloseoutAuditCommandlet`：无头执行 `-run=BelltailCloseoutAudit`，核对历史蛇身命中与 `head/jaw` 要害历史回放。
- 需长期保留的中转输入已集中到 `F:/FPSGAMEData/ArtProduction/BelltailSerpent/Closeout_V4_J_20261226/inputs/`：`ue_tracks.json`、`Motion_V4_A_motion.json`、`CorpseG/{cage.json,embedding.bin,authoring.json}`、`CorpseV3/{cage.json,surface.bin}`。SourceAssets 中 V1 母版、V2/V3/V4 A–D/I 母版、尖啸源与贴图为顺序重建依赖，保留在 F 盘；旧审片、阶段批次、V1 FBX、暂停台账、审片脚本与缓存已带 SHA-256 移入 `trash/BelltailSerpentCloseout_20261227/`，清单见同批 `retired.json`。
- 终版运行约束：蛇身普通与要害命中都按 31 个物理骨骼形状回放历史姿态；`SK_Belltail_CorpseG` 为 3 LOD（`105,937 / 50,570 / 21,696` 顶点）；尖啸/圆环为半透明 Non-Nanite 3 LOD；巨钟反击按服务器收到时刻前后 `0.25 s` 直接钟壳/钟舌接触判定，连续 3 拍打断并眩晕 6 秒。仍未经真实联机、画面、音频或帧率验收。
