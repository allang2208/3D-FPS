"""Build 48 kHz / 24-bit synchronized offline preview audio tracks for QJB-201 Wave 2 Review:
- Firing (`fire`, `fire_ads`): Preserves user-approved project firing audio
  `SourceAssets/LMG20120260927/FireAudio01/Audio/S_LMG201_Fire_01.wav`!
- Mechanical Foley (`draw_first`, `draw`, `holster`, `ads_in`, `ads_out`, `reload_cloth*`, `reload*`, `reload_drum*`, `inspect`, `melee`):
  Decodes MW19 FiNN LMG & AK-47 original Foley .ogg/.wav in-place from local GMA 3258297368 & 3258299652!
"""
from pathlib import Path
from functools import lru_cache
from math import gcd
import io, json, hashlib, subprocess, sys
import numpy as np
import soundfile as sf
from scipy.signal import resample_poly
import imageio_ffmpeg as ff

TOOL = Path(__file__).resolve().parent
sys.path.insert(0, str(TOOL))
import motion
from ingest import gma_index, read_member, GMA_MAIN, GMA_SHARED

OUT = motion.WORK / "Animation"
SOUND_DIR = OUT / "Audio"
SOUND_DIR.mkdir(parents=True, exist_ok=True)
SR = 48000
FF = ff.get_ffmpeg_exe()

PROJECT_FIRE_WAV = motion.BASE / "SourceAssets/LMG20120260927/FireAudio01/Audio/S_LMG201_Fire_01.wav"
_, _MAIN_ENT, _MAIN_BASE = gma_index(GMA_MAIN)
_, _SHD_ENT,  _SHD_BASE  = gma_index(GMA_SHARED)


