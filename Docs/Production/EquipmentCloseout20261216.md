# 装备、工坊和设计图册收尾 · 2026-12-16

后续新增套装执行[护甲套装七步标准](../../skills/ue5-armor-set-workflow/SKILL.md)。工作区发现入口为 `D:/FPS3D/.agents/skills/ue5-armor-set-workflow/SKILL.md`。原有服装标准继续负责建模与穿搭。属性与强化、图标、背包浮窗、配方与学习、小游戏剪影和图册均列为套装交付内容。

## 完成范围

### 追加 · 20261216-FolioLesson

[教学赠册](../UI/equipment-plans-20261212.md)与[背包分卷](../UI/design-folio-plan-20261212.md)已接入。源表核对覆盖 68 张有效装备图纸、116 件对应成品。22 张裁缝图纸覆盖 70 个有效配方，每个成品对应一张学习图纸。12 套、3 条独立腰带和 7 款背包都有图版。普通工作台 7 项工具、火把及马具沿用通用页。原定暂缓的 7 件独立服装不在有效配方内。

本次复查限于源码、配方、图版文件和构建。未运行游戏。单机满包重领、双人分别领书、断线恢复、仓库取放、旧档合并与销毁拦截均待实际体验。

### 防具分卷

| 分目 | 五件套 | 独立腰带 | 跨页 |
| --- | ---: | ---: | ---: |
| 战术 | 3 | 1 | 19 |
| 魔法 | 3 | 1 | 19 |
| 重甲 | 3 | 1 | 19 |
| 射手 | 2 | 0 | 12 |
| 工作 | 1 | 0 | 6 |
| 合计 | 12 | 3 | 75 |

60 个部位各自裁制。12 套均按整套学习和收录。射手三件、工作四件按原要求暂缓，保留旧物品与兼容卷轴。全目录有效装备制作图纸 68 张，另保留 7 个暂停定义。首次矿洞图纸、铁匠和木匠教学、F6、书籍 Esc 和直击暴击路径做了源码核对，未重跑实际剧情、输入及战斗。

## 修复

- ST6 物品及配方中缺失的五件套编号已按战斗表补齐。浮窗优先使用[登记套装的名称和件数](../../Source/FPSGAME/UI/ColdSteelItemTooltipSummary.cpp)，减少查全表的操作。
- 63 件套装部件和腰带有 32 件图标框或轮廓需校正。使用[剪影工具](../../Tools/Items/EquipmentBlueprint/armor_patterns.py)按整幅透明画布等比对齐，对鞋靴和手套的分离部件连接最近边缘。保留设计难度、时间、属性和原 PNG。[改前表与指标](F:/FPSGAMEData/ArtProduction/EquipmentBlueprint/Closeout20261216/Patterns-20261216-215954-992291/) · [重算后零超阈值](F:/FPSGAMEData/ArtProduction/EquipmentBlueprint/Closeout20261216/Patterns-20261216-220009-941043/metrics.json)。
- 修正旧腰带实例可能仍引用原掉落模型的问题，保留原实例、强化、位置和品质。暂停图纸的旧描述随目录刷新。见[迁移入口](../../Source/FPSGAME/Items/TacticalPlans.cpp)。
- 以前裁剪结算与读档分数精度不同。现在通过判定后按一位小数保存和结算，满分与 10% 材质保底时回执和成品均为 +25.00%。

## 联机

1. 旧部位卷轴在物品校验前迁移，避免客机旧定义被误删。学习回执返回统一的套装编号。定期上传不再覆盖或额外授予已确认的装备与改造图纸，镜像按库存版本选择学习记录。普通发现条目仍合并。见[准入](../../Source/FPSGAME/Multiplayer/ColdSteelPlayerProfileAdmission.cpp)、[合并](../../Source/FPSGAME/Multiplayer/ColdSteelProfileMerge.h)、[回执](../../Source/FPSGAME/Multiplayer/ColdSteelInventoryRequests.cpp)。
2. 正式裁制原先由客机本地扣料与生成装备，现使用[服务端工单](../../Source/FPSGAME/Building/TailoringOrders.cpp)。客机经[工作台请求](../../Source/FPSGAME/Multiplayer/ColdSteelStationNetwork.cpp)提交意图，服务端检查角色、当前工作台、距离、学习记录和用料。工单存于角色档案，记录实付、选材和已结算品质。按库存版本及工单编号防重复，领取和清单一并提交，满包保留成品。失败或取消逐项折半退料，放不下则保留原单。练习不付费也不产物。
3. 结算一次提交最多 2,400 个量化点，轨迹原始载荷最多 9,600 字节，不逐帧发包。主机按真实轮廓重算分数，留 3 秒网络延迟余量。未完成工单恢复时要重新描线，沿用开工时间。首次带工单进入新房间时核对学习与账单，免材料开发工单或无法核对的旧单需先在原世界结清。首次加入仍采用工程现有的角色档案信任边界。轨迹复算无法证明输入来自真人。
4. 专服从[实测包围盒表](../../Content/ColdSteelData/folio-pickup-bounds.json)取得工程材料、图册、魔法书、四款腰带及卷轴的碰撞尺寸，保留服务器物理盒，避免单为取得边界同步加载展示模型。更换网格后要重建尺寸表。见[掉落物](../../Source/FPSGAME/UI/ColdSteelPickupConsumable.cpp)。

