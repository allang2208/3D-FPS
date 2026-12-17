# Clearwater V2 · 推广与雨天联动

[工程目录](../../../Docs/Production/README.md) · [双样板](../ClearwaterV2/README.md) · [材质对应表](F:/FPSGAMEData/ArtProduction/ClearwaterV2/20261217-Rain/materials.json) · [发布回执](F:/FPSGAMEData/ArtProduction/ClearwaterV2/20261217-Rain/published.json)

## 范围

- 东溪、翠影湖、平原水塘和原丘陵河道在 [RiverPilotFXSubsystem](../../../Source/FPSGAME/WorldGeneration/RiverPilotFXSubsystem.cpp) 按原入口绑定。东溪保留原样板的高速水流，低流速带逐渐转入低频湖面，林下水塘单独保留原深度与岸边泡沫。林下水塘从已有雨纹之前的节点接出，避免双层雨圈。
- 迷宫 T3 大池及上层泉碗保留已认可的水色、出水、微波、发光补偿和水位。下池避开八角泉碗在水面上的投影。固定入口和随机房间的石盆只换第 2 号水材质槽。罗马喷泉保留实例相位、供水、喷雾预算、Jet 和近远溢流材质。旧的 20/40/62 米默认档位迁移至 30/80/160 米，单独配置的喷泉保留距离。
- 白崖矿洞按原实例分别保留暗溪、梯田跌水、水槽、地下湖、护城河、滴水和尾水流向。瀑布只调整水帘槽的流速变化及远景采样。地下水和室内洗手盆不直接使用室外雨纹。没有更改碰撞、门禁、奖励、饮用属性或存档。主神空间、非水液体和装饰性容器排除在这次推广之外。

## 天气与预算

[天气更新](../../../Source/FPSGAME/WorldGeneration/RiverNativeOptics.cpp) 沿用水体原有 0.25 秒光学更新，由流体子系统获取天气管理器，读取平滑后的实际雨强、风向和项目共用的阵风时钟。只在数值有变化时写一份 MPC_CWR_Weather，不更改天气排程。停雨后石材继续使用原有 WeatherWetness。露天水面的雨纹按世界坐标和水面位置生成。木桥按 EastBridge-R1 桥心和桥面尺寸做软遮挡，罗马喷泉轮流使用已有流体遮挡缓存采样池沿。这是局部近似，未为每个像素检测屋顶。

[雨纹](rain.ush) 晴天和 160 米外直接跳过。小雨一组，雨强超过 0.46 后淡入第二组。30 米起淡出单滴，80 米起淡出风浪扰动，更远仅调节雨天反光。主要水平面沿用 21、13、7、3 项频谱分级，特殊水槽、瀑布保留自己的模型。雨滴不创建独立粒子、不占八个击水槽。射击和尾流复用 V2 单世界 128² 局部波场。新增七处 [水面边界](../../../Source/FPSGAME/Water/ClearwaterWaterlines.inl) 由 [原网格](bake_inputs.py) 离线生成，用奇偶规则保留岛和孔洞，查询先排除不相交的包围盒。

## 制作与恢复

[stage.py](stage.py) 在 Work/WaterV2/RainStage 准备隔离工程，[inputs.py](inputs.py) 读取原始材质绑定，[bake_inputs.py](bake_inputs.py) 输出 [源模型轮廓数据](F:/FPSGAMEData/ArtProduction/SourceAssets/ClearwaterV2/20261217-Rain/)，[shorelines.py](shorelines.py) 生成接触边界。[author.py](author.py) 与 [compile_water.py](compile_water.py) 创建独立副本，[publish.py](publish.py) 将 31 个包发布到 /Game/Fluids/ClearwaterV2Rain。原版和 V2 双样板原件均保留。[运行映射](../../../Source/FPSGAME/Water/ClearwaterRain.cpp) 使用完整包路径，匹配失败沿用原材质。

启动参数 `-CWSamplesOnly` 关闭本轮推广并保留双样板。`-CWLegacy` 同时停用双样板。永久回退时参考 [推广前源码](F:/FPSGAMEData/ArtProduction/ClearwaterV2/20261217-Rain/Before/)，只逆向合并本次增量，保留并行修改。NAS 待备份。本轮未启动游戏、截图或实测雨天性能。
