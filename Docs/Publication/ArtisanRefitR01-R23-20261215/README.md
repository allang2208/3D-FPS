# 改造台 R1–R23 发布与恢复

本批只发布改造台工作。完整工作台部署在本机 FPSGAME，公开主线包含可独立使用的组件、材质配方、维护经验，以及按文件核对的集成补丁。没有通过发布操作替换本机其他任务的未提交修改。

[三维预览、定位和测量记录](../../UI/artisan-refit-cube-plan-20261212.md)

## 仓库内容

- [动态墙面](../../../Source/FPSGAME/UI/ArtisanRefitWall.cpp)与[顶点位移配方](../../../Tools/UI/ArtisanRelief/create_wall_gpu.py)共用原来的哑光表面公式。保留 [R8 回退](../../../Tools/UI/ArtisanRelief/create_wall.py)。每个砖块的系数只上传一次，墙面与相邻遮光共用相位。
- [实体卡片](../../../Source/FPSGAME/UI/ArtisanRefitCardBody.cpp)、[公共控件](../../../Source/FPSGAME/UI/ArtisanRefitDesk.cpp)、[舞台状态](../../../Source/FPSGAME/UI/ArtisanRefitStage.h)、[手势入口](../../../Source/FPSGAME/UI/SM4PreviewSurface.h)及预览部件的栏位标签按工程路径存放。运行时构造几何所需的 MeshDescription 模块同步登记。
- [集成补丁](Integration/workbench.patch)收录依赖完整宿主的 41 个路径，包括三维投影与走线、顶栏、子菜单、只读对比、库存请求与回执、工作台及离屏检查。每个输入和输出的 SHA-256 见[补丁清单](Integration/manifest.json)。代码与配置只提取本模块涉及部分。没有携带平行的型号专属实现、其它 NPC 任务、地图和全局数值调整。
- 技能更新见[三维卡片与投影](../../../skills/_shared/ue5-ui-umg-slate/SKILL.md#改造台的三维卡片和只读预览)、[工单与影子档](../../../skills/_shared/ue5-save-load-replication/SKILL.md#改造工单和影子档)、[预览计时](../../../skills/_shared/ue5-performance-packaging/SKILL.md#动态预览墙面与离屏计时)。

## 集成边界

公共基准为 `2a7848d689c18e463f1b5871f5e937fcb2c00eba`。开发目录已有的图纸档案、工匠会话、部件映射和工具强化分离等前置改动尚未完整进入该基准。为保留其他任务的开发边界，共享调用点按补丁交付。仅拉取此提交不会自动启用完整页面。

补丁以该基准为合并参考，采用零上下文，避免带入相邻未发布代码。已在单独索引运行 `git apply --cached --check --unidiff-zero --whitespace=error-all` 并在该索引试应用，逐一比对全部 41 份结果。只在输入散列一致的隔离副本上重放。正式集成时按实际宿主合并，保留宿主专属路径。已接入的完整 D 盘工程不重复应用。

1. 核对 `ModificationPlans`、`DesignFolioEntries`、已学习图纸的库存事务、工匠的会话与退回入口，以及预览部件归属解析。保留宿主对专属模型的标记与约束。
2. 保持双方库存请求枚举和字段次序一致，保留已存在的图纸等操作，追加改造动作。按宿主的通用会话校验接口核对目标、所属角色与距离。主客端必须一并更新。
3. 使用 UE 5.8 对应源工程恢复 `/Game/UI/GunsmithWorkbench/ArtisanRefit/M_ArtisanTileSatinR8` 和 `M_ArtisanTileWaveR20`。沿用同目录 Cook 范围。材质生成脚本保护现有包，不对已有包重复写入。图标、字体、游戏目录与模型从已授权的本地内容恢复，遵循 [AssetSetup](../../AssetSetup.md)。本次不公开 UE 二进制、外部来源媒体或个人存档。

## 已有证据

下列数据来自本机完整宿主。公开基准只完成源码差异和集成补丁检查，不等同于一次完整宿主编译。

| 范围 | 本机记录 |
| --- | --- |
| R20 墙面 | 比较 360 对同机位无损帧和 3,000 次采样。动态场景预览 CPU 更新中位数降低 95.1%–96.2%，GPU 队列区间没有稳定降幅。 |
| R22 定位 | 五组相同视角 235 点次中，排版偏移超过 0.5 像素由 80 次降至 0 次。缺少独立网格或明确标记时保留估算。 |
| R23 工单 | 42 件装备生成 827 份 NPC 和 1,098 份调试单项请求，校验差异为 0。主工程和隔离数据各 27 项检查无失败。 |
| R23 性能与资产 | 1600 × 900 离屏采样 500 次。复查 27 个既有网格，新导入模型为 0。未调整共享模型的 Nanite 或 LOD。 |

未完成真实双机、断线重连、专服、PIE 或打包测试。真实玩法验收需覆盖多人同时试装、确认中断线和晚加入。版本备份待纳入实际备份批次。

## 本地归档

[清理摘要](cleanup-summary.json)记录生产资料退役批次。D 盘 `trash/ArtisanRefitR01-R23-20261215/` 与 F 盘 `trash/ArtisanRefitR01-R23-20261215/` 按原相对路径存放。完整清单在 F 盘 `ArtProduction/ColdSteelUI/ArtisanRefitR01-R23-20261215/`，包含目标位置、大小、散列和独立联接回执。恢复时先按清单核对目标，禁止把活动 Content、Plugins、Shaders 当作临时宿主副本。获选房间、下拉菜单和顶栏参考图以及正式配方保留在原目录。
