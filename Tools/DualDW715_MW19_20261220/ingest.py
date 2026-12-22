"""Read-only decode of ARC9 MW2019 c_akimbo_357.mdl (GMA 3258297368) into local bone tracks, audio files, and metadata."""
from pathlib import Path
from math import sqrt
import binascii
import hashlib
import json
import os
import re
import struct
import numpy as np
from scipy.spatial.transform import Rotation

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
WORK = PROJECT / "Work" / HERE.name
NATIVE = WORK / "native"
AUDIO_SRC = WORK / "Audio" / "Source"
WORK.mkdir(parents=True, exist_ok=True)
NATIVE.mkdir(parents=True, exist_ok=True)
AUDIO_SRC.mkdir(parents=True, exist_ok=True)

GMA_MAIN = Path(os.environ.get("FPS_GMOD_ARC9_MW19", r"E:\SteamLibrary\steamapps\workshop\content\4000\3258297368\gmpublisher.gma"))
GMA_SHARED = Path(os.environ.get("FPS_GMOD_ARC9_MW19_SHARED", r"E:\SteamLibrary\steamapps\workshop\content\4000\3258299652\gmpublisher.gma"))
MDL_PATH = "models/weapons/cod2019/c_akimbo_357.mdl"
VVD_PATH = "models/weapons/cod2019/c_akimbo_357.vvd"
LUA_AKIMBO = "lua/weapons/arc9_cod2019_pi_357_akimbo.lua"


def gma_index(path: Path):
    with path.open("rb") as f:
        if f.read(5) != b"GMAD\x03":
            raise ValueError(f"Expected GMA v3: {path}")
        f.seek(21)

        def s():
            buf = bytearray()
            while (c := f.read(1)) and c != b"\0":
                buf.extend(c)
            return buf.decode("utf8", "replace")

        while s():
            pass
        title, desc, author = s(), s(), s()
        version = struct.unpack("<I", f.read(4))[0]
        entries, off = {}, 0
        while struct.unpack("<I", f.read(4))[0]:
            name = s().replace("\\", "/").lower()
            sz, crc = struct.unpack("<QI", f.read(12))
            entries[name] = (off, sz, crc)
            off += sz
        base = f.tell()
    return dict(title=title, author=author, version=version, count=len(entries)), entries, base


def read_member(path: Path, entries, base: int, name: str) -> bytes:
    off, sz, crc = entries[name.lower()]
    with path.open("rb") as f:
        f.seek(base + off)
        raw = f.read(sz)
    if len(raw) != sz or (crc and binascii.crc32(raw) != crc):
        raise ValueError(f"CRC/size mismatch: {name}")
    return raw


