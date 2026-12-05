"""
Generate:
  1) SM_DungeonEvent_GoldPillar.fbx  (via Blender 5.1)
     Dark-fantasy vertical golden relic beacon light pillar VFX for universal dungeon random events.
     Single draw call, zero collision, grounded Z=0..440 cm, soft Fresnel-faded outer & core columns,
     12 helical rising cathedral shafts, grounded radial aura ring, and 64 ascending relic dust motes.
     Vertex Color channel encoding for M_DungeonEvent_GoldPillarVFX:
       R = base intensity & vertical/radial alpha feather (0..1)
       G = Fresnel edge-softness weight (1.0 on cylindrical shells so grazing edges vanish; 0.0 on shafts/motes/ring)
       B = motion role (0.0 = static aura/column, 0.45 = rising light-shaft striation, 1.0 = upward WPO helical dust motes)
       A = color temperature tint (0.0 = deep antique gold, 0.5 = warm burnished gold, 1.0 = luminous champagne gold core)

  2) Two distinct studio-mastered 48 kHz / 24-bit stereo WAV sound cues:
     - S_DungeonEvent_Reward.wav  (warm dark-fantasy gilded relic discovery chime + crystalline sparkle)
     - S_DungeonEvent_Trap.wav    (sharp iron tripwire snap + spring-dart hiss + sub-bass impact + dissonant danger sting)

Run:
  - Audio generation (system Python):  python build_event_vfx_and_audio.py --audio
  - VFX mesh export  (Blender 5.1):    blender -b --python build_event_vfx_and_audio.py -- --vfx
"""

import math
import os
import random
import struct
import sys

OUT_VFX_DIR = r"F:\FPSGAMEData\ArtProduction\SourceAssets\WorldGeneration\QuarryCavern\UniversalEvents\VFX"
OUT_AUDIO_DIR = r"F:\FPSGAMEData\ArtProduction\SourceAssets\WorldGeneration\QuarryCavern\UniversalEvents\Audio"
VFX_FBX = os.path.join(OUT_VFX_DIR, "SM_DungeonEvent_GoldPillar.fbx")
REWARD_WAV = os.path.join(OUT_AUDIO_DIR, "S_DungeonEvent_Reward.wav")
TRAP_WAV = os.path.join(OUT_AUDIO_DIR, "S_DungeonEvent_Trap.wav")


def write_wav_24bit_stereo(path: str, left: list, right: list, sample_rate: int = 48000):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    n = min(len(left), len(right))
    peak = 1e-9
    for i in range(n):
        a = abs(left[i])
        b = abs(right[i])
        if a > peak:
            peak = a
        if b > peak:
            peak = b
    # Normalize cleanly to -2.8 dBFS (~0.724) for headroom
    target_peak = 0.724
    scale = target_peak / peak if peak > 1e-6 else 1.0

    data_bytes = bytearray(n * 6)
    max_int24 = 8388607
    offset = 0
    for i in range(n):
        lv = max(-1.0, min(1.0, left[i] * scale))
        rv = max(-1.0, min(1.0, right[i] * scale))
        li = int(round(lv * max_int24))
        ri = int(round(rv * max_int24))
        if li < 0:
            li += 16777216
        if ri < 0:
            ri += 16777216
        data_bytes[offset] = li & 0xFF
        data_bytes[offset + 1] = (li >> 8) & 0xFF
        data_bytes[offset + 2] = (li >> 16) & 0xFF
        data_bytes[offset + 3] = ri & 0xFF
        data_bytes[offset + 4] = (ri >> 8) & 0xFF
        data_bytes[offset + 5] = (ri >> 16) & 0xFF
        offset += 6

    byte_rate = sample_rate * 2 * 3
    block_align = 2 * 3
    data_size = len(data_bytes)
    riff_size = 36 + data_size

    with open(path, "wb") as f:
        f.write(b"RIFF")
        f.write(struct.pack("<I", riff_size))
        f.write(b"WAVE")
        f.write(b"fmt ")
        f.write(struct.pack("<IHHIIHH", 16, 1, 2, sample_rate, byte_rate, block_align, 24))
        f.write(b"data")
        f.write(struct.pack("<I", data_size))
        f.write(data_bytes)

    # Measure RMS and peak in dBFS
    rms_sq = sum((left[i] * scale) ** 2 + (right[i] * scale) ** 2 for i in range(n)) / (2.0 * n)
    rms_db = 20.0 * math.log10(max(1e-9, math.sqrt(rms_sq)))
    peak_db = 20.0 * math.log10(max(1e-9, target_peak))
    print(f"[AUDIO] Wrote {path} | {sample_rate}Hz 24-bit Stereo | dur={n/sample_rate:.2f}s | peak={peak_db:.2f} dBFS | rms={rms_db:.2f} dBFS")


