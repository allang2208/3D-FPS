"""CandleHusk R1. Local Foley sketches for selection, never loads or writes game packages."""
from pathlib import Path
import argparse
import hashlib
import json
import math
import random
import wave

import numpy as np
import soundfile as sf
from scipy import signal

ROOT = Path(__file__).resolve().parents[3]
BATCH = "Audition_R1_20261229"
RATE = 48000
SEED = 291215
# Contact markers, in seconds relative to ActionCue. Body strikes are separate assets.
TIMES = {"Sweep": [.38], "Double": [.38, .81], "Charge": [.42, .68, .95, 1.22, 1.48],
         "OrbCast": [.78]}
SCENES = [("Idle", "待机", 0.), ("Walk", "巡逻", 3.75), ("Alert", "警觉", 6.25),
          ("Chase", "追击", 7.35), ("Sweep", "横扫", 9.05), ("Double", "二连刺", 10.55),
          ("Charge", "冲刺五连刺", 12.4), ("Orb", "冷蓝法球", 14.85),
          ("Hurt", "受击", 17.45), ("Death", "死亡与烛台落地", 18.95)]
LENGTH = 22.20
NAMES = ["锻铁巡卫", "幽蓝烛息", "破钟余响", "锈蚀刑具"]
SOURCES = {}
DATA = {}
FILES = {}
METRICS = []
EDITS = {}
N = lambda t: int(round(t * RATE))
db = lambda x: 10.0 ** (x / 20.)
logdb = lambda x: round(20 * math.log10(max(1e-10, float(x))), 2)


def libraries(base):
    monsters = base / "ArtProduction/SourceAssets/Monsters"
    cc = ROOT / "SourceAssets/HeavyArmorFoley20261201"
    licenses = json.loads((cc / "provenance.json").read_text(encoding="utf-8-sig"))["sources"]
    for p in (cc / "CC0_Wav48k").glob("*.wav"):
        key, fsid = p.stem.rsplit("_fs", 1)
        detail = next((s for s in licenses if str(s["freesound_id"]) == fsid), None)
        FILES[key] = (p, "SourceAssets/HeavyArmorFoley20261201/CC0_Wav48k/" + p.name, detail)
    lord = monsters / "ObeliskCourtLords"
    widow = lord / "ShadowWidow/Combat_V3_20261220"
    hart = monsters / "AshenHornbearer/Audio/RawPool"
    origins = {Path(k["wav"]).name: k["asset"] for k in
               json.loads((hart/"raw_pool_manifest.json").read_text(encoding="utf-8-sig")) if k.get("ok")}
    for folder, keys in [
        (lord / "Loadbearer/Impact_V42_20261222/Raw",
         "ForgeHammerImpact Impact_Stone_1 Impact_Stone_2 Impact_Dirt_1 Impact_Glass_1 Impact_Glass_2 "
         "Impact_Metal_0 Impact_Metal_1 Impact_Flesh_0 S_Shield_Whoosh_01 S_TJ_EternalCore_Hum "
         "S_SupportBeam_Step01 S_SupportBeam_Step02 S_SupportBeam_Step03 S_SupportBeam_Step04 "
         "S_Bellow_BodyFall S_BriarHood_Breath Sword_Swing S_M27_CloakExit"),
        (widow / "Original", "S_StarMarrow_FlameLoop S_MeteorBurn S_FireMagicCast S_Bow_Draw"),
        (hart, "Armor_Plate_Movement_01 Sword_Swing_Heavy_01 Sword_Swing_Medium_01 "
               "Sword_Swing_Overhead_01 Wind_Howling_Storm_01")]:
        for key in keys.split():
            p = folder / (key + ".wav")
            FILES[key] = (p, p.relative_to(base).as_posix(), {
                "asset": origins.get(p.name), "license": "Existing FPSGAME project audio. Internal audition only. No standalone redistribution clearance inferred."})


