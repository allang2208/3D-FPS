# 溺亡修女 R10 · 圣泉连矢

[统一制作入口](../README.md) · [最终版本和恢复输入](../../../SourceAssets/DrownedNun/Final_R16.md)

本目录保留制作算法。最终角色、动作和水形输入见上述成品索引。如果需要逐段重演，先按归档清单恢复相应上游母版到独立制作批次。

## 动作源

- [salvo.py](salvo.py) 复用 R9 的双手、脚步、衣料及杯面计算，给第四招单独指定姿势、后坐与回稳曲线。60 Hz 源帧从 0 计数。Blender 帧号加 1。ReleaseEvents.json 记录三个独立释放事件、盆口偏移和审片轨迹，发射帧与弹体命中时间分离。
- [liquid.py](liquid.py) 生成尖端、内核、螺旋水膜、尾丝和喷溅。尖端朝 Blender −Y，局部原点是弹尖。前两发弹长 1.72 米，末发 1.96 米。飞行时以释放帧的姿态取样，每发脱手后不再跟随石盆。
- [player.py](player.py) 在 R9 的独立副本中新增 A_DrownedNun_Volley，旧动作及其水效留在原有集合中。 [fountain.py](fountain.py) 在第 08 集合写入第四招的 60 Hz 绝对形态键，DN_Water 切换显示。形态键随母版保存。
- [export.py](export.py) 输出角色、动画和可复用的独立水弹。 [carrier.py](carrier.py) 将三条轻量位移、旋转、缩放轨迹和共享水弹网格合入十动作 GLB，保留发射事件。其余动作将水弹隐藏。GLB 未加入逐滴形变和池面特效。
- [theatre.py](theatre.py) 使用同一模型和动作渲染两台相机。 [film.py](film.py) 编码原速视频和 GIF，近景 GIF 半速。 [review.py](review.py) 将释放事件写入本地审片页。程序采用本地相对文件，HTML 与 MP4、GIF 放在同一目录即可。