def apply_schroeder_reverb(left: list, right: list, sr: int, mix: float = 0.26, rt60: float = 0.85):
    """Lightweight clean stereo cathedral-stone algorithmic reverb (4 comb + 2 allpass per channel)."""
    n = len(left)
    comb_delays_l = [int(sr * d) for d in (0.0297, 0.0371, 0.0411, 0.0437)]
    comb_delays_r = [int(sr * d) for d in (0.0309, 0.0383, 0.0423, 0.0449)]

    def comb(sig, delay):
        g = math.pow(10.0, -3.0 * (delay / float(sr)) / max(0.15, rt60))
        out = [0.0] * n
        damp = 0.22
        lp = 0.0
        for i in range(n):
            delayed = out[i - delay] if i >= delay else 0.0
            lp = delayed * (1.0 - damp) + lp * damp
            out[i] = sig[i] + g * lp
        return out

    def allpass(sig, delay, g=0.5):
        out = [0.0] * n
        buf = [0.0] * n
        for i in range(n):
            bd = buf[i - delay] if i >= delay else 0.0
            inp = sig[i] + g * bd
            buf[i] = inp
            out[i] = -g * inp + bd
        return out

    wet_l = [0.0] * n
    wet_r = [0.0] * n
    for dl, dr in zip(comb_delays_l, comb_delays_r):
        cl = comb(left, dl)
        cr = comb(right, dr)
        for i in range(n):
            wet_l[i] += 0.25 * cl[i]
            wet_r[i] += 0.25 * cr[i]

    wet_l = allpass(allpass(wet_l, int(sr * 0.0051), 0.5), int(sr * 0.0017), 0.5)
    wet_r = allpass(allpass(wet_r, int(sr * 0.0057), 0.5), int(sr * 0.0021), 0.5)

    dry = 1.0 - mix * 0.55
    out_l = [left[i] * dry + wet_l[i] * mix for i in range(n)]
    out_r = [right[i] * dry + wet_r[i] * mix for i in range(n)]
    # Smooth final fade-out (60 ms) to avoid any click
    fade = min(n, int(sr * 0.06))
    for k in range(fade):
        w = 0.5 * (1.0 - math.cos(math.pi * k / float(fade)))
        idx = n - 1 - k
        out_l[idx] *= w
        out_r[idx] *= w
    return out_l, out_r


