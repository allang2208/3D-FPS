"""Convert 19 MW2019 c_akimbo_357 mechanical Foley .ogg files into crisp 48 kHz 16-bit mono WAVs for UE import.
(Both DW715 S_DW715_Fire_Recorded and RSh-12 S_RSH12_Fire remain untouched and reused as approved!)"""
from pathlib import Path
import json
import subprocess
import wave
import imageio_ffmpeg

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
SRC_DIR = PROJECT / "Work/DualDW715_MW19_20261220/Audio/Source"
OUT_DIR = PROJECT / "Work/DualRevolversMW19_20261220/Export/Audio"
OUT_DIR.mkdir(parents=True, exist_ok=True)
FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()

# Exact 19 MW19 .357 mechanical & cloth Foley clips -> clean UE asset names S_MW19Revolver_<Key>
BANK = {
    "Raise": "wfoly_pi_cpapa_charge_raise.ogg",
    "Holster": "wfoly_pi_cpapa_charge_reload_fast_grip.ogg",
    "FirstRaiseStart": "wfoly_pi_cpapa_first_raise_start.ogg",
    "FirstRaiseOpen": "wfoly_pi_cpapa_first_raise_cylinderopen_01.ogg",
    "FirstRaiseClose": "wfoly_pi_cpapa_first_raise_cylinderclose_01.ogg",
    "FirstRaiseEnd": "wfoly_pi_cpapa_first_raise_end.ogg",
    "ReloadStart": "wfoly_pi_cpapa_charge_reload_fast_start.ogg",
    "ReloadOpenR": "wfoly_pi_cpapa_charge_reload_cylinderopen_01.ogg",
    "ReloadOpenL": "wfoly_pi_cpapa_charge_reload_fast_cylinderopen_01.ogg",
    "ReloadShake": "wfoly_pi_cpapa_charge_reload_shake.ogg",
    "EjectorR": "wfoly_pi_cpapa_charge_reload_ejectorrod_01.ogg",
    "EjectorL": "wfoly_pi_cpapa_charge_reload_fast_ejectorrod_01.ogg",
    "ShellEject01": "wfoly_pi_cpapa_charge_reload_fast_shelleject_01.ogg",
    "ShellEject02": "wfoly_pi_cpapa_charge_reload_fast_shelleject_02.ogg",
    "Speedloader": "wfoly_pi_cpapa_charge_reload_fast_speedloader_01.ogg",
    "ReloadRaise": "wfoly_pi_cpapa_charge_reload_fast_arm.ogg",
    "CylinderClose": "wfoly_pi_cpapa_charge_reload_fast_cylinderclose_01.ogg",
    "ReloadEnd": "wfoly_pi_cpapa_charge_reload_fast_end.ogg",
    "Inspect01": "wfoly_pi_cpapa_inspect_01.ogg",
    "Inspect02": "wfoly_pi_cpapa_inspect_02.ogg",
    "Inspect03": "wfoly_pi_cpapa_inspect_03.ogg",
    "Inspect04": "wfoly_pi_cpapa_inspect_04.ogg",
}


def main():
    manifest = {}
    for key, src_name in BANK.items():
        src_p = SRC_DIR / src_name
        assert src_p.exists(), f"Missing MW19 .357 audio: {src_p}"
        dst_name = f"S_MW19Revolver_{key}"
        dst_p = OUT_DIR / f"{dst_name}.wav"
        cmd = [
            FFMPEG, "-y", "-v", "error", "-i", str(src_p),
            "-ac", "1", "-ar", "48000", "-sample_fmt", "s16",
            "-af", "highpass=f=35,loudnorm=I=-16:TP=-1.5:LRA=11",
            str(dst_p),
        ]
        subprocess.run(cmd, check=True)
        with wave.open(str(dst_p), "rb") as wf:
            dur = wf.getnframes() / float(wf.getframerate())
        manifest[dst_name] = dict(key=f"MW19Rev_{key}", source=src_name, duration=round(dur, 4))
    (OUT_DIR / "audio_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf8")
    print(f"Prepared {len(manifest)} 48kHz mono MW19 Revolver Foley WAVs -> {OUT_DIR}")


if __name__ == "__main__":
    main()