## UE 资产与性能

工程材料、编绳卷轴、装备图册、魔法书包边和四款腰带目录共读取 321 个包，记录 88 个网格、181 张贴图、60 条材质记录，含依赖。过去只修改图纸的装备没有重新导入，未将其所有历史网格计入本轮实测。详见[网格明细](F:/FPSGAMEData/ArtProduction/EquipmentBlueprint/Closeout20261216/models.csv)、[材质明细](F:/FPSGAMEData/ArtProduction/EquipmentBlueprint/Closeout20261216/materials.csv)、[贴图明细](F:/FPSGAMEData/ArtProduction/EquipmentBlueprint/Closeout20261216/textures.csv)。

| 本次涉及模型 | 数量 | UE 三角面 | Nanite 与 LOD |
| --- | ---: | --- | --- |
| 腰带穿戴 | 72 SK | 近景 138,092–297,477，远景 21,280–63,638 | 关闭，原生蒙皮与摆动，三级 |
| 腰带拾取 | 4 SM | 近景 138,092–295,932，远景 6,904–14,793 | 关闭，可移动，四级，独立物理盒 |
| 工程材料 | 1 SM | 11,052 / 4,744 / 1,900 | 关闭，三级，一个简单碰撞 |
| 编绳卷轴 | 1 SM | 23,984 / 7,928 / 3,030 | 关闭，三级，一个凸包 |
| 合起的图册 | 1 SM | 8,268 / 3,298 / 746 | 关闭，三级，一个简单碰撞 |
| 打开的图册书封 | 1 SM | 13,872 | 关闭，固定近景离屏组件，单档，无碰撞 |
| 炼金书与翻页骨骼 | 1 SM + 1 SK | 444、8,860 | 关闭，低面掉落物与近景翻页各单档 |
| 工坊装饰底框和五片拼片 | 6 SM | 1,468、每片 376 | 关闭，低面近景小游戏，单档 |

没有批量开启 Nanite。上述范围由蒙皮、近景读物、物理小件和小游戏组件组成。腰带仍是几何成本最高的部分。[穿戴组件](../../Source/FPSGAME/Characters/FPSModularOutfitComponent.cpp)保留本人近景和常规投影，关闭腰带的动态光追可见性。世界腰带按最近视点在约 6.2 m、14.5 m 进入较低细节档，回程阈值为 5.2 m、12.5 m。原始资产允许光追与组件实际参加光追是不同设置。

[阅读器](../../Source/FPSGAME/UI/DesignFolioReader.cpp)与[翻页组件](../../Source/FPSGAME/Building/CookingManualComponent.cpp)改为保留公共图集，异步请求当前和前后详情图。离开窗口释放句柄，缺图有返回入口。114 张正式跨页为 3,072 × 2,304 的 BC7 无 mip 贴图，其中防具 75 张，其他装备 39 张。仅按详情纹理估算，每张 6.75 MiB，全解锁同时引用从 769.5 MiB 降至最多三张 20.25 MiB。未计公共图集、两张翻页渲染目标、缓存和资源回收延迟，不能据此推算帧率或总显存节省。

## 证据与边界

- [目录核对](F:/FPSGAMEData/ArtProduction/EquipmentBlueprint/Closeout20261216/catalog.json) 1,225 项，0 问题。[复用脚本](../../Tools/Items/EquipmentBlueprint/Closeout20261216/)。
- [最终编译链接](../../Saved/BuildEditor/folio-closeout-20261216-220953.log) 成功，正式模块 `Binaries/Win64/UnrealEditor-FPSGAME.dll` 于 2026-12-16 22:10:29 写入，84,366,336 字节。27 个本轮 C++ 源文件与头文件均未晚于 DLL。没有打包。
- [工单隔离检查](../../Source/FPSGAME/Development/ArmorSetAuditCommandlet.cpp) 覆盖每套的可学习与对应配方，五种代表工单覆盖扣料、非法输入、重复提交、满包与档案往返。[311 项，0 失败](F:/FPSGAMEData/ArtProduction/EquipmentBlueprint/Closeout20261216/final-order-results.txt) · [执行日志](F:/FPSGAMEData/ArtProduction/EquipmentBlueprint/Closeout20261216/final-orders-20261216-221044.log)。直接调用结算函数，隔离角色和影子档案，不走真实 RPC 和工作台距离检测。
- [UE 实际资产回读](F:/FPSGAMEData/ArtProduction/EquipmentBlueprint/Closeout20261216/assets-20261216-221120.log) 退出码 0。默认工程的毛发深度阴影设置引起 Scalability 告警，早期命令返回 1。最终工单和资产检查均通过 `-DefScalabilityIni` 使用[临时配置](F:/FPSGAMEData/ArtProduction/EquipmentBlueprint/Closeout20261216/DefaultScalability.ini)，只在该进程排除两个重复毛发项，没有改工程全局画质。
- 新旧网络结构不同，联机双方须更新到同一版。按原表备份只恢复本批修改的字段。回退前保留有未结工单的存档，单件学习记录归并后无法反推出原先学过的部位。NAS 待备份。
- 未运行交互编辑器、PIE、真实主客机或专服进局，也未测 GPU/FPS。实机优先确认客机学习与上传交错、满包断线重进后领取、全解锁连续翻页和近距离多人穿戴腰带。
