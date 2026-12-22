"""Extract original MW2019 1911 Foley from GMA 3258297368 and mix 48 kHz stereo showcase track with Nightjar 1911 shots."""
from pathlib import Path
import json
import os
import subprocess
import numpy as np
import soundfile as sf
import imageio_ffmpeg as ff
from scipy.signal import butter, sosfilt

from ingest import gma_index, read_member, GMA_MAIN

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
WORK = PROJECT / "Work" / HERE.name
MASTER = WORK / "Master"
AUDIO_SRC = WORK / "Audio" / "Source"
AUDIO_SRC.mkdir(parents=True, exist_ok=True)

N9_AUDIO = Path(os.environ.get("FPS_WEAPON_ART_ROOT", "F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons")) / "NightjarN9_20261217/Game_R1/Export/Audio"
FFMPEG = ff.get_ffmpeg_exe()
SR = 48000
FPS = 60
SAMPLES_PER_FRAME = SR // FPS  # 800 samples @ 48kHz / 60fps
RNG = np.random.default_rng(20261220)


def decode_gma_audio(entries, base, member_path):
    stem = Path(member_path).stem
    wav_path = AUDIO_SRC / f"{stem}.wav"
    if not wav_path.exists():
        raw = read_member(GMA_MAIN, entries, base, member_path)
        tmp = AUDIO_SRC / Path(member_path).name
        tmp.write_bytes(raw)
        cmd = [FFMPEG, "-loglevel", "error", "-y", "-i", str(tmp), "-ar", str(SR), "-ac", "2", "-c:a", "pcm_s24le", str(wav_path)]
        subprocess.run(cmd, check=True)
        tmp.unlink(missing_ok=True)
    x, hz = sf.read(wav_path, dtype="float32", always_2d=True)
    if hz != SR:
        raise ValueError(f"Expected {SR} Hz, got {hz}: {wav_path}")
    return x.astype("d")


def load_n9_wav(name):
    p = N9_AUDIO / f"S_N9_{name}.wav"
    x, hz = sf.read(p, dtype="float32", always_2d=True)
    if hz != SR:
        raise ValueError(p)
    if x.shape[1] == 1:
        x = np.repeat(x, 2, axis=1)
    return x[:, :2].astype("d")


def synth_cloth(hz, span, level):
    n = round(SR * span)
    t = np.arange(n) / n
    s = sosfilt(butter(2, [max(60, hz * 0.18), hz], btype="band", fs=SR, output="sos"), RNG.normal(size=n))
    y = s * (np.sin(np.pi * t) ** 2) * level
    return np.column_stack([y, np.roll(y, 9)])


def synth_shell_clink():
    t = np.arange(int(0.14 * SR)) / SR
    y = np.zeros_like(t)
    for k in range(3):
        y += np.cos(2 * np.pi * (2280 + 940 * k + RNG.uniform(-160, 160)) * t) * np.exp(-t * (26 + k * 9)) * 0.011
    y[:70] *= np.linspace(0, 1, 70)
    return np.column_stack([y, y])


