# V9 与 DE-50X · 目标骨架 A

本工程只包含目标端的静态绑定，未装入动作。以项目 R5.2 首帧的接触表面作为新绑定姿势，保留 V9 原有蒙皮组和关节层级。清除了审片用的时间轴网格缓存。原 R5.2 保持独立。

- 在 Blender 选择 RT_V9_DE50X，切换至姿态模式，可编辑左右手臂与手指。视窗默认关闭叠加层，使用视窗上方的叠加层开关查看骨骼。18 个 V9 形态键位于 V9_Surface，默认值为零，未驱动其权重。
- Display、Crown 和 Accent 分开绑定。Magazine_A 与 Magazine_B 分别挂在 root 下，各有独立 visible 属性。校准姿势中第二个道具停在镜头外，两件都允许显示。
- Guides 骨骼集合默认隐藏，仅提供项目姿势的只读参考。Guide_Grip_L、Guide_Grip_R 记录两手与道具主体的对应位置，Guide_Seated 与 Guide_Carry_L 记录项目已有静态道具位置。参考点不自动约束手部。
- Camera_Base 保持项目第一人称镜头的基础位置，Camera_Delta 供单独的镜头运动使用。模型、手部和相机应使用同一时间基准。
- Target.json 中的矩阵为 Blender 工程空间的行序矩阵。SK_V9_DE50X_Target_A.fbx 是无动画的绑定交换文件，不包含摄影机实体、Blender 驱动关系、布景或着色器节点。完整场景以 .blend 为准。

这份工程未导入 UE。
