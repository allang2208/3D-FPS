# 交互音效 · 快速近战挥动音效

从工程根运行 `python -B SourceAssets/QuickCombatSwingAudio20260918/convert_source.py Work/HBA-SWING-R01-New`，输出目标必须不存在。原录音默认取工程上级目录的资产/音效，可设置 FPS_SOUND_SOURCE。解码器可用 FPS_FFMPEG 指定，原版为 FFmpeg 7.1。入口逐一比对源录音、PCM 及含原始时间标记的 WAV。独立复建不覆盖制作母带。

正式导入沿用 run_import.ps1，统一走 V4.2。只有需要重新导入并获授权时才执行。重新导入先核对正式母带，新回执写入 Work/HBA-SWING-R01 的独立目录。原回执只作历史凭据。旧 QuickCombatHitAudio20260918 位置已经失效。现役输入在 QuickCombatSwingAudio20260918，沿用 FX-CORE 的消费者清单，未改武器。本轮未运行 UE、未试听。
