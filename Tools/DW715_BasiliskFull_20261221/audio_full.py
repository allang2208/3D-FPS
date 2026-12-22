"""Build 48 kHz / 24-bit event-aligned audio for DW715_BasiliskFull_20261221.

Rules:
- Preserve exact MDL 5004 sound events from GMA 3529260905 (Basilisk .500) + 2459720887 (MW base foley).
- Keep SWEP.Trigger.PressedSound (swhiskey_trig) at t=0 on charge_hip / charge_ads (R1 parity).
- Use the project's approved DanWesson715RecordedAudio20260914/Waves/S_DW715_Fire_Recorded.wav on fire / fire_ads.
- Pure offline review/master authoring; no UE asset edits.
"""
from paths_full import *
import hashlib
import io
import json
import math
import re
import numpy as np
import soundfile as sf
from scipy.signal import resample_poly
from ingest import index, script

root = assets / 'Audio'
root.mkdir(exist_ok=True, parents=True)
plan = json.loads((job / 'Timeline.json').read_text(encoding='utf8'))

fire_wav = project / 'SourceAssets' / 'DanWesson715RecordedAudio20260914' / 'Waves' / 'S_DW715_Fire_Recorded.wav'


def open_archive(p):
    with p.open('rb') as f:
        _, files, start = index(f)

    def data(name):
        offset, size, _ = files[name.lower()]
        with p.open('rb') as stream:
            stream.seek(start + offset)
            return stream.read(size)

    return data, files


aliases = {}
for path, primary_files in [
    (gma_pistols, ['lua/weapons/mg_base/modules/sounds/weapon_iw9_pi_swhiskey_plr.all.lua']),
    (gma_base, ['lua/weapons/mg_base/modules/sounds/mw_sounds_foley.lua']),
]:
    get, entries = open_archive(path)
    lua_modules = list(primary_files)
    # Include any other mg_base sound lua as fallback (primary files stay authoritative)
    for k in sorted(entries.keys()):
        if k.startswith('lua/weapons/mg_base/modules/sounds/') and k.endswith('.lua') and k not in lua_modules:
            lua_modules.append(k)
    for module in lua_modules:
        if module.lower() not in entries:
            continue
        text = script(get(module))
        for row in re.split(r'\bsound\.Add\s*\(', text)[1:]:
            n = re.search(r'\bname\s*=\s*"([^"]+)"', row)
            if not n:
                continue
            key_l = n[1].lower()
            if key_l in aliases:
                continue
            variants = re.findall(r'"([^"]+\.(?:ogg|wav|mp3))"', row, re.I)
            gain = re.search(r'\bvolume\s*=\s*([\d.]+)', row)
            aliases[key_l] = (
                module,
                variants,
                float(gain[1]) if gain else 1.0,
                get,
                path.parent.name,
                entries,
            )

rate = 48000
events = []
unresolved = []