def build_audio():
    src = json.loads((WORK / "source.json").read_text(encoding="utf8"))
    tl = json.loads((MASTER / "Timeline.json").read_text(encoding="utf8"))
    _, entries, base = gma_index(GMA_MAIN)

    n_frames = tl["frames"]
    mix = np.zeros((n_frames * SAMPLES_PER_FRAME, 2), dtype="d")
    ledger = []

    def add_wave(frame_f, wave, gain=1.0, pan=0.0):
        start = round(frame_f * SAMPLES_PER_FRAME)
        n = min(len(mix) - max(0, start), len(wave))
        if n < 1:
            return
        w = wave.copy() * gain
        mono = w.mean(axis=1, keepdims=True)
        w = 0.45 * w + 0.55 * mono
        w *= np.array([1.0 - pan, 1.0 + pan])
        src_off = max(0, -start)
        dst_off = max(0, start)
        cnt = min(len(mix) - dst_off, len(w) - src_off)
        if cnt > 0:
            mix[dst_off : dst_off + cnt] += w[src_off : src_off + cnt]

    # Map showcase mark keys to ARC9 Lua anim keys
    lua_key_map = {
        "draw_first": "ready",
        "draw": "draw",
        "holster": "holster",
        "reload": "reload",
        "reload_empty": "reload_empty",
        "reload_fast": "reload_fast",
        "reload_fast_empty": "reload_fast_empty",
        "inspect": "inspect",
    }

    # Pre-cache decoded GMA wavs
    cache = {}
    def get_gma_wav(mpath):
        if mpath not in cache:
            cache[mpath] = decode_gma_audio(entries, base, mpath)
        return cache[mpath]

    # 1. Original MW2019 GMA EventTable Foley for every chapter
    for mark in tl["marks"]:
        key = mark["key"]
        f0 = mark["start"]
        lkey = lua_key_map.get(key)
        if lkey and lkey in src["lua_anims"]:
            evts = src["lua_anims"][lkey]["events"]
            # Alternate slight stereo pan for paired reload cues (right hand acts ~3-4 frames before left hand)
            for idx_e, ev in enumerate(evts):
                mpath = ev["file"]
                t_sec = ev["time"]
                f_at = f0 + t_sec * FPS
                pan = 0.0
                if key.startswith("reload"):
                    pan = 0.24 if (idx_e % 2 == 0) else -0.24
                elif key == "inspect":
                    pan = [0.0, 0.18, -0.18, 0.0][idx_e % 4]
                w = get_gma_wav(mpath)
                # Boost weak foley cleanly (strictly below clip, matching ue5-gmod-workflow)
                peak = float(np.abs(w).max())
                norm_gain = min(2.2, 0.65 / max(peak, 1e-4)) if peak < 0.35 else 1.0
                gain = 0.88 * norm_gain
                add_wave(f_at, w, gain=gain, pan=pan)
                ledger.append(dict(source="gma_3258297368", clip=key, frame=round(f_at, 2), time_s=round(f_at / FPS, 4), file=mpath, pan=pan, gain=round(gain, 3)))

        # 2. Supplementary footsteps / sprint cloth / melee whoosh for locomotion & melee (no Lua events in source)
        dur_f = mark["end"] - mark["start"]
        if key in ("walk", "move", "sprint_loop", "super_sprint_loop"):
            step_gap = 26 if key == "walk" else (20 if key == "move" else (16 if key == "sprint_loop" else 14))
            pan_s = 0.14
            for off_f in range(4, dur_f - 4, step_gap):
                lvl = 0.26 if key == "walk" else (0.34 if key == "move" else 0.44)
                add_wave(f0 + off_f, synth_cloth(160, 0.13, lvl), gain=1.0, pan=pan_s * 0.5)
                add_wave(f0 + off_f - 2, synth_cloth(1550, 0.24, 0.055), gain=1.0, pan=pan_s)
                pan_s = -pan_s
            ledger.append(dict(source="preview_supplement", clip=key, frame=f0, kind="footstep_cloth"))
        elif key in ("melee", "melee2", "melee3"):
            pan_m = 0.22 if key == "melee" else (0.0 if key == "melee2" else -0.22)
            add_wave(f0 + 4, synth_cloth(760, 0.28, 0.30), gain=1.0, pan=pan_m)
            add_wave(f0 + 11, synth_cloth(195, 0.075, 1.15), gain=1.0, pan=pan_m * 0.5)
            add_wave(f0 + 22, synth_cloth(1180, 0.36, 0.11), gain=1.0, pan=-pan_m * 0.5)
            ledger.append(dict(source="preview_supplement", clip=key, frame=f0, kind="melee_whoosh_impact"))

    # 3. Shots: Project Nightjar 1911 48 kHz Fire / FireLast + delayed brass shell clink
    w_fire = load_n9_wav("Fire")
    w_last = load_n9_wav("FireLast")
    for sh in tl["shots"]:
        sf_f = sh["frame"]
        pan = 0.26 if sh["side"] == "r" else -0.26
        add_wave(sf_f, w_last if sh["last"] else w_fire, gain=0.72, pan=pan)
        add_wave(sf_f + 29, synth_shell_clink(), gain=1.0, pan=pan * 0.85)
        ledger.append(dict(source="project_nightjar_n9", clip="fire_combo", frame=sf_f, side=sh["side"], last=sh["last"], file="S_N9_FireLast.wav" if sh["last"] else "S_N9_Fire.wav", pan=pan))

    # Gentle soft limiter & edge fade
    mix = np.tanh(mix * 1.18) * 0.94
    mix[:320] *= np.linspace(0.0, 1.0, 320)[:, None]
    mix[-1600:] *= np.linspace(1.0, 0.0, 1600)[:, None]

    out_wav = MASTER / "Showcase" / "Sound.wav"
    sf.write(out_wav, mix.astype("float32"), SR, subtype="PCM_24")
    (MASTER / "SoundEvents.json").write_text(json.dumps(ledger, indent=2, ensure_ascii=False), encoding="utf8")
    print(f"Mixed 48kHz stereo audio: {out_wav} ({len(mix)/SR:.2f}s), peak={np.abs(mix).max():.3f}, events={len(ledger)}")


if __name__ == "__main__":
    build_audio()
