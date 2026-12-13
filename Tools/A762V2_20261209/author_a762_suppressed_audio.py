"""Extract, polish, and master 4 studio-grade 48kHz/24-bit stereo single-shot suppressed
fire variants (S_A762_Suppressed_01..04.wav) from the user-provided suppressed burst clip.

Preserves:
  - Raw source MP3 -> D:/FPS3D/FPSGAME/SourceAssets/A762SuppressedAudio20261209/Raw/
  - Pre-replacement UE uasset backups -> F:/FPSGAMEData/ArtProduction/A762SuppressedAudio20261209/Before/
  - 48kHz 24-bit Stereo WAV masters -> D:/FPS3D/FPSGAME/SourceAssets/A762SuppressedAudio20261209/Masters/
  - Waveform/spectrum QA image & audition reel -> F:/FPSGAMEData/ArtReviews/A762V2_20261209/
"""
from pathlib import Path
import hashlib
import json
import math
import shutil
import subprocess
import imageio_ffmpeg
import numpy as np
import soundfile as sf
from scipy.signal import butter, sosfilt, sosfiltfilt, lfilter
from PIL import Image, ImageDraw

PROJECT = Path(r"D:\FPS3D\FPSGAME")
RAW_UPLOAD = Path(r"C:\Users\allan\.gemini\antigravity\brain\916c63e0-ff5d-437b-8118-2cf055618ac5\.user_uploaded\uploaded_media_1796819971570.mp3")

SRC_ROOT = PROJECT / "SourceAssets/A762SuppressedAudio20261209"
RAW_DIR = SRC_ROOT / "Raw"
MASTER_DIR = SRC_ROOT / "Masters"
PROD_DIR = Path(r"F:\FPSGAMEData\ArtProduction\A762SuppressedAudio20261209")
BEFORE_DIR = PROD_DIR / "Before"
REV_DIR = Path(r"F:\FPSGAMEData\ArtReviews\A762V2_20261209")

for d in (RAW_DIR, MASTER_DIR, BEFORE_DIR, REV_DIR):
    d.mkdir(parents=True, exist_ok=True)

RATE = 48000
REVISION = "A762SuppressedV2_20261209"
TARGET_DUR_SEC = 0.340
TARGET_N = int(round(TARGET_DUR_SEC * RATE))
DEST_UE_DIR = "/Game/Weapons/RifleSuppressedAudio20261015/A762"
NORMAL_REF_UE = "/Game/Weapons/AKM/VideoAudio20260921/S_AKM_Fire"


def sha256_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def rms(x: np.ndarray) -> float:
    return float(np.sqrt(np.mean(x * x)) + 1e-15)


def db(v: float) -> float:
    return float(20.0 * math.log10(max(v, 1e-12)))


def k_weight(x: np.ndarray) -> np.ndarray:
    shelf = lfilter([1.53512485958697, -2.69169618940638, 1.19839281085285],
                    [1.0, -1.69065929318241, 0.73248077421585], x, axis=0)
    return lfilter([1.0, -2.0, 1.0], [1.0, -1.99004745483398, 0.99007225036621], shelf, axis=0)


def rbj_peaking(x: np.ndarray, freq: float, q: float, gain_db: float) -> np.ndarray:
    """RBJ audio EQ peaking filter (applied zero-phase at half gain per pass for zero transient smear)."""
    if abs(gain_db) < 1e-4:
        return x
    # Split gain in half and apply forward-backward (zero-phase -> exact gain_db with zero phase distortion!)
    A = 10.0 ** ((gain_db * 0.5) / 40.0)
    w0 = 2.0 * math.pi * freq / RATE
    alpha = math.sin(w0) / (2.0 * q)
    cw = math.cos(w0)
    b0 = 1.0 + alpha * A
    b1 = -2.0 * cw
    b2 = 1.0 - alpha * A
    a0 = 1.0 + alpha / A
    a1 = -2.0 * cw
    a2 = 1.0 - alpha / A
    sos = np.array([[b0 / a0, b1 / a0, b2 / a0, 1.0, a1 / a0, a2 / a0]], dtype=np.float64)
    return sosfiltfilt(sos, x, axis=0)


