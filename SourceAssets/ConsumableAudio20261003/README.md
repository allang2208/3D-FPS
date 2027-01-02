# 交互音效 · 吞咽音效

从工程根运行 `python -B SourceAssets/ConsumableAudio20261003/prepare_audio.py Work/HBA-SWALLOW-R01-New`，输出目标必须不存在。原录音默认取工程上级目录的资产/音效，可设置 FPS_SOUND_SOURCE。解码器可用 FPS_FFMPEG 指定，原版为 FFmpeg 7.1。入口逐一比对源录音、PCM 及含原始时间标记的 WAV。独立复建不覆盖制作母带。

正式导入沿用 build_and_import.ps1，统一走 V4.2。只有需要重新导入并获授权时才执行。重新导入先核对正式母带，新回执写入 Work/HBA-SWALLOW-R01 的独立目录。原回执只作历史凭据。旧 M4Infima 工具路径已停用，四个音效保持原采样率与 FORCE_INLINE。本轮未运行 UE、未试听。
