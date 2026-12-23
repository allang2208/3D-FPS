"""Extract and master 8 authentic 48 kHz 16-bit PCM WAVs from Apex Legends Bocek GMA (2813902415)
for UE 5.8 import into /Game/Weapons/FrontierBow_Apex_20261222/Audio/:
  - S_FrontierApex_Draw        (bow draw + charge-complete cam click)
  - S_FrontierApex_Release     (charged bowstring twang + arrow whoosh)
  - S_FrontierApex_Nock        (crisp arrow nock click onto string)
  - S_FrontierApex_TakeArrow   (compact 0.30s fresh-arrow fetch rustle)
  - S_FrontierApex_EquipFirst  (1.97s first-equip bow unfold + nock click)
  - S_FrontierApex_Equip       (standard bow raise)
  - S_FrontierApex_Inspect     (11.00s trimmed NO-QUIVER bow flip + string pluck + settle)
  - S_FrontierApex_Melee       (bow melee swing whoosh)
"""
from io import BytesIO
from math import gcd
from pathlib import Path
import hashlib, json, struct, subprocess
import numpy as np
from scipy.signal import resample_poly
import soundfile as sf
import imageio_ffmpeg as ff

TOOL_DIR = Path(__file__).resolve().parent
PRJ = TOOL_DIR.parents[1]
WORK = PRJ / "Work" / TOOL_DIR.name
AUDIO_OUT = WORK / "Audio"
AUDIO_OUT.mkdir(parents=True, exist_ok=True)
SRC_AUDIO_DIR = PRJ / "Work/FrontierBow_ApexBocek_20261222/Animation/Audio"

GMA = Path(r"E:\SteamLibrary\steamapps\workshop\content\4000\2813902415\gmpublisher.gma")
FF = ff.get_ffmpeg_exe()
SR = 48000


def read_gma_index(path: Path):
    entries = {}
    with open(path, "rb") as f:
        assert f.read(4) == b"GMAD"
        f.read(1 + 8 + 8)
        for _ in range(4):
            while f.read(1) != b"\x00":
                pass
        f.read(4)
        meta = []
        while True:
            idx = struct.unpack("<I", f.read(4))[0]
            if idx == 0:
                break
            nm = bytearray()
            while (b := f.read(1)) != b"\x00":
                nm.extend(b)
            size, _ = struct.unpack("<QI", f.read(12))
            meta.append((nm.decode("utf-8", "replace").lower(), size))
        off = f.tell()
        for nm, size in meta:
            entries[nm] = (off, size)
            off += size

    def get(rel_sound: str) -> bytes:
        key = ("sound/" + rel_sound.lstrip("/")).lower()
        o, sz = entries[key]
        with open(path, "rb") as f:
            f.seek(o)
            return f.read(sz)

    return get


