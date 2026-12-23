"""Read-only in-place decode of MW22 Expedite 12 (mg_iw9_mike1014, vm_mike1014.mdl, GMA 3582884045)
into local bone tracks, embedded MDL QC sound events, sound script mappings, and VVD bounds.
Zero archive mutation or Lua execution."""
from pathlib import Path
from math import sqrt
import binascii, hashlib, json, os, re, struct
import numpy as np
from scipy.spatial.transform import Rotation

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
WORK = PROJECT / "Work" / HERE.name
NATIVE = WORK / "Native"
WORK.mkdir(parents=True, exist_ok=True)
NATIVE.mkdir(parents=True, exist_ok=True)

GMA_MAIN = Path(os.environ.get("FPS_GMOD_MW22_SHOTGUNS", r"E:\SteamLibrary\steamapps\workshop\content\4000\3582884045\gmpublisher.gma"))
GMA_SHARED = Path(os.environ.get("FPS_GMOD_MW22_SHARED", r"E:\SteamLibrary\steamapps\workshop\content\4000\3529121373\gmpublisher.gma"))
GMA_MWBASE = Path(os.environ.get("FPS_GMOD_MWBASE", r"E:\SteamLibrary\steamapps\workshop\content\4000\2459720887\gmpublisher.gma"))

