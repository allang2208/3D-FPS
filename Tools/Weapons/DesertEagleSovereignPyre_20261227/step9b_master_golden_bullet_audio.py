"""Step 9b (Desert Eagle Sovereign Pyre — Golden Bullet Final Masters & UE5 Import Spec):
Finalizes user-selected candidates into production 48 kHz / 24-bit PCM WAV masters:
  - 01 Launch:   01_Launch_A_SovereignCannon.wav           -> SW_DE50_GoldenLaunch_{1P,3P}.wav
  - 02 EmbedHit: 02_EmbedHit_A_GoldSpikeImpale.wav         -> SW_DE50_GoldenEmbed_{1P,3P}.wav
                 + dark iron-anvil interest-stack accent   -> SW_DE50_GoldenTick_3P.wav
  - 03 Detonate: 03_Detonate_C_ImperialExecutionCollapse   -> SW_DE50_GoldenDetonate_{1P,3P}.wav

Writes:
  - F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleSovereignPyre_20261227/Audio/FinalMasters/*.wav
  - .../Audio/import_spec.json  (SW_* FORCE_INLINE + ATT_* + CON_* STOP_OLDEST)
  - .../Audio/master_manifest.json (full SHA-256 + acoustic metrics)
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import soundfile as sf

sys.path.insert(0, str(Path(__file__).resolve().parent))
import step9a_compose_golden_bullet_sfx_candidates as s9a

SR = s9a.SR
OUT_BASE    = s9a.OUT_BASE
CAND_DIR    = s9a.CAND_DIR
MASTERS_DIR = OUT_BASE / "FinalMasters"
MASTERS_DIR.mkdir(parents=True, exist_ok=True)

DEST_PKG = "/Game/Weapons/DesertEagle/SovereignPyre_20261227/Audio"


def to_spatial_mono(st: np.ndarray, hp_hz: float = 45.0, target_peak_db: float = -1.5) -> np.ndarray:
    """Deterministic 48kHz/24-bit spatial mono downmix matching 1P RMS & punch500 (zero HPF phase crest loss!)."""
    m0 = 0.5 * (st[:, 0].astype(np.float64) + st[:, 1].astype(np.float64))
    rms_ref = float(np.sqrt(np.mean(m0 * m0)) + 1e-12)
    m = m0 - np.mean(m0)
    m = s9a.hpf(m, hp_hz, order=2)
    rms_hp = float(np.sqrt(np.mean(m * m)) + 1e-12)
    # Restore exact 1P RMS and tame only HPF phase-overshoot needle peaks above 0.72
    m *= (rms_ref / rms_hp) * s9a.db(-0.2)
    ab = np.abs(m)
    knee = 0.70
    m = np.where(ab <= knee, m, np.sign(m) * (knee + (0.84 - knee) * np.tanh((ab - knee) / (0.84 - knee))))
    fo = min(len(m) // 3, int(0.025 * SR))
    if fo > 1:
        m[-fo:] *= 0.5 * (1.0 + np.cos(np.linspace(0.0, np.pi, fo)))
    pk = float(np.max(np.abs(m)) + 1e-12)
    m = m * (s9a.db(target_peak_db) / pk)
    return m.astype(np.float32)


def build_dark_anvil_tick_mono() -> np.ndarray:
    """Crisp 0.22s dark forged-steel interest-stack tick (derived from approved GoldSpikeImpale).
    Replaces cartoonish high-pitched chime on 0.14s AR spray ticks & auto-refill confirm."""
    dur_s = 0.22
    n = int(round(dur_s * SR))
    t = np.arange(n, dtype=np.float64) / SR
    buf = np.zeros(n, dtype=np.float64)

    met = s9a.F(s9a.bpf(s9a.S("imp_met0", 0.0, 0.18, pitch=0.92, fo=65.0), 420.0, 7500.0))
    ham = s9a.F(s9a.bpf(s9a.S("forge_ham", 0.120, 0.30, pitch=0.96, do_trim=True, fo=75.0), 260.0, 5200.0))
    brz = s9a.F(s9a.bpf(s9a.synth_dark_bronze_modal(220.0, dur_s=0.20, decay_scale=0.14, brightness=0.74, seed=707), 180.0, 3800.0))

    for sig, g_db in ((met, 0.8), (ham, 0.4), (brz, -2.5)):
        ln = min(n, len(sig))
        buf[:ln] += sig[:ln] * s9a.db(g_db)

    # Tight percussive exponential decay so rapid AR hits never smear into mud
    env = (1.0 - np.exp(-t / 0.0008)) * np.exp(-t / 0.052)
    buf *= env
    buf = s9a.hpf(buf, 140.0, order=2)
    buf = s9a.trim_lead(buf, thresh_ratio=0.06, back_ms=0.6)
    if len(buf) < n:
        buf = np.pad(buf, (0, n - len(buf)))
    else:
        buf = buf[:n]
    fo = int(0.045 * SR)
    buf[-fo:] *= 0.5 * (1.0 + np.cos(np.linspace(0.0, np.pi, fo)))
    pk = float(np.max(np.abs(buf)) + 1e-12)
    buf = buf * (s9a.db(-2.0) / pk)
    return buf.astype(np.float32)


def main() -> None:
    selections = [
        {
            "role": "launch",
            "candidate": CAND_DIR / "01_Launch_A_SovereignCannon.wav",
            "name_1p": "SW_DE50_GoldenLaunch_1P",
            "name_3p": "SW_DE50_GoldenLaunch_3P",
            "att_3p": "launch_att",
            "hp_3p": 40.0,
        },
        {
            "role": "embed",
            "candidate": CAND_DIR / "02_EmbedHit_A_GoldSpikeImpale.wav",
            "name_1p": "SW_DE50_GoldenEmbed_1P",
            "name_3p": "SW_DE50_GoldenEmbed_3P",
            "att_3p": "embed_att",
            "hp_3p": 45.0,
        },
        {
            "role": "detonate",
            "candidate": CAND_DIR / "03_Detonate_C_ImperialExecutionCollapse.wav",
            "name_1p": "SW_DE50_GoldenDetonate_1P",
            "name_3p": "SW_DE50_GoldenDetonate_3P",
            "att_3p": "detonate_att",
            "hp_3p": 35.0,
        },
    ]

    prov_path = str(OUT_BASE / "provenance.json")
    import_sounds = []
    master_records = []

    for item in selections:
        src = item["candidate"]
        assert src.is_file(), f"Missing selected candidate: {src}"
        st, sr = sf.read(str(src), dtype="float32")
        assert sr == SR and st.ndim == 2 and st.shape[1] == 2

        p_1p = MASTERS_DIR / f"{item['name_1p']}.wav"
        p_3p = MASTERS_DIR / f"{item['name_3p']}.wav"

        # 1P Stereo = exact bit-faithful export of approved 48kHz/24-bit candidate!
        sf.write(str(p_1p), st, SR, subtype="PCM_24")
        mo = to_spatial_mono(st, hp_hz=item["hp_3p"], target_peak_db=-1.5)
        sf.write(str(p_3p), mo, SR, subtype="PCM_24")

        m_1p = s9a.analyze_metrics(st)
        m_3p = s9a.analyze_metrics(mo)
        master_records.append({
            "role": item["role"],
            "selected_candidate": src.name,
            "1p_stereo": {"asset": f"{DEST_PKG}/{item['name_1p']}", "file": str(p_1p), "sha256": s9a.sha256_file(p_1p), "metrics": m_1p},
            "3p_mono":   {"asset": f"{DEST_PKG}/{item['name_3p']}", "file": str(p_3p), "sha256": s9a.sha256_file(p_3p), "metrics": m_3p},
        })
        print(f"MASTER {item['name_1p']:28s} | dur={m_1p['dur_s']}s lead={m_1p['lead_ms']}ms pk={m_1p['pk_dbfs']} rms={m_1p['rms_dbfs']} p500={m_1p['punch500_dbfs']}")
        print(f"MASTER {item['name_3p']:28s} | dur={m_3p['dur_s']}s lead={m_3p['lead_ms']}ms pk={m_3p['pk_dbfs']} rms={m_3p['rms_dbfs']} p500={m_3p['punch500_dbfs']}")

        import_sounds.append({
            "wav_path": str(p_1p),
            "destination_path": DEST_PKG,
            "asset_name": item["name_1p"],
            "looping": False,
            "volume": 1.0,
            "compression_quality": 92,
            "loading_behavior": "FORCE_INLINE",
            "concurrency": "local_con",
            "force_reimport": True,
            "source_provenance": prov_path,
        })
        import_sounds.append({
            "wav_path": str(p_3p),
            "destination_path": DEST_PKG,
            "asset_name": item["name_3p"],
            "looping": False,
            "volume": 1.0,
            "compression_quality": 90,
            "loading_behavior": "FORCE_INLINE",
            "attenuation": item["att_3p"],
            "concurrency": "world_con",
            "force_reimport": True,
            "source_provenance": prov_path,
        })

    # Bonus: dark iron-anvil interest-stack tick (replaces cartoonish chime on rapid AR hits & refill!)
    tick_mo = build_dark_anvil_tick_mono()
    p_tick = MASTERS_DIR / "SW_DE50_GoldenTick_3P.wav"
    sf.write(str(p_tick), tick_mo, SR, subtype="PCM_24")
    m_tick = s9a.analyze_metrics(tick_mo)
    print(f"MASTER {'SW_DE50_GoldenTick_3P':28s} | dur={m_tick['dur_s']}s lead={m_tick['lead_ms']}ms pk={m_tick['pk_dbfs']} rms={m_tick['rms_dbfs']}")
    master_records.append({
        "role": "interest_tick",
        "selected_candidate": "derived_from_02_EmbedHit_A_GoldSpikeImpale",
        "3p_mono": {"asset": f"{DEST_PKG}/SW_DE50_GoldenTick_3P", "file": str(p_tick), "sha256": s9a.sha256_file(p_tick), "metrics": m_tick},
    })
    import_sounds.append({
        "wav_path": str(p_tick),
        "destination_path": DEST_PKG,
        "asset_name": "SW_DE50_GoldenTick_3P",
        "looping": False,
        "volume": 1.0,
        "compression_quality": 88,
        "loading_behavior": "FORCE_INLINE",
        "attenuation": "embed_att",
        "concurrency": "tick_con",
        "force_reimport": True,
        "source_provenance": prov_path,
    })

    import_spec = {
        "attenuations": {
            "launch_att": {
                "destination_path": DEST_PKG,
                "name": "ATT_DE50_GoldenLaunch_3D",
                "attenuate": True,
                "spatialize": True,
                "inner_radius": 260.0,
                "falloff_distance": 4200.0,
            },
            "embed_att": {
                "destination_path": DEST_PKG,
                "name": "ATT_DE50_GoldenEmbed_3D",
                "attenuate": True,
                "spatialize": True,
                "inner_radius": 220.0,
                "falloff_distance": 3400.0,
            },
            "detonate_att": {
                "destination_path": DEST_PKG,
                "name": "ATT_DE50_GoldenDetonate_3D",
                "attenuate": True,
                "spatialize": True,
                "inner_radius": 380.0,
                "falloff_distance": 5400.0,
            },
        },
        "concurrencies": {
            "local_con": {
                "destination_path": DEST_PKG,
                "name": "CON_DE50_GoldenBullet_Local",
                "max_count": 4,
                "limit_to_owner": True,
                "resolution_rule": "STOP_OLDEST",
            },
            "world_con": {
                "destination_path": DEST_PKG,
                "name": "CON_DE50_GoldenBullet_World",
                "max_count": 6,
                "limit_to_owner": False,
                "resolution_rule": "STOP_OLDEST",
            },
            "tick_con": {
                "destination_path": DEST_PKG,
                "name": "CON_DE50_GoldenTick_World",
                "max_count": 4,
                "limit_to_owner": False,
                "resolution_rule": "STOP_OLDEST",
            },
        },
        "sounds": import_sounds,
    }

    spec_path = OUT_BASE / "import_spec.json"
    spec_path.write_text(json.dumps(import_spec, indent=2, ensure_ascii=False), encoding="utf-8")

    manifest_path = OUT_BASE / "master_manifest.json"
    manifest_path.write_text(json.dumps({
        "feature": "DesertEagleSovereignPyre_GoldenBullet_Audio",
        "selected": {
            "launch": "01_Launch_A_SovereignCannon.wav",
            "embed": "02_EmbedHit_A_GoldSpikeImpale.wav",
            "detonate": "03_Detonate_C_ImperialExecutionCollapse.wav",
        },
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "sample_rate": SR,
        "bit_depth": 24,
        "dest_package": DEST_PKG,
        "masters": master_records,
    }, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"STEP9B_MASTERS_OK spec={spec_path}")


if __name__ == "__main__":
    main()
