# 黑暗大祭司 · 千面圣龛

树篱迷宫真结局的隐藏首领，恢复版本为 C16。造型采用 B 案，复用圣母身体和战斗骨架。女祭师破界时打断施法，面具位于双手之间偏前，随后人物后退。

## 运行时和制作源

- [角色入口](../../../Source/FPSGAME/Monsters/DarkHighPriestBoss.cpp)、[衣物绑定](../../../Source/FPSGAME/Monsters/DarkHighPriestCloth.cpp)、[选招与瞄准](../../../Source/FPSGAME/Monsters/ChoirDecision.cpp)、[结算](../../../Source/FPSGAME/Monsters/ChoirContact.cpp)与[特效](../../../Source/FPSGAME/Monsters/ChoirEffects.cpp)共用服务器施法时钟。Rake、Sunder 为近战，Needle 为远程，Chorus、Thorns、Threads 为特殊攻击，Eclipse 为大招，Ward 为护盾。
- [正式资产清单](packages.json)列出本角色目录内 81 个保留包。按长包名把 `/Game/` 映射至 `Content/`，补 `.uasset`，恢复后核对字节数与 SHA-256。包含模拟网格和物理资产预览依赖。共享角色、材质和特效仍依赖正式内容库。
- 制作源以 `SourceAssets/DarkHighPriest/` 为根。使用 `C13/Author/Offertory.blend`、`C11/Export/SK_DHV_Vestige.fbx`、`C08/Export/SK_DHV_CopeGuide.fbx`。动作优先取 C13 登场、C07 战斗与恢复、B02 保留的基础段。C14/Masters 为已选登场 A，C15/Masters 为八招及破盾。音源授权和分层记录在 C13/Audio，仅供项目内部恢复。
- 制作库索引 `DarkHighPriest_Final_20261227`，恢复时先取同名终版集和项目共享依赖。原始音频、角色、服装、概念图、二进制包和测试日志均不随 Git 分发。

## 共享代码接入

常规生成菜单、AI、攻防、碰撞与 Cook 路径已按远端基线单独合入。当前远端缺少本地完整的剧情与预加载基线，两个补丁供具备相应接口的工程使用。正式工作区已接入，无需重复应用。

1. 迷宫子系统须已有 `EHedgeMazeBossRoute::TrueDarkHighPriest`、`SpawnStageBossActorAuthority`、真结局友军生成与破界事件。按 [HedgeMaze.patch](Integration/HedgeMaze.patch) 接入角色和出生高度，保留普通路线。
2. 已有 `MonsterPreloadRegistry.cpp` 的工程按 [Preload.patch](Integration/Preload.patch) 接入类、软路径、主网格和核心动画预载。补丁上下文来自该阶段的本地接口。应用前先用 `git apply --check` 核对，缺少接口时先恢复对应模块。

## 证据范围

C16 完整制作工程曾运行独立专服与一个客户端，双方设置 55 毫秒延迟和 2% 丢包。记录到 8 次服务器命中、0 次客户端本地结算、8 次施法声音派发及 1 次破盾。监听主机与 GPU 帧耗时尚未实测。这些记录只对应当时的本地构建。源码发布未执行另一轮构建或游戏测试。