def decode_mdl():
    meta_main, entries_main, base_main = gma_index(GMA_MAIN)
    meta_shared, entries_shared, base_shared = gma_index(GMA_SHARED)
    b = read_member(GMA_MAIN, entries_main, base_main, MDL_PATH)
    sha256 = hashlib.sha256(b).hexdigest()

    def read(fmt, p):
        return struct.unpack_from("<" + fmt, b, p)

    def I(p):
        return read("i", p)[0]

    def H(p):
        return read("H", p)[0]

    def F(p):
        return read("f", p)[0]

    def name_at(p, k):
        off = I(p + k)
        if not off:
            return ""
        q = p + off
        return b[q : b.index(b"\0", q)].decode("ascii", "replace")

    if b[:4] != b"IDST" or I(4) != 49:
        raise ValueError("Expected Source MDL v49")

    nbones, boneidx = I(156), I(160)
    nanim, animidx = I(180), I(184)
    nseq, seqidx = I(188), I(192)
    natt, attidx = I(240), I(244)
    npose, poseidx = I(300), I(304)

    bones = [boneidx + j * 216 for j in range(nbones)]
    names = [name_at(p, 0).lower() for p in bones]
    orig_names = [name_at(p, 0) for p in bones]
    parents = [I(p + 4) for p in bones]
    rest_pos = np.array([read("3f", p + 32) for p in bones], dtype="d")
    rest_quat = np.array([read("4f", p + 44) for p in bones], dtype="d")
    rest_euler = np.array([read("3f", p + 60) for p in bones], dtype="d")
    pos_scale = np.array([read("3f", p + 72) for p in bones], dtype="d")
    rot_scale = np.array([read("3f", p + 84) for p in bones], dtype="d")

    attachments = []
    for a in range(natt):
        p = attidx + a * 92
        attachments.append(
            dict(
                index=a + 1,
                name=name_at(p, 0),
                bone=I(p + 8),
                bone_name=names[I(p + 8)],
                local=list(read("12f", p + 12)),
            )
        )

    pose_params = []
    for i in range(npose):
        p = poseidx + i * 20
        pose_params.append(dict(index=i, name=name_at(p, 0), start=F(p + 8), end=F(p + 12)))

    def rle_at(vec, c, i):
        relative = H(vec + c * 2)
        if not relative:
            return 0
        p = vec + relative
        while True:
            items, span = read("BB", p)
            if not 0 < items <= span:
                raise ValueError("Invalid RLE run")
            if i < span:
                return read("h", p + 2 * min(i + 1, items))[0]
            i -= span
            p += 2 * (items + 1)

    def decode_animdesc(desc_idx):
        desc = animidx + desc_idx * 100
        aname = name_at(desc, 4)
        fps = F(desc + 8)
        flags = I(desc + 12)
        count = I(desc + 16)
        ablock = I(desc + 52)
        stride = I(desc + 84)
        additive = bool(flags & 4)
        if ablock != 0:
            raise ValueError(f"External anim block {ablock} in {aname}")

        seen = {}
        P = np.zeros((count, nbones, 3), dtype="d")
        Q = np.zeros((count, nbones, 4), dtype="d")
        for sample in range(count):
            block, k = divmod(sample, stride) if stride else (0, sample)
            if stride and count > stride and sample == count - 1:
                block, k = count // stride + 1, 0
            if block not in seen:
                p = desc + I(desc + I(desc + 80) + block * 8 + 4) if stride else desc + I(desc + 56)
                track = {}
                while True:
                    bone, fl, nextpos = read("BBH", p)
                    if fl not in (0, 1, 2, 3, 4, 5, 6, 8, 9, 12, 16, 17, 18, 19, 20, 21, 24, 25, 28, 32, 33, 36, 48, 49, 52):
                        raise ValueError(f"Unsupported pose flag {fl} in {aname}")
                    if bone != 255:
                        track[bone] = (fl, p + 4)
                    if nextpos == 0:
                        break
                    p += nextpos
                seen[block] = track
            track = seen[block]
            for j in range(nbones):
                fl, q = track.get(j, (0, 0))
                is_delta = additive or bool(fl & 16)
                xyz = (0.0, 0.0, 0.0) if is_delta else tuple(rest_pos[j])
                quat = (0.0, 0.0, 0.0, 1.0) if is_delta else tuple(rest_quat[j])
                if fl & 32:
                    bits = read("Q", q)[0]
                    q += 8
                    v = [(((bits >> d) & 2097151) - 1048576) / 1048576.5 for d in (0, 21, 42)]
                    quat = (*v, (1 - 2 * (bits >> 63)) * sqrt(max(0.0, 1.0 - (v[0] * v[0] + v[1] * v[1] + v[2] * v[2]))))
                if fl & 2:
                    x16, y16, z16 = read("HHH", q)
                    q += 6
                    vx = (x16 - 32768) / 32768.0
                    vy = (y16 - 32768) / 32768.0
                    vz = ((z16 & 0x7FFF) - 16384) / 16384.0
                    wsign = -1.0 if (z16 & 0x8000) else 1.0
                    quat = (vx, vy, vz, wsign * sqrt(max(0.0, 1.0 - (vx * vx + vy * vy + vz * vz))))
                if fl & 8:
                    base_e = (0.0, 0.0, 0.0) if is_delta else rest_euler[j]
                    e = [base_e[m] + rot_scale[j, m] * rle_at(q, m, k) for m in range(3)]
                    quat = tuple(Rotation.from_euler("xyz", e).as_quat())
                    q += 6
                if fl & 1:
                    xyz = read("3e", q)
                    q += 6
                if fl & 4:
                    xyz = tuple(xyz[m] + pos_scale[j, m] * rle_at(q, m, k) for m in range(3))
                    q += 6
                P[sample, j] = xyz
                Q[sample, j] = quat

        if count > 1:
            dots = (Q[1:] * Q[:-1]).sum(axis=-1)
            flips = np.cumprod(np.where(dots < 0, -1.0, 1.0), axis=0)
            Q[1:] *= flips[:, :, None]

        np.savez_compressed(NATIVE / f"anim_{desc_idx:02d}.npz", p=P.astype("f4"), q=Q.astype("f4"))
        return dict(
            index=desc_idx,
            name=aname,
            fps=round(fps, 4),
            flags=flags,
            additive=additive,
            frames=count,
            duration=round((count - 1) / fps, 6) if fps else 0.0,
        )

    anim_meta = [decode_animdesc(i) for i in range(nanim)]

    seq_meta = {}
    for i in range(nseq):
        q = seqidx + i * 212
        sname = name_at(q, 4)
        flags = I(q + 12)
        g0, g1 = I(q + 68), I(q + 72)
        animidxidx = I(q + 60)
        aids = [H(q + animidxidx + 2 * k) for k in range(g0 * g1)]
        p0, p1 = I(q + 76), I(q + 80)
        weights = np.frombuffer(b, "<f4", nbones, q + I(q + 156)).copy()
        np.save(NATIVE / f"weights_{i:02d}.npy", weights)
        nauto, autoidx = I(q + 148), I(q + 152)
        layers = []
        for k in range(nauto):
            ap = q + autoidx + k * 28
            aseq, aidx, afl = read("hhi", ap)
            win = list(read("4f", ap + 8))
            tname = name_at(seqidx + aseq * 212, 4) if 0 <= aseq < nseq else str(aseq)
            layers.append(dict(seq_index=aseq, sequence=tname, flags=afl, window=win))
        nevt, evtidx = I(q + 24), I(q + 28)
        events = []
        for k in range(nevt):
            ep = q + evtidx + k * 80
            if ep + 80 <= len(b):
                ecyc, ecode, etype = read("fii", ep)
                eopt = b[ep + 12 : ep + 76].split(b"\0", 1)[0].decode("ascii", "replace")
                events.append(dict(cycle=round(ecyc, 4), code=ecode, type=etype, options=eopt))
        seq_meta[sname] = dict(
            index=i,
            name=sname,
            flags=flags,
            grid=[g0, g1],
            params=[p0, p1],
            anim_indices=aids,
            layers=layers,
            events=events,
            nonzero_weights=int((weights > 0).sum()),
        )

    # Parse ARC9 Lua sound EventTables & extract all 36 original .357 sounds to Audio/Source/
    lua_ak = read_member(GMA_MAIN, entries_main, base_main, LUA_AKIMBO).decode("utf8", "replace")
    path_m = re.search(r'local\s+path\s*=\s*"([^"]+)"', lua_ak)
    snd_prefix = path_m.group(1) if path_m else "weapons/cod2019/357/"

    lua_anims = {}
    anim_block_m = re.search(r"SWEP\.Animations\s*=\s*\{(.*?)\n\}", lua_ak, re.S)
    if anim_block_m:
        body = anim_block_m.group(1)
        for key, blk in re.findall(r'(?ms)^\s*\["([^"]+)"\]\s*=\s*\{(.*?)(?=^\s*\["|\Z)', body):
            src_m = re.search(r'Source\s*=\s*(?:"([^"]+)"|\{([^}]+)\})', blk)
            srcs = [src_m.group(1)] if (src_m and src_m.group(1)) else (re.findall(r'"([^"]+)"', src_m.group(2)) if src_m else [])
            evts = []
            for sfile, texpr in re.findall(r'\{s\s*=\s*path\s*\.\.\s*"([^"]+)"[^}]*?t\s*=\s*([^,}]+)', blk):
                parts = texpr.strip().split("/")
                tsec = float(parts[0]) / float(parts[1]) if len(parts) == 2 else float(parts[0])
                full = ("sound/" + snd_prefix + sfile).lower()
                loc = "main" if full in entries_main else ("shared" if full in entries_shared else "missing")
                evts.append(dict(file=full, name=Path(full).name, time=round(tsec, 6), source_gma=loc))
            lua_anims[key] = dict(sources=srcs, events=evts)

    all_357_snds = sorted(k for k in entries_main if k.startswith("sound/weapons/cod2019/357/"))
    for s_entry in all_357_snds:
        raw_s = read_member(GMA_MAIN, entries_main, base_main, s_entry)
        (AUDIO_SRC / Path(s_entry).name).write_bytes(raw_s)

    out = dict(
        gma_main=str(GMA_MAIN),
        gma_main_meta=meta_main,
        mdl_path=MDL_PATH,
        mdl_sha256=sha256,
        mdl_version=49,
        bone_count=nbones,
        names=names,
        orig_names=orig_names,
        parents=parents,
        attachments=attachments,
        pose_params=pose_params,
        animdescs=anim_meta,
        sequences=seq_meta,
        lua_anims=lua_anims,
        all_357_sounds=all_357_snds,
    )
    (WORK / "source.json").write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf8")
    print(f"Decoded {nanim} animdescs, {nseq} sequences, {nbones} bones; extracted {len(all_357_snds)} .357 audio files -> {WORK}")


if __name__ == "__main__":
    decode_mdl()