def generate_reward_audio():
    """
    S_DungeonEvent_Reward.wav:
    Warm dark-fantasy gilded relic discovery cue (~1.65s).
    - Layered antique bronze-gold bell & harp-chime arpeggio (D5 -> F#5 -> A5 -> C#6/D6)
    - Warm low D4 brass/wood-box resonance foundation
    - Delicate gilded coin/relic crystalline shimmer sparkle
    - Subtle subterranean stone hall reverb tail
    """
    sr = 48000
    dur = 1.65
    n = int(sr * dur)
    left = [0.0] * n
    right = [0.0] * n

    # 1) Warm low antique brass/chime body at t=0.00s (D4 = 293.66 Hz)
    for i in range(n):
        t = i / float(sr)
        env = (1.0 - math.exp(-t / 0.008)) * math.exp(-t / 0.55)
        sig = (
            0.34 * math.sin(2.0 * math.pi * 293.66 * t)
            + 0.16 * math.sin(2.0 * math.pi * 587.33 * t + 0.2) * math.exp(-t / 0.35)
            + 0.07 * math.sin(2.0 * math.pi * 880.00 * t) * math.exp(-t / 0.22)
        )
        left[i] += sig * env
        right[i] += sig * env

    # 2) Gilded relic chime notes (ascending warm Dmaj9 arpeggio with slight stereo spread)
    notes = [
        # (start_s, freq_hz, amp, decay_s, pan_l, pan_r)
        (0.000, 587.33, 0.42, 0.62, 0.88, 1.00),  # D5
        (0.075, 739.99, 0.38, 0.65, 1.00, 0.84),  # F#5
        (0.155, 880.00, 0.44, 0.72, 0.82, 1.00),  # A5
        (0.245, 1174.66, 0.52, 0.92, 0.95, 0.95), # D6 hero bloom
        (0.290, 1318.51, 0.26, 0.85, 1.00, 0.78), # E6 warm 9th halo
    ]
    for t0, freq, amp, dec, pl, pr in notes:
        i0 = int(t0 * sr)
        for i in range(i0, n):
            dt = (i - i0) / float(sr)
            att = 1.0 - math.exp(-dt / 0.0035)
            # Bell-like harmonic partials with gentle inharmonic warmth
            p1 = math.sin(2.0 * math.pi * freq * dt) * math.exp(-dt / dec)
            p2 = 0.42 * math.sin(2.0 * math.pi * freq * 2.002 * dt) * math.exp(-dt / (dec * 0.48))
            p3 = 0.18 * math.sin(2.0 * math.pi * freq * 3.005 * dt) * math.exp(-dt / (dec * 0.24))
            p4 = 0.08 * math.sin(2.0 * math.pi * freq * 4.52 * dt) * math.exp(-dt / 0.055)
            # Soft metallic mallet click transient
            click = 0.10 * math.sin(2.0 * math.pi * freq * 6.2 * dt) * math.exp(-dt / 0.012)
            v = amp * att * (p1 + p2 + p3 + p4 + click)
            left[i] += v * pl
            right[i] += v * pr

    # 3) Delicate golden relic sparkle overtones (soft high crystalline shimmer 0.25s..0.90s)
    rng = random.Random(20261203)
    sparkles = [
        (0.26, 2349.32, 0.10, 0.28, 0.65, 1.00),
        (0.34, 2959.96, 0.08, 0.26, 1.00, 0.65),
        (0.43, 3520.00, 0.07, 0.24, 0.72, 1.00),
        (0.54, 4698.64, 0.045, 0.22, 1.00, 0.75),
    ]
    for t0, freq, amp, dec, pl, pr in sparkles:
        i0 = int(t0 * sr)
        ph = rng.uniform(0.0, 6.28)
        for i in range(i0, n):
            dt = (i - i0) / float(sr)
            env = (1.0 - math.exp(-dt / 0.006)) * math.exp(-dt / dec)
            shimmer = 0.85 + 0.15 * math.sin(2.0 * math.pi * 11.0 * dt)
            v = amp * env * shimmer * math.sin(2.0 * math.pi * freq * dt + ph)
            left[i] += v * pl
            right[i] += v * pr

    left, right = apply_schroeder_reverb(left, right, sr, mix=0.28, rt60=0.95)
    write_wav_24bit_stereo(REWARD_WAV, left, right, sr)


