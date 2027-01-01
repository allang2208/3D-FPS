# 村庄科技树与营地升级图标 · QA 打包规则

[界面加载入口](../../../Source/FPSGAME/UI/ColdSteelVillageTree.cpp) · [升级面板](../../../Source/FPSGAME/UI/SOutpostUpgradePanel.cpp) · [据点数据](../../../Source/FPSGAME/WorldGeneration/VillageOutpostUpgrades.h) · [弹药来源](../../../Source/FPSGAME/Building/CraftingSystem.cpp)

## 第六版的缺口

第六版逐项对照（本机记录）来自已有试玩日志、签名发行包的 UFS 清单、真实 Pak 目录索引和 37 个 IoStore 索引。没有为这次排查启动游戏或打包。

界面先按 `/Game/路径.对象名` 加载 Texture2D，失败后再尝试 PNG/JPG。117 处引用去重为 110 张图。原图全部在 pakchunk2 内，暂存清单有 105 个同名 .uasset，IoStore 实际原生导出只有 58 个。51 个失败对象在现有日志中有记录，另有 1 个备用图缺包。日志不能证明每次原图回退的最终显示效果。

| 用途 | 第六版结果 | 下一次完整 QA 构建 |
| --- | --- | --- |
| 村庄科技树 24 个项目和 1 个备用入口 | 城墙、铁匠铺、木匠铺、裁缝铺 4 个主图查找失败，备用 village 也只有 PNG | 按原路径补建 5 个 Texture2D。水晶、守备机械、共用营地图标分别追踪 |
| 9 处营地和 37 条升级轨道 | 9 张横幅和 36 张常规升级图有原生导出。第 32 号铸造轨道单独使用锻造合金坯 | 按实际枚举及显示用图核对，保留铸造的材料图和通知复用的冶炼图 |
| 作物、药剂、花费与弹药 | 4 种作物、3 种药剂、4 张材料、35 张蒸汽工坊弹药，连同铸造，共 47 个原生包未导出 | 从表和代码取实际路径，加入精确强制烘焙清单，保留原图备用 |

弹药依据 ammo-crafting-recipes.json 的产物、ammo_types.json 的启用状态与 items.json 的 ue_icon 解析。无物品图标时使用弹药类型的 icon，专用弹药读取 steam_tier。保留 G18 与 M16A2 两个专用条目，不把全部 ColdSteelData/Icons 加进 AlwaysCook。以上数字为第六版记录，运行时清单由脚本按当期数据重新生成。

## 下一次明确授权打包时

1. [预备脚本](Audit/prepare_village_icons_ue.py) 经 V4.2 的 Invoke-UEPython 独立完成。检查同路径对象类型及尺寸，只允许补建 Content/UI/VillageConstruction 下缺失的 wall、blacksmith、carpenter、tailor_shop、village。新建项设为 UI 纹理，保留透明通道，禁用流送和 mip。已存在的纹理不改写。其他缺包、路径冲突或损坏时停止，恢复正式素材后再处理。脚本本身不生成游戏版本。
2. [路径解析](Audit/village_icons.py) 和 [烘焙清单](Audit/prepare_scope.py) 在正式包的输入快照中重新解析 UI，复核预备批次、文件哈希和映射。清单以 `+/Game/...` 形式传入现有 Cook 回调，不增加整个图标库或整棵目录。来源与绑定保存在 Evidence/inputs.json 的 villageUI。
3. [成品核对](Audit/village_icon_check.py) 逐路径核对计划、ReferencedSet、暂存原生纹理、IoStore 实际 .uasset 导出、UFS 原图、pakchunk2 完整路径索引。原图与原生包分别核对。同名文件、文件夹存在或暂存清单命中不够。校验范围为当前 Windows UE 5.8 明文 v12 Pak 与既有 IoStore 版本，索引格式或分包策略变化时需适配后再交付。
4. Evidence/world-containers.json 的 villageUI 记录用途、绑定数、唯一图数和输入摘要，随原生容器报告一起签名。历史版本仍可恢复，缺少图标证明的旧版不得用作新纯代码快包的起点。下次必须走完整 QA 入口。
5. 后续用户明确要求单独排查图标时，可对已发布版本运行 `python -B -X utf8 Tools/Build/QA/Audit/village_icon_check.py --inspect-existing F:/FPSGAMEData/Builds/QA/Current`。该入口只读并输出 JSON，按当前工程映射对照旧包，不修改存档、不签名、不启动 UE。

实际 UI、材质呈现和联机体验由玩家在新包中确认。若仍有缺图，需结合界面截图、对应节点 ID、加载日志和该版的 villageUI 记录排查显示链。