def decode_48k_stereo(raw: bytes) -> np.ndarray:
    try:
        y, hz = sf.read(BytesIO(raw), dtype="float32", always_2d=True)
        if hz != SR:
            g = gcd(SR, hz)
            y = resample_poly(y, SR // g, hz // g, axis=0)
    except Exception:
        p = subprocess.run(
            [FF, "-loglevel", "error", "-i", "pipe:0", "-f", "f32le", "-ac", "2", "-ar", str(SR), "pipe:1"],
            input=raw, capture_output=True, check=True,
        )
        y = np.frombuffer(p.stdout, dtype=np.float32).reshape(-1, 2).copy()
    if y.shape[1] == 1:
        y = np.repeat(y, 2, axis=1)
    elif y.shape[1] > 2:
        y = y[:, :2]
    return y.astype("float32")


def mix_events(get_fn, events, duration_s=None, peak_target=0.88):
    decoded = [(t, decode_48k_stereo(get_fn(path)) * gain) for t, path, gain in events]
    end_n = max(int(round(t * SR)) + len(w) for t, w in decoded)
    if duration_s is not None:
        end_n = int(round(duration_s * SR))
    buf = np.zeros((max(SR // 10, end_n), 2), dtype="float32")
    for t, w in decoded:
        i0 = int(round(t * SR))
        i1 = min(len(buf), i0 + len(w))
        if i1 > i0:
            buf[i0:i1] += w[: i1 - i0]
    # Gentle 15 ms tail fade-out so clips never click
    fade = min(int(0.015 * SR), len(buf) // 4)
    if fade > 0:
        buf[-fade:] *= np.linspace(1.0, 0.0, fade, dtype="float32")[:, None]
    pk = float(np.abs(buf).max())
    if pk > peak_target:
        buf *= peak_target / pk
    return buf


def main():
    get = read_gma_index(GMA)
    manifest = {}

    specs = {
        "S_FrontierApex_Draw": (
            [
                (0.00,  "weapons/bocek/apex_weapon_bow_draw_v5_01.ogg", 0.92),
                (17/30, "weapons/bocek/apex_weapon_bow_draw_chargecomplete_v5_01.ogg", 0.85),
                (21/30, "weapons/bocek/apex_weapon_bow_draw_complete_v4_2ch_01.ogg", 0.72),
            ],
            1.15,
        ),
        "S_FrontierApex_Release": (
            [
                (0.00, "weapons/bocek/fire_charged_1.ogg", 0.95),
                (0.00, "weapons/bocek/apex_weapon_bow_fire_comp_v5_01.ogg", 0.65),
            ],
            0.85,
        ),
        "S_FrontierApex_Nock": (
            [(0.00, "weapons/bocek/weapons_bow_ads_in_gearfoley_v1_2ch_01.ogg", 0.90)],
            0.42,
        ),
        "S_FrontierApex_TakeArrow": (
            [(0.00, "weapons/bocek/weapons_bow_drawfirst_gearfoley_pt2_v1_2ch_01.ogg", 0.75)],
            0.34,
        ),
        "S_FrontierApex_EquipFirst": (
            [
                (0.00,  "weapons/bocek/weapons_bow_raise_v1_2ch_01.ogg", 0.55),
                (0.00,  "weapons/bocek/weapons_bow_drawfirst_wpnfoley_pt1_v1_2ch_01.ogg", 0.90),
                (0.00,  "weapons/bocek/weapons_bow_drawfirst_gearfoley_pt1_v1_2ch_01.ogg", 0.55),
                (22/30, "weapons/bocek/weapons_bow_drawfirst_wpnfoley_pt3_v1_2ch_01.ogg", 0.95),
                (22/30, "weapons/bocek/weapons_bow_drawfirst_gearfoley_pt3_v1_2ch_01.ogg", 0.55),
            ],
            1.65,
        ),
        "S_FrontierApex_Equip": (
            [(0.00, "weapons/bocek/weapons_bow_raise_v1_2ch_01.ogg", 0.85)],
            0.65,
        ),
        "S_FrontierApex_Melee": (
            [(0.04, "weapons/melee/pilot_mvmt_melee_elbow_1p_2ch_v1_1.ogg", 0.90)],
            0.70,
        ),
    }

    for name, (evs, dur) in specs.items():
        buf = mix_events(get, evs, duration_s=dur)
        out_p = AUDIO_OUT / f"{name}.wav"
        sf.write(str(out_p), buf, SR, subtype="PCM_16")
        manifest[name] = dict(wav=str(out_p), duration=round(len(buf) / SR, 3), sha256=hashlib.sha256(out_p.read_bytes()).hexdigest())
        print(f"AUDIO {name:28s} dur={len(buf)/SR:.2f}s peak={np.abs(buf).max():.2f}")

    # Copy exact verified no-quiver trimmed inspect.wav (11.00s)
    insp_src = SRC_AUDIO_DIR / "inspect.wav"
    assert insp_src.exists(), f"Missing trimmed inspect.wav: {insp_src}"
    buf_i, sr_i = sf.read(str(insp_src), dtype="float32", always_2d=True)
    assert sr_i == SR
    out_i = AUDIO_OUT / "S_FrontierApex_Inspect.wav"
    sf.write(str(out_i), buf_i, SR, subtype="PCM_16")
    manifest["S_FrontierApex_Inspect"] = dict(wav=str(out_i), duration=round(len(buf_i) / SR, 3), sha256=hashlib.sha256(out_i.read_bytes()).hexdigest())
    print(f"AUDIO {'S_FrontierApex_Inspect':28s} dur={len(buf_i)/SR:.2f}s peak={np.abs(buf_i).max():.2f}")

    (WORK / "audio_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf8")
    print(f"AUDIO_PACK_OK count={len(manifest)} -> {AUDIO_OUT}")


if __name__ == "__main__":
    main()