MDL_PATH = "models/easy/mw/weapons/vm_mike1014.mdl"
VVD_PATH = "models/easy/mw/weapons/vm_mike1014.vvd"
SND_LUA = "lua/weapons/mg_base/modules/sounds/weapon_iw9_sh_mike1014_plr.all.lua"
ANIM_LUA = "lua/weapons/mg_iw9_mike1014/animations.lua"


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
        attachments.append(dict(
            index=a + 1, name=name_at(p, 0), bone=I(p + 8),
            bone_name=names[I(p + 8)], local=list(read("12f", p + 12)),
        ))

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

        np.savez_compressed(NATIVE / f"anim_{desc_idx:03d}.npz", p=P.astype("f4"), q=Q.astype("f4"))
        return dict(
            index=desc_idx, name=aname, fps=round(fps, 4), flags=flags,
            additive=additive, frames=count,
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
        np.save(NATIVE / f"weights_{i:03d}.npy", weights)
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
                events.append(dict(cycle=round(ecyc, 5), code=ecode, type=etype, options=eopt))
        seq_meta[sname] = dict(
            index=i, name=sname, flags=flags, grid=[g0, g1], params=[p0, p1],
            anim_indices=aids, layers=layers, events=events,
            nonzero_weights=int((weights > 0).sum()),
        )

    # Parse sound aliases from weapon_iw9_sh_mike1014_plr.all.lua
    sound_aliases = {}
    stxt = read_member(GMA_MAIN, entries_main, base_main, SND_LUA).decode("utf8", "replace")
    for m in re.finditer(r"sound\.Add\(\s*\{(.*?)\}\s*\)", stxt, re.S):
        blk = m.group(1)
        nm = re.search(r'name\s*=\s*"([^"]+)"', blk)
        if not nm:
            continue
        alias = nm.group(1)
        sfiles = [s.lstrip("^").lower() for s in re.findall(r'"([^"]+\.(?:ogg|wav|mp3))"', blk)]
        sound_aliases[alias] = ["sound/" + f for f in sfiles]

    # Parse VVD vertex bounds grouped by dominant bone
    vvd = read_member(GMA_MAIN, entries_main, base_main, VVD_PATH)
    num_verts = struct.unpack_from("<i", vvd, 16)[0]
    vdata_off = struct.unpack_from("<i", vvd, 52)[0]
    bone_vpos = {}
    for vi in range(num_verts):
        vo = vdata_off + vi * 48
        w0, w1, w2, b0, b1, b2, nb_v = struct.unpack_from("<3f4B", vvd, vo)
        px, py, pz = struct.unpack_from("<3f", vvd, vo + 16)
        bdom = b0 if (w0 >= w1 and w0 >= w2) else (b1 if w1 >= w2 else b2)
        if 0 <= bdom < nbones:
            bone_vpos.setdefault(names[bdom], []).append((px, py, pz))
    vvd_bounds = {}
    for bn, pts in bone_vpos.items():
        arr = np.array(pts, dtype="d")
        vvd_bounds[bn] = dict(
            count=len(pts),
            min=np.round(arr.min(0), 4).tolist(),
            max=np.round(arr.max(0), 4).tolist(),
            center=np.round(arr.mean(0), 4).tolist(),
        )

    m_snds = sorted(k for k in entries_main if "mike1014" in k and k.endswith(".ogg"))
    out = dict(
        package=str(GMA_MAIN), title=meta_main["title"],
        model=MDL_PATH, snd_lua=SND_LUA, model_sha256=sha256, version=49,
        bone_count=nbones, names=names, orig_names=orig_names, parents=parents,
        rest_pos=rest_pos.tolist(), rest_quat=rest_quat.tolist(),
        attachments=attachments, anims=anim_meta, sequences=seq_meta,
        sound_aliases=sound_aliases, mike1014_sounds=m_snds, vvd_bounds=vvd_bounds,
    )
    (WORK / "source.json").write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf8")

    # Quick kinematic probe of key mechanical bones and super_sprint hand separation!
    def fk_seq(seq_name):
        sm = seq_meta[seq_name]
        ai = sm["anim_indices"][0]
        d = np.load(NATIVE / f"anim_{ai:03d}.npz")
        P, Q = d["p"].astype("d"), d["q"].astype("d")
        T = len(P)
        G = np.zeros((T, nbones, 4, 4), dtype="d")
        G[:, :, 3, 3] = 1.0
        for j in range(nbones):
            L = np.zeros((T, 4, 4), dtype="d")
            L[:, 3, 3] = 1.0
            L[:, :3, 3] = P[:, j]
            L[:, :3, :3] = Rotation.from_quat(Q[:, j]).as_matrix()
            p = parents[j]
            G[:, j] = L if p < 0 else np.einsum("tij,tjk->tik", G[:, p], L)
        return G, anim_meta[ai]

    idx = {n: i for i, n in enumerate(names)}
    print(f"INGEST_OK mdl={MDL_PATH} sha={sha256[:12]} bones={nbones} anims={nanim} seqs={nseq} aliases={len(sound_aliases)} oggs={len(m_snds)}")
    for sn in ("idle", "draw_first", "fire", "fire_last", "reload_empty_chamber_fast", "reload_empty_start_fast", "reload_start", "reload_loop", "reload_end", "super_sprint_loop", "inspect"):
        if sn not in seq_meta:
            continue
        G, am = fk_seq(sn)
        G_gun = G[:, idx["j_gun"]]
        G_inv = np.linalg.inv(G_gun)
        hl_in_gun = (G_inv @ G[:, idx["j_wrist_le"]])[:, :3, 3] * 2.54  # Source inches -> cm
        hr_in_gun = (G_inv @ G[:, idx["j_wrist_ri"]])[:, :3, 3] * 2.54
        bolt_in_gun = (G_inv @ G[:, idx["j_bolt"]])[:, :3, 3] * 2.54
        rel_in_gun = (G_inv @ G[:, idx["j_action_release"]])[:, :3, 3] * 2.54 if "j_action_release" in idx else np.zeros((len(G), 3))
        load_in_gun = (G_inv @ G[:, idx["j_loadingport_carrier"]])[:, :3, 3] * 2.54 if "j_loadingport_carrier" in idx else np.zeros((len(G), 3))
        print(f"  {sn:26s} fr={am['frames']:3d} dur={am['duration']:5.2f}s add={str(am['additive']):5s} | "
              f"hl_span={np.round(np.ptp(hl_in_gun, 0),1).tolist()} bolt_span={np.round(np.ptp(bolt_in_gun, 0),1).tolist()} "
              f"rel_span={np.round(np.ptp(rel_in_gun, 0),1).tolist()} load_span={np.round(np.ptp(load_in_gun, 0),1).tolist()}")


if __name__ == "__main__":
    decode_mdl()
