# 机枪塔弹道压力场

从工程根运行，使用已构建的 `FPSGAMEEditor Win64 Development`。脚本复制项目配置、模块和运行参数到 F 盘隔离目录，使用回环地址、独立用户目录和测试档。只对本批次启动的进程设置超时。不要将测试场放入正式地图。

```powershell
py -3.11 -B Tools/Weapons/TurretFlightStress_20261228/run.py fixed dedicated --seconds 5 --capture
py -3.11 -B Tools/Weapons/TurretFlightStress_20261228/run.py coop listen --seconds 5 --capture
py -3.11 -B Tools/Weapons/TurretFlightStress_20261228/run.py obstacle dedicated --moving --seconds 5 --capture
py -3.11 -B Tools/Weapons/TurretFlightStress_20261228/run.py compare listen --levels 96,96,96,96,96 --probes 0,1,2,3,0 --seconds 5
py -3.11 -B Tools/Weapons/TurretFlightStress_20261228/analyze.py fixed coop obstacle compare
```

每次使用唯一批次名。统计脚本可接收完整目录名。默认画面为 D3D12、1920×1080，关闭垂直同步、动态分辨率和声音。监听服渲染主机，专服渲染客机，另一端用 NullRHI。使用 `listenwire` 或 `wire` 时两端均不渲染，仅用于消息诊断。两端都渲染可用 `both`，会共用同一 GPU。测试预热会排除开始的加载时间，`load.csv` 最后一栏记录同期其他 UE 进程号。压测用独立小场景，未计入村庄、怪物群、音效混音等整体开销。

每档正式采样前预热 3 秒。帧率按采样中逐帧间隔的平均值取倒数，P95 取帧间隔第 95 百分位。专服的 `world_ms` 是游戏世界 Tick 的墙钟时间，`cpu_ms_per_s` 是进程各线程每秒消耗的 CPU 毫秒。每档最后 450 毫秒不纳入发射样本，留给在途、消息和淡出。按塔编号、循环相位和同机性能计数器的一秒窗口关联发射、第一枚弹丸终点与绘制。只追踪每次扳机代表弹，不能用这份统计推断霰弹全部弹丸或伤害奖励。

| 事件 | 含义 |
|---|---|
| S / H | 权威开火与物理终点，H 的标志为 1 表示击中后方靶面 |
| N / I | 已安排网络发送、客机进入 RPC，I 的标志为客机估算消息年龄毫秒数 |
| C / R | 本地表现选择、客机收到实际终点。C 的标志按位为路径 1、闪光 2、烟雾 4 |
| Q | 已确认终点等待普通池或特殊池的槽位后重试，不重复计入网络接收次数 |
| O / D | 光柱占用槽、归还槽。D 记录最后可见变换的前端、提交次数与屏幕渲染时间戳是否推进 |

屏幕时间戳是渲染器提供的组件证据，不能逐像素判定遮挡。命中误差取 D 和 H 的三维距离，不能用重新计算的射线代替。开火、光柱和实际终点按 `summary.csv` 分栏，单发异常详见 `exceptions.csv`。实验用的投影或枪模排除只允许放在监听服最后一档。
