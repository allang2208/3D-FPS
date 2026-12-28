# 终稿附件与重建输入

保留 FBX 目录的 HX10、RD01 和 Ferro 扩容匣，Saddle.blend 与专用贴图。adapter.py、finish.py 供底座加工。import_optics.py、sections.py、import_magazine.py、flags.py 在正式 UE 队列内负责导入、分段和材质设置。

DE50_Ferro_MKIV.blend 是带让位形态的减面输入，DE50_Ferro_Fit.blend 是装配检查基准。Fit 的来源依赖包含 Model_R5/Work/Final/Jacket.blend 和 Holographic_20261223/Model_R2/HX10_Master.blend。保留姿势数据和六份附件几何数组供 Game_R9 读取。绑定时保留拆分 UV 的原厂手臂面，主匣和备用匣维持独立骨骼。当前骨骼 FBX 在 Game_R6/F/FBX_Published。
