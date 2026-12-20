# 鱼类背包图标与旧存档

从[制作索引](../../../Docs/Production/README.md)进入翠影湖，按[存储规则](../../../WORKFLOW.md#41-存储分配与文件操作边界)安排可编辑源和正式输出。

- 鲜鱼及风干咸鱼默认宽 1 格、高 3 格。使用 256×768 透明画布，鱼身长轴与格框长边平行，保留完整鱼头、尾和鳍的外轮廓。不同体型等比缩放，禁止斜摆或拉伸。旋转沿用背包操作，不另存一套横向贴图。
- 同步维护 \`Content/ColdSteelData/items.json\`、\`FishingTypes.h\`、捕获卡片、图标生成器和导入任务。正式资源在 \`/Game/ColdSteelData/Icons/Fishing/\`，使用 UI 纹理组、sRGB 和常驻策略。料理、鱼竿和其他含 fish 字样的非鱼类道具不继承这个占格。
- 现有四项为 \`fish_stream_trout\`、\`fish_lake_trout\`、\`fish_king_trout\`、\`fish_salted_dried\`。旧物品同时有实例宽高、旋转和 Data 快照。迁移先按旧尺寸校验，再写新尺寸并重新排布。优先保留原格，放不下再找空位或转主仓，保留实例 ID、数量和保鲜信息。
- 新鱼种加入时同时核对前缀规则，避免给非鱼类复用 \`fish_\`。需要检查时覆盖背包末格、满包、满仓、访客档和第二次读档，见[联机结算](../../ue5-save-load-replication/references/resident-fishing-authority.md)。
