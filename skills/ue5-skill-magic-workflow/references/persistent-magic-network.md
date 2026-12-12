# 持续魔法的联机状态与收尾

本页收敛为仓库内发布快照入口：[完整规则与逐条原因](../../_shared/ue5-skill-magic-workflow/references/persistent-magic-network.md)。

- 共用规则在个人维护源修改，获授权发布时更新上述快照；工程专属增补仍写在对应工程文档。原因：同一规则保留两份正文会在后续修订时重新分叉。
- 当前入口已包含仓库内发布快照，换机时按快照清单恢复所需资料。原因：仓库相对链接不依赖个人目录，快照仍需与本次发布版本对应。
- 下列原章节名只保留旧链接定位，不代表额外执行步骤。原因：已存在的章节引用需要继续落到可识别的位置，执行规则仍以维护源为准。

## 一次施法的身份与时间

详见[维护源](../../_shared/ue5-skill-magic-workflow/references/persistent-magic-network.md)中的同名章节。

## 档案、修炼与保存

详见[维护源](../../_shared/ue5-skill-magic-workflow/references/persistent-magic-network.md)中的同名章节。

## 异步资产与远端表现

详见[维护源](../../_shared/ue5-skill-magic-workflow/references/persistent-magic-network.md)中的同名章节。

# 龙息后台准备补充（2026-10-15）

详见[维护源](../../_shared/ue5-skill-magic-workflow/references/persistent-magic-network.md)中的同名章节。

## 陨星异步表现与离场结算（2026-10-15）

详见[维护源](../../_shared/ue5-skill-magic-workflow/references/persistent-magic-network.md)中的同名章节。

## 陨星锁点与死亡结算补充（2026-10-22）

详见[维护源](../../_shared/ue5-skill-magic-workflow/references/persistent-magic-network.md)中的同名章节。

## 连续光束、扩散波与旋转墙（2026-12-13）

- 光束侧壁的法线与正对束轴的视线几乎垂直。只靠点积控制亮度，会使被瞄准者反而看不到光束。用视线在横截面的投影计算亮芯，内壁另设低亮度、近镜衰减和轴向波纹。比较侧视、玩家眼高、轴内三个视角及停火帧。客户端收到首个有效终点后再切换发射，避免上一帧蓄力原点变成假光束。
- 三面旋转墙共用服务器的起始朝向、方向和时钟。按相邻采样间玩家胶囊与墙的相对运动扫掠，按人共享接触冷却。预警、生长、有效伤害、回收的时间边界应显式区分。完整截面的可见碰撞与角色阻挡碰撞取最近点截墙，另检查玩家中心是否受掩护；被挡不扣血、不消耗冷却。贴地裙边、可跨越高度和透明例外按技能定义，不全局改写魔法遮挡。
- 扩散波要明确伤害是在爆点瞬间还是波前到达时结算。后者与视效共用半径曲线，先消费该目标本轮接触，再判断遮挡和伤害，避免离开石柱后补伤。复用另一个技能的视觉组件时，保留原技能自身的爆点偏移和结算规则。
