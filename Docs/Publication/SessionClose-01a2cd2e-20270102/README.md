# 增量集成说明

本目录的差分只覆盖本次修改。远端基线尚无匹配的父版本，不能直接把本地整份文件覆盖到主分支。实际资产与专用工具的入口见[制作收尾记录](../../Production/SessionClose-01a2cd2e-20270102/README.md)。

| 差分 | 适用范围 |
| --- | --- |
| [地牢特效](Integration/leaf-vault-vfx.patch) | 已有落叶堆和藏宝库实现的事件节点，迁移两个表现入口。 |
| [宝库放行](Integration/vault-authority.patch) | 已合入前述特效及后续事件更新的节点 cpp 和头文件。两份文件需要一起合入。 |
| [手臂编译修复](Integration/arm-c2662.patch) | 已有 SurfaceHasVisibleSection 的手臂组件。只调整参数的 const 限定。 |
| [旧制作入口](Integration/authoring.patch) | 上游缺失原工程或已有不同修订的制作脚本。按路径单独取用。 |

1. 先读[源码版本](Integration/versions.json)或[制作入口版本](Integration/authoring.json)。用相应的修改前 SHA-256 核对指定版本。带 LF 字段的散列以统一换行后的字节计算。已处于修改后版本的文件跳过。
2. 在对应的集成分支将补丁按路径筛选，先运行 `git apply --check`。宝库和旧地牢特效对应不同时间的基线，中间有其他开发增量，不能连续盲套。父版本缺失或冲突时仅按实际逻辑移植，不覆盖其他分支。
3. 应用后核对变更范围与目标版本。正式接入遵守项目编译队列。是否联机、画面验收或打包由用户另行决定。