def generate_trap_audio():
    """
    S_DungeonEvent_Trap.wav:
    Sharp unmistakable iron spring-trap ambush cue (~1.35s).
    - 0.000s: Crisp metallic tripwire snap + iron spring latch click
    - 0.045s: High-velocity spring bolt / dart zip transient (band-shaped metallic noise sweep)
    - 0.085s: Heavy visceral impact thud (115 Hz -> 36 Hz sub-drop) + dark dissonant tritone iron clang
    - 0.120s..1.25s: Ominous dark low brass/bell minor-2nd tension decay
    """
    sr = 48000
    dur = 1.35
    n = int(sr * dur)
    left = [0.0] * n
    right = [0.0] * n
    rng = random.Random(908172)

    # Pre-generate white noise & simple resonant filtered variants
    noise = [rng.uniform(-1.0, 1.0) for _ in range(n)]

    # 1) t=0.000s: Crisp iron latch snap + wire twang (0..65 ms)
    for i in range(min(n, int(0.14 * sr))):
        t = i / float(sr)
        snap_env = math.exp(-t / 0.0065)
        # Metallic latch harmonics
        latch = (
            0.55 * math.sin(2.0 * math.pi * 1680.0 * t)
            + 0.42 * math.sin(2.0 * math.pi * 2790.0 * t)
            + 0.30 * math.sin(2.0 * math.pi * 4320.0 * t)
            + 0.38 * noise[i]
        ) * snap_env
        # Taut wire twang (420 -> 340 Hz)
        twang_env = (1.0 - math.exp(-t / 0.002)) * math.exp(-t / 0.045)
        twang = 0.28 * math.sin(2.0 * math.pi * (380.0 - 55.0 * t) * t) * twang_env
        left[i] += (latch + twang) * 0.95
        right[i] += (latch * 0.85 + twang * 1.05)

    # 2) t=0.042s: Fast metallic dart/spring zip whoosh (42ms..145ms)
    i_zip0 = int(0.042 * sr)
    i_zip1 = min(n, int(0.175 * sr))
    lp_prev = 0.0
    bp_prev = 0.0
    for i in range(i_zip0, i_zip1):
        dt = (i - i_zip0) / float(sr)
        env = math.sin(math.pi * min(1.0, dt / 0.12)) ** 1.4
        # Sweeping metallic whistle + filtered air burst
        sweep_f = 2400.0 * math.exp(-dt * 11.0) + 520.0
        whistle = 0.24 * math.sin(2.0 * math.pi * sweep_f * dt)
        # High-passed crisp noise
        hp = noise[i] - 0.82 * lp_prev
        lp_prev = 0.18 * noise[i] + 0.82 * lp_prev
        bp_prev = 0.65 * bp_prev + 0.35 * hp
        v = env * (whistle + 0.48 * bp_prev)
        left[i] += v * 1.05
        right[i] += v * 0.82

    # 3) t=0.085s: Heavy visceral impact thud + sharp iron-blade crunch
    i_hit0 = int(0.085 * sr)
    phase_sub = 0.0
    for i in range(i_hit0, n):
        dt = (i - i_hit0) / float(sr)
        # Pitch-dropping impact punch (128 Hz -> 38 Hz)
        f_sub = 38.0 + 92.0 * math.exp(-dt / 0.042)
        phase_sub += 2.0 * math.pi * f_sub / float(sr)
        sub_env = (1.0 - math.exp(-dt / 0.0025)) * math.exp(-dt / 0.22)
        # Soft saturation for punchy dark weight
        sub = math.tanh(1.65 * math.sin(phase_sub)) * 0.82 * sub_env

        # Impact crunch transient (0..90ms)
        crunch_env = math.exp(-dt / 0.028)
        crunch = (
            0.35 * noise[i]
            + 0.28 * math.sin(2.0 * math.pi * 645.0 * dt)
            + 0.22 * math.sin(2.0 * math.pi * 1130.0 * dt)
        ) * crunch_env

        left[i] += sub + crunch * 0.92
        right[i] += sub + crunch * 1.04

    # 4) t=0.095s: Dark dissonant danger sting (D3 + Eb3 minor 2nd + Ab3 tritone iron bell)
    i_sting0 = int(0.095 * sr)
    sting_freqs = [
        # (freq, amp, decay, pan_l, pan_r)
        (146.83, 0.34, 0.72, 0.95, 0.95),  # D3 dark root
        (155.56, 0.26, 0.62, 1.00, 0.78),  # Eb3 tense minor 2nd
        (207.65, 0.30, 0.56, 0.78, 1.00),  # Ab3 ominous tritone
        (415.30, 0.16, 0.36, 1.00, 0.82),  # Ab4 iron clang partial
        (594.00, 0.12, 0.24, 0.82, 1.00),  # inharmonic iron bell
    ]
    for freq, amp, dec, pl, pr in sting_freqs:
        for i in range(i_sting0, n):
            dt = (i - i_sting0) / float(sr)
            att = 1.0 - math.exp(-dt / 0.008)
            env = att * math.exp(-dt / dec)
            # Slight metallic rasp via odd harmonic
            raw = math.sin(2.0 * math.pi * freq * dt) + 0.24 * math.sin(2.0 * math.pi * freq * 3.01 * dt) * math.exp(-dt / 0.16)
            v = amp * env * raw
            left[i] += v * pl
            right[i] += v * pr

    left, right = apply_schroeder_reverb(left, right, sr, mix=0.22, rt60=0.68)
    write_wav_24bit_stereo(TRAP_WAV, left, right, sr)