def read(key, start=0., dur=1.):
    p, ref, origin = FILES[key]
    if key not in SOURCES:
        SOURCES[key] = dict(source=ref, sha256=hashlib.sha256(p.read_bytes()).hexdigest(), rights=origin)
    if key not in DATA:
        try:
            x, sr = sf.read(p, dtype="float32", always_2d=True)
        except sf.LibsndfileError:
            # Some UE PCM exports carry a nonstandard LIST length before the data chunk.
            with wave.open(str(p)) as stream:
                if stream.getsampwidth() != 2:
                    raise
                sr = stream.getframerate()
                x = np.frombuffer(stream.readframes(stream.getnframes()), "<i2").astype("f")
                x = x.reshape(-1, stream.getnchannels()) / 32768.
        x = x.mean(axis=1)
        if sr != RATE:
            x = signal.resample_poly(x, RATE, sr)
        DATA[key] = x
    return DATA[key][N(start):N(start+dur)].astype(float)


def tone(x, low, high):
    return signal.sosfilt(signal.butter(2, [low, high], "bandpass", fs=RATE, output="sos"), x)


def envelope(x, attack=.002, tail=.04):
    a, b = min(len(x)//2, N(attack)), min(len(x)//2, N(tail))
    if a:
        x[:a] *= np.sin(np.linspace(0., math.pi/2, a))**2
    if b:
        x[-b:] *= np.cos(np.linspace(0., math.pi/2, b))**2
    return x


def active(x):
    power = np.pad(x*x, (0, (-len(x)) % 600)).reshape(-1, 600).mean(axis=1)
    return math.sqrt(max(1e-13, float(np.mean(power[power >= power.max()*.008]))))


def add(y, at, x, gain=1.):
    i = N(at)
    a, b = max(i, 0), min(len(y), i+len(x))
    if b > a:
        y[a:b] += x[a-i:b-i] * gain


def match(x, level):
    p = max(1e-8, np.max(np.abs(x)))
    return x * min(db(level) / active(x), db(-1.6)/p)


def cast_iron(x, root, decay):
    # Damped, non-harmonic resonances excited by the actual recorded blow or scrape.
    out = np.zeros(len(x)+N(decay))
    for multiple, gain, sustain in [(1., .86, .83), (1.53, .47, .49), (2.84, .43, .74),
                                     (4.16, .24, .31), (6.29, .12, .28), (9.76, .08, .17)]:
        f = root * multiple
        b, a = signal.iirpeak(f, max(3, math.pi*f*decay*sustain/5.8), fs=RATE)
        z = signal.lfilter(b, a, np.pad(x, (0, N(decay))))
        out += z * gain / (np.max(np.abs(z))+1e-6)
    return envelope(out, .001, .08)


class Part:
    def __init__(self, seconds, style):
        self.x = np.zeros(N(seconds))
        self.style = style
        self.edits = []

    def layer(self, key, at, level, rate=1., start=0., dur=1., lo=55, hi=14500,
              attack=.002, tail=.055, reverse=False, ring=None, stretch=None):
        x = read(key, start, dur)
        if len(x) < 4:
            raise ValueError((key, start, dur))
        if reverse:
            x = x[::-1]
        if rate != 1. or stretch:
            x = signal.resample(x, N(stretch) if stretch else round(len(x)/rate))
        x = envelope(tone(x, lo, hi), attack, tail)
        if ring:
            x = cast_iron(x, *ring)
        add(self.x, at, x, db(level) / active(x))
        self.edits.append([key, at, level, rate, start, dur, lo, hi, attack, tail, reverse, ring, stretch])

    def mix(self, level, end=.065, loop=False):
        x = tone(self.x, 46, 17500)
        if loop:
            # Fold the head into the extension to keep the first sample on a running waveform.
            k = N(.65)
            u = np.linspace(0, math.pi/2, k)
            x[:k] = x[:k]*np.sin(u) + x[-k:]*np.cos(u)
            x = x[:-k]
        else:
            x = envelope(x, .00085, end)
        # Gentle rounding controls the joint transient from layered metal onsets.
        x = x / active(x)
        x = 3.3*np.tanh(x/3.3)
        return match(x, level)


def detail(x):
    p = float(np.max(np.abs(x)))
    spectrum = np.abs(np.fft.rfft(x))**2
    return dict(seconds=round(len(x)/RATE, 5), peak_dbfs=logdb(p),
                rms_dbfs=logdb(np.sqrt(np.mean(x*x))), active_dbfs=logdb(active(x)),
                lead_ms=round(np.argmax(np.abs(x) > max(db(-55), p*.01))/48, 2),
                onset_ms=round(np.argmax(np.abs(x) > p*.12)/48, 2),
                high_6k_percent=round(100*float(spectrum[round(len(x)/8):].sum()/spectrum.sum()), 2))


def write(path, audio):
    path.parent.mkdir(parents=True, exist_ok=True)
    sf.write(path, audio, RATE, subtype="PCM_24")
    METRICS.append(dict(file=path.name, **detail(audio)))


# The reference points below are individual events within long CC0 location recordings.
HARD = [13.61, 32.95, 38.83, 26.36]
CLINK = [66.62, 123.19, 53.74, 104.01]
STRAP = [3.71, .47, 12.61, 9.57]
MAIL = [7.01, 31.88, 3.44, 27.44]
CLANK = [12.16, 13.82, .67, 4.19]


def joint(p, t, vol, idx, speed=1.):
    i = idx % 4
    lay = p.layer
    if p.style == 0:
        lay("plate_hinge_clank", t-.025, vol, .79*speed, HARD[i]-.024, .22, 120, 9800)
        lay("armour_straps", t+.023, vol-5, .92*speed, STRAP[i]-.065, .23, 230, 11000)
        lay("metal_clanks_rs", t+.038, vol-7, .77*speed, CLANK[i]-.018, .19, 160, 6200)
    elif p.style == 1:
        lay("armour_straps", t-.05, vol-3, .70*speed, STRAP[i]-.05, .18, 210, 4900)
        lay("armor_chinks", t, vol-8, 1.18*speed, CLINK[i]-.015, .26, 800, 10000)
        lay("S_StarMarrow_FlameLoop", t-.09, vol-4, .86*speed, .6+i*.47, .31, 310, 11200, .066, .15)
    elif p.style == 2:
        lay("armor_chinks", t-.018, vol-2, .93*speed, CLINK[i]-.018, .20, 240, 12200)
        lay("metal_clanks_rs", t+.012, vol-5, .89*speed, CLANK[i]-.018, .18, 250, 7100)
        lay("Impact_Metal_1", t+.007, vol-8, .94, 0., .048, ring=(357*speed, .42))
    else:
        lay("short_rusty_scr", t-.063, vol-2, .65*speed, 0, .14, 280, 7000)
        lay("heavy_armour", t-.012, vol, .84*speed, [82.69, 81.33, 80., 47.57][i], .27, 68, 5700)
        lay("chainmail_metal", t+.04, vol-4, .90*speed, MAIL[i]-.016, .21, 470, 9200)


def voice(p, at, size, level, release=False):
    # Four distinct air cavities: sealed iron, hollow wax, fractured bronze, strained hinge.
    lay, style = p.layer, p.style
    if style == 0:
        lay("Armor_Plate_Movement_01", at, level-4, .65, .443, .41, 120, 7400, .018, .14)
        lay("S_Bow_Draw", at, level, .74, .32, .85, 120, 4300, .032, .14, release, stretch=size)
        lay("Impact_Metal_0", at+.035, level-4, .73, 0., .085, ring=(123, size*.89))
    elif style == 1:
        lay("S_BriarHood_Breath", at, level, .9, .10, 1.69, 210, 9300, .085, .21, not release, stretch=size)
        lay("Wind_Howling_Storm_01", at, level-6, .55, 18.5, 1.65, 155, 1600, .12, .32, stretch=size)
        lay("S_StarMarrow_FlameLoop", at+.04, level-4, 1., .68, 1.34, 1150, 13500, .075, .20, stretch=size)
    elif style == 2:
        lay("metal_scrape_clt", at, level-4, .8, 1.52, .56, 255, 7300, .055, .18, not release, stretch=size*.78)
        lay("ForgeHammerImpact", at+.06, level-1, .89, .137, .118, 115, 6500, ring=(236, size*1.06))
        lay("Impact_Glass_2", at+.135, level-8, .82, 0, .05, ring=(467, size*.55))
    else:
        lay("metal_scrape_4", at, level-2, .60, .66, 1.14, 150, 5700, .035, .13, release, stretch=size)
        lay("metal_scrape_clt", at+.045, level-4, .52, 9.41, .76, 120, 8000, .026, .17, stretch=size*.84)
        lay("S_Bow_Draw", at, level-5, .48, .73, .62, 110, 3600, .02, .12, True, stretch=size*.76)


def swipe(p, marker, index, heavy, sweep=False):
    # Power peak leads the contact window. There is no target or wound sound in this stem.
    lay = p.layer
    s = p.style
    rate = [.95, 1.08, 1.01, .87][s] * [1., 1.057, 1.105, .98, .92][index]
    level = 0 if heavy else [-3.2, -3.8, -2.7, -3.1][index]
    if heavy:
        key = "Sword_Swing_Overhead_01" if sweep else "Sword_Swing_Heavy_01"
        speed = rate*(.81 if sweep else 1.14)
        lay(key, marker-.022-(.22 if sweep else .244)/speed, level, speed, 0., .67, 62, 12800, .04, .145)
        lay("S_Shield_Whoosh_01", marker-.025-.12/(rate*.77), level-3, rate*.77, 0, .286, 65, 4800)
    else:
        key = "Sword_Swing" if index % 2 else "Sword_Swing_Medium_01"
        early = .052 if index % 2 else .082
        lay(key, marker-.022-early/rate, level, rate, 0, .23, 90, 12600, .008, .06)
        lay("S_Shield_Whoosh_01", marker-.038-.122/rate, level-4, rate, 0., .26, 80, 4200)
    joint(p, marker+.014, level-6, index+2, 1.14 if not heavy else .92)
    if s == 0:
        lay("armour_straps", marker-.145, level-7, .96, STRAP[index%4]-.055, .21, 180, 7100)
    elif s == 1:
        lay("S_MeteorBurn", marker-.16, level-2, 1.10, .28+index*.2, .4, 130, 10200, .101, .165)
        lay("S_M27_CloakExit", marker-.062, level-8, 1.3 if not heavy else .8, 0., .32, 450, 12600)
    elif s == 2:
        lay("metal_scrape_clt", marker-.098, level-6, .9, 7.62, .14, 220, 8700,
            .017, .04, ring=(248 if heavy else 391, .58 if heavy else .21))
    else:
        lay("metal_scrape_4", marker-.121, level-4, .84, [1.2, 5.25, 2.75, .88, 1.50][index],
            .26, 210, 6800, .028, .074)


def parts_for(s):
    parts = {}
    def store(name, p, level, end=.065, loop=False):
        parts[name] = p.mix(level, end, loop)
        EDITS["ABCD"[s]+"_"+name] = dict(layers=p.edits, active_target=level, loop=loop)

    p = Part(5.65, s)
    p.layer("S_StarMarrow_FlameLoop", 0, [-6, 0, -7, -8][s], [.96, .82, 1.10, .75][s], .45, 7.2, 280, 13050)
    p.layer("Wind_Howling_Storm_01", 0, -10, [.52, .72, .9, .62][s], 10., 8.2, 88, 1390)
    if s in (1, 2):
        p.layer("S_TJ_EternalCore_Hum", .23, -13, .67, .01, 3.16, 68, 580, .53, .62)
    voice(p, .76, [1.11, 2.14, 1.65, 1.54][s], -1)
    joint(p, 1.36, -5, 2, .79)
    joint(p, 2.94, -3, 1, .89)
    voice(p, 3.3, 1.34, -5, True)
    store("Idle", p, -24, loop=True)

    for run in (False, True):
        for i in range(4):
            p = Part(.48 if run else .67, s)
            speed = [1., 1.065, .96, 1.02][i]*(1.15 if run else 1.)
            p.layer("S_SupportBeam_Step0"+str(i+1), 0., 0., [1.18, 1.27, 1.13, 1.02][s]*speed, 0, .32, 55, 2800)
            p.layer("Impact_Stone_"+str(1+i%2), .014, -4, speed*.82, 0., .173, 105, 8500)
            p.layer("Impact_Dirt_1", .033, -10, speed*.82, 0., .11, 190, 9200)
            joint(p, .048 if run else .068, -3, i, speed)
            if i%2 == 0:
                p.layer("chainmail_bag", .116, -10, .9*speed, 3.23+i*2, .24, 350, 7800)
            store(("Run" if run else "Step")+str(i+1), p, -18.5 if run else -20., .075)
    p = Part(1.32, s)
    voice(p, 0., .92, 0)
    joint(p, .139, -3, 3)
    p.layer("S_MeteorBurn", .006, -6, .82, .32, .68, 86, 3800, .12, .24, True)
    p.layer("Impact_Metal_0", .25, -5, .93, 0., .21, ring=([156, 323, 258, 104][s], .71))
    store("Alert", p, -17.6, .17)

    for name, seconds in [("Sweep", 1.5), ("Double", 1.75), ("Charge", 2.25)]:
        p = Part(seconds, s)
        joint(p, .055, -7, 1, .84)
        p.layer("S_Bow_Draw", .026, -10, .98, .403, .25, 290, 4800, .022, .086)
        if name == "Charge":
            p.layer("S_MeteorBurn", .05, -11, .88, .2, 1.46, 85, 3600, .25, .23)
            p.layer("armour_straps", 1.64, -10, .86, 3.5, .44, 250, 4700)
        elif name == "Double":
            p.layer("Armor_Plate_Movement_01", .46, -7.5, 1.05, .44, .24, 160, 6300, .014, .072, True)
        for i, t in enumerate(TIMES[name]):
            swipe(p, t, i, i == len(TIMES[name])-1, name == "Sweep")
        joint(p, TIMES[name][-1]+.295, -11, 3, .86)
        store(name, p, -16.7, .12)

    # Independent samples for actual target contact. Audition reels demonstrate the final strike only.
    for i in range(2):
        p = Part(.36, s)
        p.layer("Impact_Flesh_0", 0., 0., [1.11, .84][i], 0., .12, 60, 7600)
        p.layer("Impact_Dirt_1", .009, -6, .83, 0., .12, 110, 5800)
        p.layer("armour_straps", .008, -7, .86, STRAP[s]-.022, .25, 220, 9200)
        store(["Touch", "HeavyTouch"][i], p, -16.5-i*.5)
    p = Part(1.46, s)
    p.layer("S_TJ_EternalCore_Hum", 0., -7, [.84, 1.02, 1.16, .69][s], .5, .99, 100, 4600, .14, .14, stretch=.82)
    p.layer("S_FireMagicCast", .055, -3, 1., .06, .86, 130, 9200, .05, .08, True, stretch=.788)
    p.layer("metal_scrape_clt", .31, -8, .89, 1.74, .48, 390, 6800, .032, .086, True, stretch=.49)
    p.layer("S_M27_CloakExit", .777, 0., [.89, 1.16, 1.29, .72][s], 0., .376, 72, 11900)
    p.layer("Sword_Swing_Medium_01", .703, -4, .95, 0., .28, 92, 7200)
    p.layer("Impact_Glass_2", .78, -5., .72, 0., .103, ring=([268, 418, 551, 221][s], .54))
    store("OrbCast", p, -17.75, .105)
    p = Part(1.45, s)
    p.layer("S_StarMarrow_FlameLoop", 0, -2, 1.22, 1.56, 2.1, 250, 9200)
    p.layer("S_TJ_EternalCore_Hum", 0, -3, [.87, 1.13, 1.33, .76][s], .33, 2.5, 100, 1950)
    store("OrbFlight", p, -22, loop=True)
    p = Part(1.07, s)
    p.layer("Impact_Glass_1", 0, 0, .76, 0, .24, 250, 12900)
    p.layer("Impact_Stone_2", 0., 0., .60, 0, .18, 52, 4000)
    p.layer("Impact_Glass_2", .014, -5, .81, 0, .135, ring=([208, 371, 462, 174][s], .71))
    p.layer("S_MeteorBurn", .014, -5, 1.3, .64, .87, 140, 8000, .021, .35)
    for k in range(4):
        p.layer("Impact_Glass_2", [.063, .099, .17, .285][k], -9-k*2, 1.10+k*.14, 0, .15, 1200, 14500)
    store("OrbBreak", p, -16.35, .13)

    for i in range(2):
        p = Part(.82, s)
        p.layer("Impact_Metal_"+str(i), 0., 0., [.79, .91, 1.16, .66][s], 0, .26, 80, 10400)
        p.layer("Impact_Dirt_1", .003, -4, .67, 0, .11, 56, 2200)
        joint(p, .038, -5, i+1, 1.05)
        if s == 1:
            p.layer("S_BriarHood_Breath", .014, -5, 1.13, .57+i*.51, .67, 300, 8500, .031, .236)
        elif s == 2:
            p.layer("ForgeHammerImpact", .003, -4., .9, .15, .08, ring=(295+i*8,.65))
        elif s == 3:
            p.layer("short_rusty_scr", .021, -3, .48, 0., .15, 180, 5600)
        else:
            p.layer("Armor_Plate_Movement_01", .008, -4, .8+i*.13, .45, .48, 145, 7150)
        store("Hurt"+str(i+1), p, -17., .081)

    p = Part(2.53, s)
    voice(p, 0., 1.17, -3, True)
    joint(p, .029, -2, 1)
    p.layer("S_StarMarrow_FlameLoop", .154, -6, .66, 1.71, .83, 620, 12200, .141, .47)
    p.layer("S_Bellow_BodyFall", .73, -2, .83, 0., .54, 50, 1650)
    p.layer("removing_armour", .49, -3, .72, 4.6, 1.24, 100, 7000, .023, .241)
    p.layer("S_Shield_Whoosh_01", .379, -6, .58, 0., .289, 155, 10600)
    joint(p, 1.142, -7, 3, .75)
    p.layer("S_MeteorBurn", .89, -10, .62, 1.06, .77, 250, 7000, .046, .43)
    store("Death", p, -17.8, .32)
    p = Part(1.82, s)
    p.layer("Impact_Stone_1", .001, -2, .81, 0, .18, 75, 8200)
    p.layer("ForgeHammerImpact", 0., 0., [.69, .94, 1.05, .61][s], .149, .635, 100, 8900)
    p.layer("Impact_Metal_0", .003, -4 if s==2 else -7, .73, 0, .066, ring=([185,305,283,159][s], 1.24))
    for k, t in enumerate([.087, .156, .209, .374, .482]):
        p.layer("metal_clanks_rs", t, -4-2.6*k, [.8, 1.09, 1., .71][s]*[1.,1.24,1.11,1.17,1.03][k],
                CLANK[k%4]-.012, .24, 210, 10600)
    p.layer("metal_scrape_4", .13, -8, .83, 2.65, .53, 310, 7800, .047, .176)
    store("Drop", p, -17.5, .24)
    return parts


def reel(parts, s):
    x = np.zeros(N(LENGTH))
    def stage(t, key, change=0, duration=None, fade=.03):
        y = parts[key]
        if duration:
            y = envelope(np.resize(y, N(duration)), .032, fade)
        add(x, t, y, db(change))
    stage(0, "Idle", 1., 3.72, .19)
    stage(3.55, "Idle", -8., 2.62, .15)
    for i in range(4):
        stage(3.75+i*.625, "Step"+str(i+1), -1)
        stage(7.35+i*.3875, "Run"+str(i+1), -1)
    stage(6.25, "Alert")
    stage(9.05, "Sweep")
    stage(10.55, "Double")
    stage(12.4, "Charge")
    stage(12.4+TIMES["Charge"][-1], "HeavyTouch", -1.5)
    stage(14.85, "OrbCast")
    stage(14.85+.78, "OrbFlight", -1, .64, .047)
    stage(14.85+.78+.64, "OrbBreak")
    stage(17.45, "Hurt1", -1)
    stage(18.11, "Hurt2", -1)
    stage(18.95, "Death")
    stage(18.95+.92, "Drop", -1.2)
    # A very short, identical stone court response for auditions only. Stems stay dry.
    early = np.zeros(N(.26))
    randomizer = random.Random(SEED)
    for t, level in [(.013, .09), (.026, -.061), (.043, .043), (.065, -.029)]:
        early[N(t)] = level
    for _ in range(400):
        t = randomizer.uniform(.03,.245)
        early[N(t)] += randomizer.uniform(-.02, .02)*math.exp(-t/.075)
    x += signal.fftconvolve(tone(x, 190, 6600), early)[:len(x)]
    return match(2.1*np.tanh(x/2.1), -18.3)


def generate(base):
    libraries(base)
    source = base / "ArtProduction/SourceAssets/Monsters/CandleHusk/Audio" / BATCH
    review = base / "ArtReviews/CandleHusk/Audio" / BATCH
    source.mkdir(parents=True, exist_ok=True)
    review.mkdir(parents=True, exist_ok=True)
    comparison, grid = [], []
    for s, code in enumerate("ABCD"):
        parts = parts_for(s)
        for name, data in parts.items():
            write(source/"Candidates"/code/f"{code}_{name}.wav", data)
        tape = reel(parts, s)
        write(review/f"PREVIEW_{code}.wav", tape)
        for start, end in [(0.45,2.16),(3.75,4.96),(12.4,14.59),(19.53,21.26)]:
            comparison.extend([envelope(tape[N(start):N(end)].copy(), .009, .078), np.zeros(N(.11))])
        comparison.append(np.zeros(N(.72)))
        peaks = [int(np.max(np.abs(x))*1000) for x in np.array_split(tape, 480)]
        grid.append(dict(group=code, name=NAMES[s], data=detail(tape), stems=list(parts), peaks=peaks))
    write(review/"PREVIEW_ABCD.wav", np.concatenate(comparison))
    info = {"batch":BATCH, "stage":"audition_only", "authoring":"Deterministic local recording edits and excited resonances",
            "model":None, "seed":SEED, "sources":SOURCES, "rate":RATE, "format":"PCM_24 mono",
            "edits":EDITS, "layer_fields":"key,at,level,rate,start,duration,low,high,attack,tail,reverse,ring,stretch",
            "times":TIMES, "scenes":SCENES, "preview_only":{"contact":"Charge 5","flight_sec":.64,
            "ground_after_death_sec":.92,"steps":"Walk 0.625 / Run 0.3875 are examples, not gameplay timers"},
            "script_sha256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    (source/"provenance.json").write_text(json.dumps(info,ensure_ascii=False,indent=2), encoding="utf-8")
    (source/"manifest.json").write_text(json.dumps(METRICS,ensure_ascii=False,indent=2), encoding="utf-8")
    (review/"metrics.json").write_text(json.dumps(grid,ensure_ascii=False,indent=2), encoding="utf-8")
    template = Path(__file__).with_name("candlehusk_audition.html").read_text(encoding="utf-8")
    chart = json.dumps({"marks":SCENES,"sets":grid,"duration":LENGTH,"batch":BATCH},ensure_ascii=False)
    (review/"index.html").write_text(template.replace("/*DATA*/",chart),encoding="utf-8")
    print(json.dumps([{"group":e["group"],"stems":len(e["stems"]),**e["data"]} for e in grid]+[METRICS[-1]]))
    print("source",source,"review",review)


if __name__ == "__main__":
    args = argparse.ArgumentParser()
    args.add_argument("--data-root", required=True, type=Path)
    generate(args.parse_args().data_root.resolve())
