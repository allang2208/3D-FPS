r"""Headless UE 5.8 V3.5-queued SoundWave/Attenuation/Concurrency importer for AKM FireLance Candidate B Impact SFX.

Run strictly via V3.5 queue:
  & "D:\FPS3D\FPSGAME\Tools\Build\Invoke-UEPython.ps1" `
    -ScriptPath "D:\FPS3D\FPSGAME\Tools\Weapons\AKMFireLanceKineticV2_20261225\import_firelance_audio_ue5.py" `
    -Options @('-NullRHI','-NoSplash','-Unattended','-NOP4','-NoCrashDialog')
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(r"D:\FPS3D\FPSGAME")
sys.path.insert(0, str(ROOT / "Tools" / "Build"))
sys.path.insert(0, str(ROOT / "Tools" / "AudioPipeline"))

import ue_python_queue
ue_python_queue.require_ue_ticket(__file__, writes=True)

os.environ["FPSGAME_AUDIO_IMPORT_SPEC"] = str(ROOT / "SourceAssets" / "AKMFireLanceAudio_20261228" / "import_spec.json")
os.environ["FPSGAME_AUDIO_IMPORT_RECEIPT"] = r"F:\FPSGAMEData\ArtProduction\AKMFireLanceAudio_20261228\audio_import_receipt.json"

import import_audio_ue
import_audio_ue.run_import()