def build_gold_pillar_fbx():
    import bpy
    import bmesh
    from mathutils import Vector

    os.makedirs(OUT_VFX_DIR, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)

    # Set Blender scene to centimeters (matching UE5 1:1)
    scene = bpy.context.scene
    scene.unit_settings.system = 'METRIC'
    scene.unit_settings.scale_length = 0.01

    mesh = bpy.data.meshes.new("SM_DungeonEvent_GoldPillar")
    obj = bpy.data.objects.new("SM_DungeonEvent_GoldPillar", mesh)
    scene.collection.objects.link(obj)

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    col_layer = bm.loops.layers.color.new("Col")

    def add_quad(p0, p1, p2, p3, uv0, uv1, uv2, uv3, c0, c1, c2, c3):
        v0 = bm.verts.new(p0)
        v1 = bm.verts.new(p1)
        v2 = bm.verts.new(p2)
        v3 = bm.verts.new(p3)
        f = bm.faces.new((v0, v1, v2, v3))
        uvs = (uv0, uv1, uv2, uv3)
        cols = (c0, c1, c2, c3)
        for loop, uv, col in zip(f.loops, uvs, cols):
            loop[uv_layer].uv = uv
            loop[col_layer] = col
        return f

    def add_cylinder_shell(r_bot, r_top, z_bot, z_top, segs, rings, peak_intensity, color_temp, fresnel_w=1.0):
        grid = []
        for iz in range(rings + 1):
            vz = iz / float(rings)
            z = z_bot + (z_top - z_bot) * vz
            # Subtle elegant flare near bottom & gentle expansion upward
            flare = 1.0 + 0.14 * math.exp(-vz * 6.5)
            r = (r_bot + (r_top - r_bot) * (vz ** 1.15)) * flare

            # Smooth vertical feather: fade in 0..0.09, bright 0.09..0.38, smooth cathedral decay up to 1.0
            fade_in = min(1.0, vz / 0.09) ** 1.35 if vz < 0.09 else 1.0
            fade_out = ((1.0 - vz) / 0.91) ** 1.65
            alpha = max(0.0, min(1.0, peak_intensity * fade_in * fade_out))
            # Warmer golden core near bottom, deeper burnished amber near top
            temp = max(0.0, min(1.0, color_temp * (1.0 - 0.55 * vz)))

            ring_verts = []
            for iseg in range(segs):
                ang = 2.0 * math.pi * iseg / float(segs)
                v = bm.verts.new(Vector((r * math.cos(ang), r * math.sin(ang), z)))
                ring_verts.append((v, iseg / float(segs), vz, alpha, temp))
            grid.append(ring_verts)

        for iz in range(rings):
            for iseg in range(segs):
                jn = (iseg + 1) % segs
                v0, u0, t0, a0, k0 = grid[iz][iseg]
                v1, u1, t1, a1, k1 = grid[iz][jn]
                v2, u2, t2, a2, k2 = grid[iz + 1][jn]
                v3, u3, t3, a3, k3 = grid[iz + 1][iseg]
                u1_w = 1.0 if jn == 0 else u1
                u2_w = 1.0 if jn == 0 else u2
                f = bm.faces.new((v0, v1, v2, v3))
                loops_data = [
                    ((u0, t0), (a0, fresnel_w, 0.15, k0)),
                    ((u1_w, t1), (a1, fresnel_w, 0.15, k1)),
                    ((u2_w, t2), (a2, fresnel_w, 0.15, k2)),
                    ((u3, t3), (a3, fresnel_w, 0.15, k3)),
                ]
                for loop, (uv, col) in zip(f.loops, loops_data):
                    loop[uv_layer].uv = uv
                    loop[col_layer] = col

    # Layer 1: Outer translucent golden beacon veil (Z=0..430 cm, R=64..92 cm)
    add_cylinder_shell(r_bot=66.0, r_top=94.0, z_bot=0.0, z_top=430.0, segs=32, rings=16,
                       peak_intensity=0.38, color_temp=0.35, fresnel_w=1.0)

    # Layer 2: Mid warm burnished gold column (Z=0..385 cm, R=38..56 cm)
    add_cylinder_shell(r_bot=38.0, r_top=56.0, z_bot=0.0, z_top=385.0, segs=28, rings=14,
                       peak_intensity=0.52, color_temp=0.68, fresnel_w=1.0)

    # Layer 3: Inner luminous relic core shaft (Z=4..320 cm, R=18..26 cm)
    add_cylinder_shell(r_bot=18.0, r_top=26.0, z_bot=4.0, z_top=320.0, segs=24, rings=12,
                       peak_intensity=0.66, color_temp=0.95, fresnel_w=1.0)

    # Layer 4: 12 Helical Rising Volumetric Cathedral Light Shafts (Z=2..365 cm)
    # Each fin is a tapered twisted ribbon centered in radial profile (alpha=0 on side edges so ZERO hard polygon seams!)
    num_shafts = 12
    shaft_rings = 14
    for s in range(num_shafts):
        base_ang = 2.0 * math.pi * s / float(num_shafts) + (0.14 if s % 2 else -0.08)
        r_mid_base = 24.0 + (s % 3) * 14.0
        half_w = 18.0 + (s % 2) * 8.0
        h_max = 310.0 + (s % 3) * 32.0
        twist_total = (0.38 if s % 2 == 0 else -0.28)
        peak_i = 0.44 if s % 2 == 0 else 0.34

        # 3 columns across ribbon width: left edge (a=0), center spine (a=peak), right edge (a=0)
        strip_rows = []
        for iz in range(shaft_rings + 1):
            vz = iz / float(shaft_rings)
            z = 4.0 + (h_max - 4.0) * vz
            ang = base_ang + twist_total * vz
            rad = r_mid_base + 18.0 * vz
            # Radial center point & tangential ribbon vector
            cx = rad * math.cos(ang)
            cy = rad * math.sin(ang)
            tx = -math.sin(ang)
            ty = math.cos(ang)
            w_cur = half_w * (1.0 - 0.30 * vz)

            fade_in = min(1.0, vz / 0.12) ** 1.3 if vz < 0.12 else 1.0
            fade_out = ((1.0 - vz) / 0.88) ** 1.55
            a_center = peak_i * fade_in * fade_out
            temp = max(0.0, min(1.0, 0.78 - 0.45 * vz))

            p_left = Vector((cx - tx * w_cur, cy - ty * w_cur, z))
            p_mid = Vector((cx, cy, z))
            p_right = Vector((cx + tx * w_cur, cy + ty * w_cur, z))
            v_l = bm.verts.new(p_left)
            v_m = bm.verts.new(p_mid)
            v_r = bm.verts.new(p_right)
            strip_rows.append(((v_l, v_m, v_r), vz, a_center, temp))

        for iz in range(shaft_rings):
            (vl0, vm0, vr0), t0, a0, k0 = strip_rows[iz]
            (vl1, vm1, vr1), t1, a1, k1 = strip_rows[iz + 1]
            # Left half of ribbon
            f1 = bm.faces.new((vl0, vm0, vm1, vl1))
            for loop, uv, col in zip(
                f1.loops,
                ((0.0, t0), (0.5, t0), (0.5, t1), (0.0, t1)),
                ((0.0, 0.0, 0.45, k0), (a0, 0.0, 0.45, k0), (a1, 0.0, 0.45, k1), (0.0, 0.0, 0.45, k1)),
            ):
                loop[uv_layer].uv = uv
                loop[col_layer] = col
            # Right half of ribbon
            f2 = bm.faces.new((vm0, vr0, vr1, vm1))
            for loop, uv, col in zip(
                f2.loops,
                ((0.5, t0), (1.0, t0), (1.0, t1), (0.5, t1)),
                ((a0, 0.0, 0.45, k0), (0.0, 0.0, 0.45, k0), (0.0, 0.0, 0.45, k1), (a1, 0.0, 0.45, k1)),
            ):
                loop[uv_layer].uv = uv
                loop[col_layer] = col

    # Layer 5: Grounded Soft Radial Golden Halo Ring (R=22..118 cm, gently domed Z=10..4 cm)
    ring_segs = 36
    rad_stops = [
        (16.0, 14.0, 0.00, 0.90),
        (46.0, 12.0, 0.42, 0.78),
        (78.0, 9.0, 0.50, 0.55),
        (104.0, 7.0, 0.18, 0.30),
        (124.0, 5.0, 0.00, 0.15),
    ]
    halo_grid = []
    for ir, (rad, z_h, a_r, temp_r) in enumerate(rad_stops):
        row = []
        for iseg in range(ring_segs):
            ang = 2.0 * math.pi * iseg / float(ring_segs)
            v = bm.verts.new(Vector((rad * math.cos(ang), rad * math.sin(ang), z_h)))
            row.append((v, iseg / float(ring_segs), ir / float(len(rad_stops) - 1), a_r, temp_r))
        halo_grid.append(row)
    for ir in range(len(rad_stops) - 1):
        for iseg in range(ring_segs):
            jn = (iseg + 1) % ring_segs
            v0, u0, t0, a0, k0 = halo_grid[ir][iseg]
            v1, u1, t1, a1, k1 = halo_grid[ir][jn]
            v2, u2, t2, a2, k2 = halo_grid[ir + 1][jn]
            v3, u3, t3, a3, k3 = halo_grid[ir + 1][iseg]
            u1_w = 1.0 if jn == 0 else u1
            u2_w = 1.0 if jn == 0 else u2
            f = bm.faces.new((v0, v1, v2, v3))
            for loop, uv, col in zip(
                f.loops,
                ((u0, t0), (u1_w, t1), (u2_w, t2), (u3, t3)),
                ((a0, 0.0, 0.0, k0), (a1, 0.0, 0.0, k1), (a2, 0.0, 0.0, k2), (a3, 0.0, 0.0, k3)),
            ):
                loop[uv_layer].uv = uv
                loop[col_layer] = col

    # Layer 6: 64 Rising Golden Relic Dust Motes (crossed soft micro-diamonds, WPO animated via B=1.0)
    rng = random.Random(20261203)
    for m in range(64):
        z_m = rng.uniform(22.0, 325.0)
        frac_z = z_m / 340.0
        r_m = rng.uniform(12.0, 74.0 + 18.0 * frac_z)
        ang_m = rng.uniform(0.0, 2.0 * math.pi)
        cx = r_m * math.cos(ang_m)
        cy = r_m * math.sin(ang_m)
        sz = rng.uniform(2.6, 5.2) * (1.0 - 0.35 * frac_z)
        a_m = rng.uniform(0.55, 0.92) * (1.0 - 0.55 * frac_z)
        phase_u = rng.uniform(0.0, 1.0)
        temp_m = rng.uniform(0.70, 1.00)

        # Two crossed vertical diamonds per mote so readable from any 360° angle
        for rot_off in (0.0, math.pi * 0.5):
            ax = math.cos(ang_m + rot_off) * sz
            ay = math.sin(ang_m + rot_off) * sz
            p_bot = Vector((cx, cy, z_m - sz * 1.45))
            p_l = Vector((cx - ax, cy - ay, z_m))
            p_top = Vector((cx, cy, z_m + sz * 1.45))
            p_r = Vector((cx + ax, cy + ay, z_m))
            p_c = Vector((cx, cy, z_m))

            # 4 triangles meeting at bright center, zero alpha on perimeter -> ultra-soft glowing spark!
            vc = bm.verts.new(p_c)
            vb = bm.verts.new(p_bot)
            vl = bm.verts.new(p_l)
            vt = bm.verts.new(p_top)
            vr = bm.verts.new(p_r)
            col_c = (a_m, 0.0, 1.0, temp_m)
            col_e = (0.0, 0.0, 1.0, temp_m)
            for tri in ((vc, vb, vl), (vc, vl, vt), (vc, vt, vr), (vc, vr, vb)):
                f = bm.faces.new(tri)
                for idx_l, loop in enumerate(f.loops):
                    loop[uv_layer].uv = (phase_u, frac_z)
                    loop[col_layer] = col_c if idx_l == 0 else col_e

    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    bm.normal_update()
    bm.to_mesh(mesh)
    bm.free()

    # Smooth shading on all faces so Fresnel normals on cylindrical columns interpolate silky-smooth!
    mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
    mesh.update()

    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj

    bpy.ops.export_scene.fbx(
        filepath=VFX_FBX,
        use_selection=True,
        apply_unit_scale=True,
        apply_scale_options='FBX_SCALE_UNITS',
        global_scale=1.0,
        axis_forward='-Y',
        axis_up='Z',
        mesh_smooth_type='FACE',
        use_mesh_modifiers=True,
        add_leaf_bones=False,
        bake_anim=False,
        colors_type='LINEAR',
    )
    print(f"[VFX] Exported {VFX_FBX} | verts={len(mesh.vertices)} tris={len(mesh.polygons)}")


if __name__ == "__main__":
    argv = sys.argv
    if "--audio" in argv:
        generate_reward_audio()
        generate_trap_audio()
    if "--vfx" in argv:
        build_gold_pillar_fbx()
    if "--audio" not in argv and "--vfx" not in argv:
        generate_reward_audio()
        generate_trap_audio()
