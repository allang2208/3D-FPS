# AKM 枪身运行时接入

两款枪身的目录、装配、枪匠和物品预览、瞄具及赤脊的数值、单发、红色余辉与火球结算直接落在本次发布的游戏源码里。公开工程仍使用合并的 `FPSGAMECharacter.cpp`。本机拆分后的射击和视图变更已移植到公开宿主相应函数。

本机的两个多人命中宿主在公开基线缺失。下列补丁保存对应文件中本批实际改动。恢复到相容的专用服宿主时，用 UTF-8、LF 版本在独立副本执行 `git apply --check <patch>`，再执行 `git apply <patch>`。逐文件 SHA-256 见 [运行时清单](runtime.json)。文件已与结果散列一致时可直接复用。前像为本机当前源码去掉本批增量的重建版本。

- [命中申报与射击时快照](ColdSteelPlayerHitValidation.cpp.patch)
- [命中结算与穿透已命中目标记录](ColdSteelPlayerHitSettlement.cpp.patch)

本机正式模型、材质与图标由项目制作索引定位。此发布未重新编译公开基线或运行联机测试。