def backup_existing_uassets():
    content_dir = PROJECT / "Content/Weapons/RifleSuppressedAudio20261015/A762"
    manifest = {"revision": REVISION, "backed_up": []}
    for i in range(1, 5):
        uasset = content_dir / f"S_A762_Suppressed_{i:02d}.uasset"
        if uasset.exists():
            dst = BEFORE_DIR / uasset.name
            if not dst.exists():
                shutil.copy2(uasset, dst)
            manifest["backed_up"].append({
                "original": str(uasset),
                "backup": str(dst),
                "bytes": dst.stat().st_size,
                "sha256": sha256_file(dst),
            })
    (BEFORE_DIR / "backup_manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    return manifest


def find_exact_onset(mono: np.ndarray, approx_peak_s: float) -> int:
    """Locate the exact suppressed crack onset using short-time RMS jump (immune to -28dB prior-shot burst tail!)."""
    pk_i = int(approx_peak_s * RATE)
    lo = max(0, pk_i - int(0.022 * RATE))
    hi = min(len(mono), pk_i + int(0.010 * RATE))
    seg = mono[lo:hi]
    # 1.5 ms RMS envelope cleanly ignores -28 dB burst floor and locks onto the sharp crack transient!
    w = max(16, int(0.0015 * RATE))
    env = np.sqrt(np.convolve(seg * seg, np.ones(w) / w, mode="same"))
    env_pk = float(np.max(env))
    # First crossing above 26% of local RMS peak (~ -11.7 dB rel to peak, well above -28 dB prior tail)
    hits = np.flatnonzero(env > env_pk * 0.26)
    first = lo + int(hits[0]) if len(hits) > 0 else lo
    # Back up 2.8 ms to preserve the full natural leading edge of the suppressed transient
    return max(0, first - int(0.0028 * RATE))


def phase_aligned_splice(head: np.ndarray, tail: np.ndarray, splice_ms: float = 55.0, xfade_ms: float = 14.0) -> np.ndarray:
    """Equal-power raised-cosine crossfade of clean shot head into Shot #30 bolt-return + natural tail,
    with sub-millisecond phase alignment via mono cross-correlation."""
    s0 = int(round(splice_ms * RATE / 1000.0))
    xf = int(round(xfade_ms * RATE / 1000.0))
    # Search +-1.5 ms lag for best waveform phase continuity
    max_lag = int(round(0.0015 * RATE))
    hm = 0.5 * (head[s0:s0 + xf, 0] + head[s0:s0 + xf, 1])
    best_lag, best_corr = 0, -1e9
    for lag in range(-max_lag, max_lag + 1):
        ts = s0 + lag
        if ts < 0 or ts + xf > len(tail):
            continue
        tm = 0.5 * (tail[ts:ts + xf, 0] + tail[ts:ts + xf, 1])
        c = float(np.dot(hm, tm)) / (np.linalg.norm(hm) * np.linalg.norm(tm) + 1e-12)
        if c > best_corr:
            best_corr = c
            best_lag = lag

    out = np.zeros((TARGET_N, 2), dtype=np.float64)
    out[:s0] = head[:s0]
    # Equal-power cosine crossfade weights
    w = 0.5 * (1.0 - np.cos(np.linspace(0.0, math.pi, xf)))[:, None]
    w_head = np.sqrt(1.0 - w)
    w_tail = np.sqrt(w)
    ts0 = s0 + best_lag
    out[s0:s0 + xf] = head[s0:s0 + xf] * w_head + tail[ts0:ts0 + xf] * w_tail

    rem = TARGET_N - (s0 + xf)
    tail_rem = tail[ts0 + xf:]
    copy_n = min(rem, len(tail_rem))
    out[s0 + xf:s0 + xf + copy_n] = tail_rem[:copy_n]
    return out


def polish_and_master(seg: np.ndarray, variant_cfg: dict, target_rms100_db: float = -10.60, peak_cap_db: float = -1.30):
    y = seg.copy()
    # 1) Remove DC offset + clean 35 Hz high-pass (zero-phase -> crisp transient phase preserved!)
    y -= np.mean(y, axis=0, keepdims=True)
    y = sosfiltfilt(butter(2, 35.0, fs=RATE, btype="highpass", output="sos"), y, axis=0)

    # 2) Clean micro-onset ramp (eliminates any prior-shot bleed at t=0 without dulling attack!)
    ramp_n = int(round(variant_cfg["onset_ramp_ms"] * RATE / 1000.0))
    if ramp_n > 4:
        r_curve = 0.5 * (1.0 - np.cos(np.linspace(0.0, math.pi, ramp_n)))[:, None]
        y[:ramp_n] *= r_curve

    # 3) M/S Low-End Tightener (<150 Hz): dead-center 1P chest punch & ZERO mono-spatialization bass loss!
    low_sos = butter(2, 150.0, fs=RATE, btype="lowpass", output="sos")
    low = sosfiltfilt(low_sos, y, axis=0)
    high = y - low
    mid_low = 0.5 * (low[:, 0] + low[:, 1])
    side_low = 0.5 * (low[:, 0] - low[:, 1])
    # Attenuate low-end side by -12 dB (0.25x) so <150Hz stays rock-solid center in stereo AND mono!
    low_tight = np.stack([mid_low + 0.25 * side_low, mid_low - 0.25 * side_low], axis=1)
    y = low_tight + high

    # 4) Surgical AAA 7.62x39 Suppressed EQ (zero-phase RBJ peaking + 15.2kHz MP3 brickwall cleanup)
    y = rbj_peaking(y, 95.0,  1.10, variant_cfg["low_punch_db"])      # Tactile 7.62x39 suppressed chest thump
    y = rbj_peaking(y, 380.0, 1.40, -1.80)                            # Clear full-auto boxy mud
    y = rbj_peaking(y, 4200.0, 1.20, variant_cfg["presence_db"])      # Crisp mechanical/baffle bite
    y = rbj_peaking(y, 9500.0, 1.00, variant_cfg["air_db"])           # Recover 128kbps MP3 top air
    y = sosfiltfilt(butter(2, 15200.0, fs=RATE, btype="lowpass", output="sos"), y, axis=0)

    # 5) Smooth natural tail decay contour (keeps 0..105ms attack+bolt-return 100% intact, gently shapes 105..340ms!)
    t = np.arange(len(y), dtype=np.float64) / RATE
    tail_tau = variant_cfg["tail_tau"]
    tail_env = np.where(t <= 0.105, 1.0, np.exp(-(t - 0.105) / tail_tau))
    # Smooth 45ms cosine fade-out at end -> silky silence at -inf, zero MP3 abrupt cutoff!
    fade_n = int(round(0.045 * RATE))
    fade_curve = 0.5 * (1.0 + np.cos(np.linspace(0.0, math.pi, fade_n)))
    tail_env[-fade_n:] *= fade_curve
    y *= tail_env[:, None]

    # 6) Precision loudness matching on active 100ms onset window + transparent tanh soft peak ceiling!
    w100 = int(round(0.100 * RATE))
    target_rms_lin = 10.0 ** (target_rms100_db / 20.0)
    cap = 10.0 ** (peak_cap_db / 20.0)

    def apply_drive(g: float) -> np.ndarray:
        z = y * g
        pk = np.max(np.abs(z), axis=1, keepdims=True)
        return z * (cap * np.tanh(pk / cap) / np.maximum(pk, 1e-15))

    lo, hi = 0.05, 4.0
    while rms(apply_drive(hi)[:w100]) < target_rms_lin and hi < 16.0:
        hi *= 2.0
    for _ in range(48):
        mid = 0.5 * (lo + hi)
        if rms(apply_drive(mid)[:w100]) < target_rms_lin:
            lo = mid
        else:
            hi = mid
    y_out = apply_drive(hi)

    # Safety 0.8ms micro fade-in/out so endpoints are strictly 0.000000 (zero click guaranteed!)
    y_out[:24] *= np.linspace(0.0, 1.0, 24)[:, None]
    y_out[-64:] *= np.linspace(1.0, 0.0, 64)[:, None]

    # Compute full QA telemetry
    mono_out = 0.5 * (y_out[:, 0] + y_out[:, 1])
    low_chk = sosfiltfilt(low_sos, y_out, axis=0)
    low_corr = float(np.corrcoef(low_chk[:, 0], low_chk[:, 1])[0, 1])
    low_loss_db = db(rms(0.5 * (low_chk[:, 0] + low_chk[:, 1]))) - 0.5 * (db(rms(low_chk[:, 0])) + db(rms(low_chk[:, 1])))
    metrics = {
        "duration_s": round(len(y_out) / RATE, 4),
        "peak_dbfs": round(db(float(np.max(np.abs(y_out)))), 2),
        "rms_all_dbfs": round(db(rms(y_out)), 2),
        "rms_100ms_dbfs": round(db(rms(y_out[:w100])), 2),
        "k_weighted_100ms_dbfs": round(db(rms(k_weight(y_out[:w100]))), 2),
        "peak_latency_ms": round(int(np.argmax(np.abs(mono_out))) * 1000.0 / RATE, 2),
        "low_lr_corr": round(low_corr, 3),
        "low_mono_loss_db": round(low_loss_db, 2),
        "tail_end_20ms_dbfs": round(db(rms(y_out[-int(0.020 * RATE):])), 1),
        "master_drive": round(hi, 3),
    }
    return y_out, metrics


def render_qa_waveforms(variants: list, out_png: Path):
    """Render clean visual waveform + 100ms onset zoom sheet for all 4 authored variants."""
    W, H = 1400, 760
    im = Image.new("RGB", (W, H), (22, 24, 29))
    dr = ImageDraw.Draw(im)
    row_h = H // 4
    colors = [(92, 224, 180), (105, 195, 255), (255, 198, 98), (225, 145, 255)]
    for idx, (name, y, m) in enumerate(variants):
        y0 = idx * row_h
        mid_y = y0 + row_h // 2
        dr.rectangle([0, y0, W, y0 + row_h - 1], outline=(48, 52, 62))
        dr.line([(20, mid_y), (W - 20, mid_y)], fill=(55, 60, 72), width=1)
        # Left 920px = full 340ms waveform; Right 420px = first 85ms zoomed attack + bolt-return!
        mono = 0.5 * (y[:, 0] + y[:, 1])
        col = colors[idx]
        # Full waveform
        x_start, x_w = 24, 900
        for px in range(x_w):
            i0 = int(px * len(mono) / x_w)
            i1 = max(i0 + 1, int((px + 1) * len(mono) / x_w))
            seg = mono[i0:i1]
            mn, mx = float(np.min(seg)), float(np.max(seg))
            ya = int(mid_y - mx * (row_h * 0.42))
            yb = int(mid_y - mn * (row_h * 0.42))
            dr.line([(x_start + px, ya), (x_start + px, yb)], fill=col, width=1)
        # Mark 100ms & bolt click (~68ms)
        for ms, lbl in ((68, "bolt"), (100, "100ms")):
            mx_px = x_start + int((ms / (TARGET_DUR_SEC * 1000.0)) * x_w)
            dr.line([(mx_px, y0 + 24), (mx_px, y0 + row_h - 10)], fill=(90, 96, 110), width=1)
        # Right zoom (0..90ms)
        z_start, z_w = 955, 420
        n90 = int(0.090 * RATE)
        dr.rectangle([z_start - 2, y0 + 22, z_start + z_w + 2, y0 + row_h - 8], outline=(62, 68, 82))
        for px in range(z_w):
            i0 = int(px * n90 / z_w)
            i1 = max(i0 + 1, int((px + 1) * n90 / z_w))
            seg = mono[i0:i1]
            mn, mx = float(np.min(seg)), float(np.max(seg))
            ya = int(mid_y - mx * (row_h * 0.40))
            yb = int(mid_y - mn * (row_h * 0.40))
            dr.line([(z_start + px, ya), (z_start + px, yb)], fill=col, width=1)
        txt = f"{name}  |  pk={m['peak_dbfs']}dBFS  rms100={m['rms_100ms_dbfs']}dBFS  kw100={m['k_weighted_100ms_dbfs']}dB  pk_at={m['peak_latency_ms']}ms  lowCorr={m['low_lr_corr']}  end={m['tail_end_20ms_dbfs']}dB"
        dr.text((28, y0 + 6), txt, fill=(232, 236, 244))
        dr.text((z_start + 6, y0 + 6), "Attack+Bolt Zoom (0..90ms)", fill=(180, 188, 204))
    im.save(out_png)


def main():
    # 1) Archive raw user MP3 & backup existing uassets
    raw_copy = RAW_DIR / "user_a762_suppressed_source.mp3"
    if not raw_copy.exists() and RAW_UPLOAD.exists():
        shutil.copy2(RAW_UPLOAD, raw_copy)
    backup_info = backup_existing_uassets()

    # 2) Decode raw MP3 to 48kHz float32 stereo WAV
    decoded_wav = RAW_DIR / "user_a762_suppressed_48k_float.wav"
    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    subprocess.run([ffmpeg, "-v", "error", "-y", "-i", str(raw_copy),
                    "-ar", str(RATE), "-ac", "2", "-c:a", "pcm_f32le", str(decoded_wav)], check=True)
    full, sr = sf.read(str(decoded_wav), always_2d=True, dtype="float64")
    assert sr == RATE and full.shape[1] == 2
    mono_full = 0.5 * (full[:, 0] + full[:, 1])

    # 3) Extract exact phase-aligned Shot #30 natural full shot + bolt-return + tail
    s30_on = find_exact_onset(mono_full, 2.502)
    shot30 = full[s30_on:]
    print(f"SHOT30_ONSET={s30_on/RATE:.4f}s avail={len(shot30)/RATE*1000:.1f}ms", flush=True)

    # 4) Define 4 distinct organic variants extracted from the user's burst!
    specs = [
        # Variant 01: Pure zero-bleed Shot #1 attack+body + Shot #30 bolt-return & tail (HERO!)
        dict(idx=1, approx_pk=0.174, splice_tail=True,  onset_ramp_ms=1.2, low_punch_db=1.60, presence_db=1.60, air_db=1.10, tail_tau=0.095, note="Shot #1 (zero-bleed onset) + Shot #30 natural bolt/tail"),
        # Variant 02: Shot #3 attack+body + Shot #30 tail (slightly tighter, subtly warmer)
        dict(idx=2, approx_pk=0.336, splice_tail=True,  onset_ramp_ms=2.4, low_punch_db=1.50, presence_db=1.40, air_db=0.90, tail_tau=0.088, note="Shot #3 attack + Shot #30 bolt/tail (tighter variation)"),
        # Variant 03: Shot #9 strongest transient + Shot #30 tail (slightly crisper baffle air)
        dict(idx=3, approx_pk=0.832, splice_tail=True,  onset_ramp_ms=2.4, low_punch_db=1.70, presence_db=1.80, air_db=1.25, tail_tau=0.098, note="Shot #9 peak attack + Shot #30 bolt/tail (crisp variation)"),
        # Variant 04: Shot #30 unbroken native single shot + tail (reinforced low punch to match 01-03)
        dict(idx=4, approx_pk=2.502, splice_tail=False, onset_ramp_ms=2.4, low_punch_db=2.00, presence_db=1.50, air_db=1.00, tail_tau=0.093, note="Shot #30 unbroken native single shot + tail"),
    ]

    authored = []
    manifest_outputs = []
    for sp in specs:
        on = find_exact_onset(mono_full, sp["approx_pk"])
        if sp["splice_tail"]:
            head = full[on:on + int(0.082 * RATE)]
            raw_seg = phase_aligned_splice(head, shot30, splice_ms=54.0, xfade_ms=14.0)
        else:
            raw_seg = np.zeros((TARGET_N, 2), dtype=np.float64)
            c_n = min(TARGET_N, len(shot30))
            raw_seg[:c_n] = shot30[:c_n]

        y, metrics = polish_and_master(raw_seg, sp)
        name = f"S_A762_Suppressed_{sp['idx']:02d}"
        out_wav = MASTER_DIR / f"{name}.wav"
        sf.write(str(out_wav), y, RATE, subtype="PCM_24")
        authored.append((name, y, metrics))
        entry = {
            "weapon": "A762",
            "name": name,
            "file": str(out_wav),
            "asset": f"{DEST_UE_DIR}/{name}",
            "normal_asset": NORMAL_REF_UE,
            "sha256": sha256_file(out_wav),
            "source_onset_s": round(on / RATE, 4),
            "note": sp["note"],
            **metrics,
        }
        manifest_outputs.append(entry)
        print(f"MASTERED {name}: onset={on/RATE:.4f}s pk={metrics['peak_dbfs']}dB rms100={metrics['rms_100ms_dbfs']}dB kw100={metrics['k_weighted_100ms_dbfs']}dB pk_at={metrics['peak_latency_ms']}ms lowCorr={metrics['low_lr_corr']} lowLoss={metrics['low_mono_loss_db']}dB", flush=True)

    # 5) Render waveform QA sheet + Audition reel (4 single shots + 10-round 750 RPM full-auto burst!)
    qa_png = REV_DIR / "A762_Suppressed_Audio_QA_Waveforms.png"
    render_qa_waveforms(authored, qa_png)

    # Build audition reel: 4 single shots (0.65s spacing) + 0.7s pause + 10-round 750 RPM burst (80ms spacing, non-repeating rotation!)
    reel_s = 4 * 0.65 + 0.70 + 10 * 0.080 + 0.50
    reel = np.zeros((int(reel_s * RATE), 2), dtype=np.float64)
    cursor = int(0.15 * RATE)
    for idx in range(4):
        seg = authored[idx][1]
        reel[cursor:cursor + len(seg)] += seg
        cursor += int(0.65 * RATE)
    cursor += int(0.45 * RATE)
    order = [0, 2, 1, 3, 0, 1, 3, 2, 0, 3]
    for k in order:
        seg = authored[k][1]
        reel[cursor:cursor + len(seg)] += seg
        cursor += int(0.080 * RATE)  # 750 RPM!
    # Soft safety peak protect on audition reel only (simulating UE RifleFireConcurrency mix)
    reel_pk = float(np.max(np.abs(reel)))
    if reel_pk > 0.92:
        reel *= 0.92 / reel_pk
    audition_wav = REV_DIR / "Audition_A762_Suppressed_SingleAndAuto.wav"
    sf.write(str(audition_wav), reel, RATE, subtype="PCM_24")

    prov = {
        "revision": REVISION,
        "sample_rate": RATE,
        "channels": 2,
        "format": "PCM_24",
        "source_mp3": str(raw_copy),
        "source_sha256": sha256_file(raw_copy),
        "backup_manifest": str(BEFORE_DIR / "backup_manifest.json"),
        "qa_waveforms_png": str(qa_png),
        "audition_reel_wav": str(audition_wav),
        "outputs": manifest_outputs,
    }
    (SRC_ROOT / "provenance.json").write_text(json.dumps(prov, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"A762_SUPPRESSED_MASTERING_DONE=1 qa={qa_png} audition={audition_wav}", flush=True)


if __name__ == "__main__":
    main()