def load_resampled(raw_or_path, is_path=False):
    if is_path:
        audio, hz = sf.read(str(raw_or_path), always_2d=True, dtype='float64')
    else:
        audio, hz = sf.read(io.BytesIO(raw_or_path), always_2d=True, dtype='float64')
    if audio.shape[1] == 1:
        audio = np.repeat(audio, 2, axis=1)
    elif audio.shape[1] > 2:
        audio = audio[:, :2]
    if hz != rate:
        d = math.gcd(rate, hz)
        audio = resample_poly(audio, rate // d, hz // d, axis=0)
    return audio, hz


def render(clip, ordinal):
    key = clip['key']
    seq = clip['sequence']
    triggers = [(cycle * clip['duration'], alias, 'MDL 5004') for cycle, ev, alias in clip['events'] if ev == 5004]
    if seq == 'fire_pre':
        triggers.insert(0, (0.0, 'swhiskey_trig', 'SWEP.Trigger.PressedSound'))

    tail = 0.65 if key in ('fire', 'fire_ads') else 0.33
    buf = np.zeros((round((clip['duration'] + tail) * rate), 2), dtype='float64')
    rows = []

    if key in ('fire', 'fire_ads'):
        if not fire_wav.is_file():
            unresolved.append([key, str(fire_wav)])
        else:
            raw_bytes = fire_wav.read_bytes()
            audio, hz = load_resampled(fire_wav, is_path=True)
            t_fire = 0.008  # Hammer impact at 8 ms
            start = round(t_fire * rate)
            if start + len(audio) > len(buf):
                ext = np.zeros((start + len(audio) + 480, 2), dtype='float64')
                ext[:len(buf)] = buf
                buf = ext
            count = len(audio)
            balance = 0.90
            buf[start:start + count] += audio * balance
            rows.append(dict(
                alias='S_DW715_Fire_Recorded',
                binding='Project Approved Fire Audio',
                time_s=t_fire,
                archive='DanWesson715RecordedAudio20260914',
                module='Waves/S_DW715_Fire_Recorded.wav',
                member=str(fire_wav),
                sha256=hashlib.sha256(raw_bytes).hexdigest(),
                available=['S_DW715_Fire_Recorded.wav'],
                volume=1.0,
                mix=balance,
                original_hz=hz,
                leading_s=0.0,
                trim_start=0.0,
                tail_cut_s=0.0,
            ))

    for time_s, alias, binding in triggers:
        if alias.lower() not in aliases:
            unresolved.append([key, alias])
            continue
        module, variants, gain, get, origin, entries = aliases[alias.lower()]
        available = [k for k in variants if ('sound/' + k).lower() in entries]
        num = int(key[-2:]) - 1 if seq.startswith('melee_') else ordinal
        if not available:
            unresolved.append([key, alias])
            continue
        member = 'sound/' + available[num % len(available)]
        raw = get(member)
        audio, hz = load_resampled(raw, is_path=False)
        onset = np.flatnonzero(np.max(np.abs(audio), axis=1) > 0.001)
        start = round(time_s * rate)
        if start >= len(buf):
            continue
        count = min(len(audio), len(buf) - start)
        if alias.startswith('Viewmodel.'):
            balance = 0.28
        elif key in ('ads_in', 'ads_out'):
            balance = 0.55
        else:
            balance = 0.84
        buf[start:start + count] += audio[:count] * gain * balance
        rows.append(dict(
            alias=alias,
            binding=binding,
            time_s=time_s,
            archive=origin,
            module=module,
            member=member,
            sha256=hashlib.sha256(raw).hexdigest(),
            available=available,
            volume=gain,
            mix=balance,
            original_hz=hz,
            leading_s=onset[0].item() / rate if len(onset) else None,
            trim_start=0.0,
            tail_cut_s=(len(audio) - count) / rate,
        ))

    peak = float(np.abs(buf).max())
    level = min(1.0, 0.92 / max(peak, 1e-5)) if peak > 1e-6 else 1.0
    if len(buf) >= 480:
        buf[-480:] *= np.linspace(1.0, 0.0, 480)[:, None]
    sf.write(root / (key + '.wav'), buf * level, rate, subtype='PCM_24')
    return dict(take=key, peak=round(peak, 4), level=round(level, 4), events=rows, lua_reference_only=clip['lua'])


for i, c in enumerate(plan['clips']):
    events.append(render(c, i))

(root / 'Events.json').write_text(
    json.dumps(
        dict(
            rate=rate,
            events=events,
            missing=unresolved,
            rule='Original MDL 5004 layers + SWEP trigger on fire_pre + project approved S_DW715_Fire_Recorded.wav on fire/fire_ads.',
        ),
        indent=2,
        ensure_ascii=False,
    ),
    encoding='utf8',
)
print('WAV', len(events), 'unresolved source cues', unresolved, flush=True)
if unresolved:
    raise SystemExit(1)
