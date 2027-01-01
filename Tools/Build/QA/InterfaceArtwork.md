# 界面图片和原生资源的打包范围 · R10

[打包标准工作流](../../../skills/fpsgame-qa-packaging/SKILL.md) · 逐项覆盖表（本机记录） · 分类与回退表（本机记录） · 结构化记录（本机记录）

## 第六版排查结论

按界面当前读取方式核对 QA_000006（发行 ID `78391914667944ec8871aa3d947943da`）的 UFS 清单、pakchunk1 数据表、pakchunk2 原图、Cook 引用记录和 37 份 IoStore 索引。对照结果衡量资源可用性，未启动游戏验图。第六版安装目录保持原样。

| 项目 | 第六版实况 | 后续处理 |
|---|---|---|
| 原图 | 三个界面资源根中共 2,144 张，2,125 张 PNG、19 张 JPEG，2,136 张进入 Pak | 新增 8 张 HUD 根目录图片的 UFS 暂存。全部原图均可解码，未发现全透明贴图 |
| 数据表 | 21 份物品、技能、制作、弹药、装备及改装数据表都能在 Pak 内定位 | 路径核对覆盖实际表名及目录，不以同名字符串命中判定 |
| 原生资源 | 407 个界面、展示网格、材质和纹理包中，404 个有真实导出，其中 54 个在旧强制清单，350 个靠其他依赖进入 | 为原本未独立保护的 350 个包增加明确保护。剩余 3 个原生技能纹理按白名单补建 |
| 村庄与据点 | 原图统计有交集，专门的双路径核对仍保留 | 沿用[村庄与营地图标清单](VillageArtwork.md)，不要将两份报告的数量直接累加 |

### 明确修复

- [HUD](../../../Source/FPSGAME/UI/ColdSteelHUDReadouts.cpp) 原暂存仅包含 Navigation 子目录。现在覆盖 ColdSteelUI/Icons 根目录和子目录，补进 rain-light、rain-moderate、rain-storm、gold、health_potion、mana_potion、invasion 和 fps_akm 共 8 张 PNG，原图合计 496,107 字节。小雨图标有四次实机缺图日志。M4 图片按实际的 ColdSteelData/Icons/ue_m4a1.png 位置回退。
- [钓鱼结果卡](../../../Source/FPSGAME/Fishing/FishingHUDWidget.cpp) 使用 ColdSteelData 相对路径，去掉重复的 UI/Icons。取消永久 AddToRoot，贴图由控件持有并随切换和销毁释放。
- [仓库](../../../Source/FPSGAME/UI/ColdSteelWarehouseModel.cpp)和[联机通知](../../../Source/FPSGAME/Multiplayer/ColdSteelPlayerProfileAdmission.cpp)采用现役 Icons/AlchemyMaterials20261015/alchemy_redvein_extract.png。覆盖研究站结算与仓满暂存提示，不改变发放、扣费、存档和网络字段。
- [武器图标](../../../Source/FPSGAME/UI/ColdSteelWeaponIcons.cpp)区分部件卡片和整枪图。M1911 的 split_bolt、deadeye_bounty 及 Pit Viper 的 venom_bite、vector_calibration 有配件图但没有同名整枪 PNG。缺专图时保留实时捕获与基础目录图，避免出征、强化、商店、背包和炮塔请求空路径。不会把配件图当成整枪图。
- 技能栏、魔法轮盘和法杖读数涉及 51 张主技能原图。盾牌精通、盾击、圣域原图在包中，但缺原生纹理。下一次完整 QA 构建才在现有 V4.2 图标准备批次补建。154 张专精图按实际 PNG 路径核对，不为只读原图的界面生成冗余纹理。

### 区分有效回退与缺包

- 对照 items.json 的 652 条记录、82 件装备的目录图、弹药与合成图标、马具和 20 枚马匹词缀。魔晶双手剑有按定义名读取的整剑图，改造券保留表中指定的扳手字符。旧引擎的 res:// 和 assets/ 引用不作为 UE 输入。
- 23 把枪共 181 个可用分类入口，覆盖通用、专用、带框及原生分类贴图。检查 1,307 张改装原图，包括 422 张 FramedFirearms 和 53 张 FramedBows。20 个选项组合未找到专属卡片，已有分类图可用，涉及重型 VEX 消音器、沙漠之鹰竞赛扳机、RSh-12 五发快装器与轻型快速扳机。未新画部件图。
- 按表和源码保护装备展示模型、武器摄影棚、材质、法杖选项和实时图标依赖。实时渲染目标、程序描画图形、拍摄工具输出与玩家自定义图片不要求静态 PNG。原图存在时，缺少非加载链必需的同名 .uasset 不单列成错误。

## 后续正式打包

1. [路径解析与只读对照](Audit/interface_art.py)按实际目录、界面代码和数据表构建清单。新增界面目录、格式或其他加载器时，在同处登记来源。不要按历史数量生成占位图。
2. [受控原生纹理准备](Audit/prepare_village_icons_ue.py)仅在用户明确打包时进入统一队列。保留原村庄 5 张白名单，再允许 3 张主技能图。只新建缺失项，不覆盖已有资产，原图或已导入的必需资产异常时停止。原始图片仍走 UFS。
3. [Cook 计划](Audit/prepare_scope.py)把具体原生包加入强制清单，其他原图只走界面 Pak。原图族、解析路径和回退记录随 `Evidence/inputs.json` 的 `interfaceArt` 保存。
4. [容器核对](Audit/verify_iostore_maps.py)分别核对原图和表的暂存路径及 Pak 目录、原生包的计划、Cook、Stage 和 IoStore。缺项阻止签名。两份界面结果都写入 `world-containers.json`，与同一份 inputs.json 摘要一同受签名保护。旧包可恢复，但不能绕过新规则直接做纯代码更新。
5. 用户明确要求独立排查旧版时，可在工程根运行以下只读入口。对照当前工作区与指定发行版，输出 JSON，不启动 UE 或打包。

```powershell
python -B -X utf8 Tools/Build/QA/Audit/interface_art.py --inspect-existing F:/FPSGAMEData/Builds/QA/Current
```

本次只完成现有成品对照与源码、配置、打包脚本调整。开发模块构建见合批回执（本机记录），实际游戏表现待下次发布后由玩家确认。
