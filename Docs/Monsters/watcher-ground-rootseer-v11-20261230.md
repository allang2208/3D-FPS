# 观者砸地与魔眼菌丝树精扎根

## 观者 · GroundWaveV5

提灯观者、发狂的提灯观者与无眼观者共用 [ChainWatcherMonster](../../Source/FPSGAME/Monsters/ChainWatcherMonster.cpp)。[WatcherSlamGround](../../Source/FPSGAME/Monsters/WatcherSlamGround.cpp) 从胶囊脚底分步走到墙体裁剪后的落点，比较候选面的高度与前后坡度，排除生物、物理道具和不连续的顶面。保留原有提前量、遮挡、260 / 460 cm 内外圈和 1.07 秒接触时刻。

预警和冲击共用 56 个方向、8 圈采样，沿水平半径投影，离地 1.4 cm。无支撑和高差断裂处不连三角面。预警沿用原材质和跟踪刷新门槛。冲击波只在生成时投影一次，主波、延迟 85 ms 的余波与紫色波峰共用一张网格。波峰改成贴地发光，保留独立飞石、扬尘、地裂、闪光和镜头震动。爆破兵、重梁怪及观者激光仍用各自的表现。

- 材质由 [step24](../../Tools/Monsters/ChainWatcher/step24_import_ground_wave_ue5.py) 生成至 `/Game/Monsters/ChainWatcher/VFX/M_ChainWatcher_GroundWave`，沿用重梁怪波纹贴图。[导入回执](F:/FPSGAMEData/ArtProduction/ChainWatcher/GroundWaveV5/import.json)
- 回退到 V4.6 时一并恢复观者头文件与实现中的旧预警和三层冲击组件。旧的重梁怪波纹、树精波峰包均保留。

树精已恢复到 [V10 动作版](rootseer-v10-motion-20261230.md)，停用输入见[移交记录](../Production/Closeout-PI-20270101-1556/README.md)。