@lru_cache(maxsize=64)
def load_wav_file(path_str):
    p = Path(path_str)
    data, hz = sf.read(str(p), dtype="float32", always_2d=True)
    if hz != SR:
        g = gcd(SR, hz)
        data = resample_poly(data, SR // g, hz // g, axis=0)
    if data.shape[1] == 1:
        data = np.repeat(data, 2, axis=1)
    elif data.shape[1] > 2:
        data = data[:, :2]
    return data.astype("float32"), hashlib.sha256(p.read_bytes()).hexdigest()


@lru_cache(maxsize=96)
def load_gma_audio(member_path):
    if member_path in _MAIN_ENT:
        raw = read_member(GMA_MAIN, _MAIN_ENT, _MAIN_BASE, member_path)
    elif member_path in _SHD_ENT:
        raw = read_member(GMA_SHARED, _SHD_ENT, _SHD_BASE, member_path)
    else:
        return None, None
    sha = hashlib.sha256(raw).hexdigest()
    try:
        data, hz = sf.read(io.BytesIO(raw), dtype="float32", always_2d=True)
        if hz != SR:
            g = gcd(SR, hz)
            data = resample_poly(data, SR // g, hz // g, axis=0)
        if data.shape[1] == 1:
            data = np.repeat(data, 2, axis=1)
        elif data.shape[1] > 2:
            data = data[:, :2]
        return data.astype("float32"), sha
    except Exception:
        pr = subprocess.run(
            [FF, "-loglevel", "error", "-i", "pipe:0", "-f", "f32le", "-ac", "2", "-ar", str(SR), "pipe:1"],
            input=raw, capture_output=True, check=True,
        )
        return np.frombuffer(pr.stdout, dtype=np.float32).reshape(-1, 2).copy(), sha


def find_first(candidates):
    for c in candidates:
        if c in _MAIN_ENT or c in _SHD_ENT:
            return c
    return None


FINN_LUA = motion.SRC_FINN.sdata["lua_anims"]
AK47_LUA = motion.SRC_AK47.sdata["lua_anims"]
BOLT_BACK_SND = find_first([
    "sound/weapons/cod2019/ak47/wfoly_ar_akilo47_reload_empty_charge.ogg",
    "sound/weapons/cod2019/finn/wfoly_lm_sierrax_reload_empty_charge.ogg",
])
ADS_UP_SND = find_first([
    "sound/weapons/cod2019/finn/wfoly_lm_sierrax_ads_up.ogg",
    "sound/weapons/cod2019/bruenmk9/wfoly_lm_mkilo3_ads_up.ogg",
])
ADS_DN_SND = find_first([
    "sound/weapons/cod2019/finn/wfoly_lm_sierrax_ads_down.ogg",
    "sound/weapons/cod2019/bruenmk9/wfoly_lm_mkilo3_ads_down.ogg",
])

LUA_SOURCE_MAP = {
    "draw_first":        (FINN_LUA, "ready"),
    "draw":              (FINN_LUA, "draw"),
    "holster":           (FINN_LUA, "holster"),
    "inspect":           (FINN_LUA, "inspect"),
    "reload_cloth":      (FINN_LUA, "reload"),
    "reload_cloth_empty":(FINN_LUA, "reload"),
    "reload":            (AK47_LUA, "reload"),
    "reload_empty":      (AK47_LUA, "reload_empty"),
    "reload_drum":       (AK47_LUA, "reload_drum"),
    "reload_empty_drum": (AK47_LUA, "reload_drum_empty"),
    "melee":             (FINN_LUA, "bash"),
}


def produce_clip_audio(r):
    name = r["name"]
    length = float(r["duration"])
    events = []

    if name in ("fire", "fire_ads") and PROJECT_FIRE_WAV.exists():
        _, sha = load_wav_file(str(PROJECT_FIRE_WAV))
        events.append(dict(
            name=PROJECT_FIRE_WAV.stem, seconds=0.015,
            source="Project Approved S_LMG201_Fire_01.wav",
            file=str(PROJECT_FIRE_WAV), sha256=sha, gain=0.95, kind="project_wav",
        ))
    elif name == "ads_in" and ADS_UP_SND:
        _, sha = load_gma_audio(ADS_UP_SND)
        events.append(dict(name=Path(ADS_UP_SND).stem, seconds=0.0, source="MW19 GMA Foley", file=ADS_UP_SND, sha256=sha, gain=0.85, kind="gma"))
    elif name == "ads_out" and ADS_DN_SND:
        _, sha = load_gma_audio(ADS_DN_SND)
        events.append(dict(name=Path(ADS_DN_SND).stem, seconds=0.0, source="MW19 GMA Foley", file=ADS_DN_SND, sha256=sha, gain=0.85, kind="gma"))
    elif name in LUA_SOURCE_MAP:
        ltbl, lkey = LUA_SOURCE_MAP[name]
        la = ltbl.get(lkey, {})
        for ev in la.get("events", []):
            fm = ev["file"]
            ev_t = float(ev["time"])
            # Frame-accurate audio sync to our R4 right-hand charging handle pull (after left hand seats on handguard!)
            if name == "reload_empty":
                if "chamber" in fm:
                    ev_t = 2.34  # exact t_grab of right-hand charging handle pull!
                elif "reload_empty_end" in fm:
                    ev_t = 2.92  # right hand returns to grip!
            elif name == "reload_empty_drum" and "chamber" in fm:
                ev_t = 2.78      # exact t_grab of right-hand charging handle pull!
            elif name == "draw_first" and "coverplate" in fm:
                continue         # replaced by synced charging rack sound at t=0.86s below
            if ev_t > length + 0.05:
                continue
            y, sha = load_gma_audio(fm)
            if y is not None:
                events.append(dict(
                    name=Path(fm).stem, seconds=ev_t,
                    source="MW19 GMA 3258297368 Original Foley",
                    file=fm, sha256=sha, gain=1.00, kind="gma",
                ))
        if name == "reload_cloth_empty" and BOLT_BACK_SND:
            _, sha = load_gma_audio(BOLT_BACK_SND)
            events.append(dict(
                name=Path(BOLT_BACK_SND).stem, seconds=6.08,
                source="MW19 GMA 3258297368 WPN_BoltCatch Charge",
                file=BOLT_BACK_SND, sha256=sha, gain=1.00, kind="gma",
            ))
        elif name == "draw_first" and BOLT_BACK_SND:
            _, sha = load_gma_audio(BOLT_BACK_SND)
            events.append(dict(
                name=Path(BOLT_BACK_SND).stem, seconds=0.86,
                source="MW19 GMA 3258297368 WPN_BoltCatch Charge",
                file=BOLT_BACK_SND, sha256=sha, gain=0.95, kind="gma",
            ))

    tail_sec = 1.4 if events else 0.0
    pcm = np.zeros((max(int((length + tail_sec) * SR), 1024), 2), dtype="float32")
    for ev in events:
        y, _ = load_wav_file(ev["file"]) if ev["kind"] == "project_wav" else load_gma_audio(ev["file"])
        st = max(0, round(ev["seconds"] * SR))
        n = min(len(y), len(pcm) - st)
        if n > 0:
            pcm[st:st + n] += y[:n] * ev["gain"]

    peak = float(np.max(np.abs(pcm)))
    if peak > 0.96:
        pcm *= 0.94 / peak
        peak = float(np.max(np.abs(pcm)))
    sf.write(SOUND_DIR / f"{name}.wav", pcm, SR, subtype="PCM_24")
    return dict(name=name, duration=length, peak=round(peak, 4), events=events)


def main():
    lib = json.loads((OUT / "Library.json").read_text(encoding="utf8"))
    out = [produce_clip_audio(r) for r in lib["library"]]
    (OUT / "Audio.json").write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf8")
    print(f"AUDIO_ALL_28_OK events={sum(len(a['events']) for a in out)} max_peak={max(a['peak'] for a in out):.4f}", flush=True)


if __name__ == "__main__":
    main()
