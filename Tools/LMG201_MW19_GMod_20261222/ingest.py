"""Read-only in-place multi-source decode for QJB-201 Wave 2 (GMA 3258297368):
  1. Primary LMG source: models/weapons/cod2019/c_lmg_finn.mdl (MW19 FiNN LMG — compact no-carry-handle LMG,
     short forward feed cover j_receiverlid, folding charging handle j_charginghandle, bottom soft belt pouch j_mag1/2 + 11-cell belt)
  2. Mag & 75-rd Drum source: models/weapons/cod2019/c_rif_ak47.mdl (MW19 AK-47 — bottom curved mag & 75-rd circular drum reloads)
No archive extraction, Lua execution, or UE Content modification."""
from pathlib import Path
from math import sqrt
import binascii, hashlib, json, os, re, struct
import numpy as np
from scipy.spatial.transform import Rotation

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
WORK = PROJECT / "Work" / HERE.name
WORK.mkdir(parents=True, exist_ok=True)

GMA_MAIN = Path(os.environ.get("FPS_GMOD_ARC9_MW19", r"E:\SteamLibrary\steamapps\workshop\content\4000\3258297368\gmpublisher.gma"))
GMA_SHARED = Path(os.environ.get("FPS_GMOD_ARC9_MW19_SHARED", r"E:\SteamLibrary\steamapps\workshop\content\4000\3258299652\gmpublisher.gma"))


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


def decode_one_mdl(tag, mdl_path, vvd_path, lua_path, default_snd_prefix, entries_main, base_main, entries_shared, meta_main, only_seqs=None):
    out_dir = WORK / tag
    nat_dir = out_dir / "native"
    nat_dir.mkdir(parents=True, exist_ok=True)

    b = read_member(GMA_MAIN, entries_main, base_main, mdl_path)
    sha256 = hashlib.sha256(b).hexdigest()

    def read(fmt, p): return struct.unpack_from("<" + fmt, b, p)
    def I(p): return read("i", p)[0]
    def H(p): return read("H", p)[0]
    def F(p): return read("f", p)[0]
    def name_at(p, k):
        off = I(p + k)
        if not off: return ""
        q = p + off
        return b[q:b.index(b"\0", q)].decode("ascii", "replace")

    assert b[:4] == b"IDST" and I(4) == 49
    nbones, boneidx = I(156), I(160)
    nanim, animidx = I(180), I(184)
    nseq, seqidx = I(188), I(192)
    natt, attidx = I(240), I(244)

    bones = [boneidx + j * 216 for j in range(nbones)]
    names = [name_at(p, 0).lower() for p in bones]
    orig_names = [name_at(p, 0) for p in bones]
    parents = [I(p + 4) for p in bones]
    rest_pos = np.array([read("3f", p + 32) for p in bones], dtype="d")
    rest_quat = np.array([read("4f", p + 44) for p in bones], dtype="d")
    rest_euler = np.array([read("3f", p + 60) for p in bones], dtype="d")
    pos_scale = np.array([read("3f", p + 72) for p in bones], dtype="d")
    rot_scale = np.array([read("3f", p + 84) for p in bones], dtype="d")

    def rle_at(vec, c, i):
        relative = H(vec + c * 2)
        if not relative: return 0
        p = vec + relative
        while True:
            items, span = read("BB", p)
            if not 0 < items <= span:
                raise ValueError("Invalid RLE run")
            if i < span:
                return read("h", p + 2 * min(i + 1, items))[0]
            i -= span
            p += 2 * (items + 1)

    seq_meta = {}
    needed_anims = set()
    for i in range(nseq):
        q = seqidx + i * 212
        sname = name_at(q, 4)
        flags = I(q + 12)
        g0, g1 = I(q + 68), I(q + 72)
        animidxidx = I(q + 60)
        aids = [H(q + animidxidx + 2 * k) for k in range(g0 * g1)]
        p0, p1 = I(q + 76), I(q + 80)
        weights = np.frombuffer(b, "<f4", nbones, q + I(q + 156)).copy()
        if only_seqs is None or sname in only_seqs:
            np.save(nat_dir / f"weights_{i:02d}.npy", weights)
            needed_anims.update(aids)
        seq_meta[sname] = dict(index=i, name=sname, flags=flags, grid=[g0, g1], params=[p0, p1], anim_indices=aids, nonzero_weights=int((weights > 0).sum()))

    def decode_animdesc(desc_idx):
        desc = animidx + desc_idx * 100
        aname = name_at(desc, 4)
        fps = F(desc + 8)
        flags = I(desc + 12)
        count = I(desc + 16)
        ablock = I(desc + 52)
        stride = I(desc + 84)
        additive = bool(flags & 4)
        rec = dict(index=desc_idx, name=aname, fps=round(fps, 4), flags=flags, additive=additive, frames=count,
                   duration=round((count - 1) / fps, 6) if fps else 0.0)
        if (only_seqs is not None and desc_idx not in needed_anims) or ablock != 0:
            return rec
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
                    bits = read("Q", q)[0]; q += 8
                    v = [(((bits >> d) & 2097151) - 1048576) / 1048576.5 for d in (0, 21, 42)]
                    quat = (*v, (1 - 2 * (bits >> 63)) * sqrt(max(0.0, 1.0 - (v[0]*v[0] + v[1]*v[1] + v[2]*v[2]))))
                if fl & 2:
                    x16, y16, z16 = read("HHH", q); q += 6
                    vx = (x16 - 32768) / 32768.0
                    vy = (y16 - 32768) / 32768.0
                    vz = ((z16 & 0x7FFF) - 16384) / 16384.0
                    wsign = -1.0 if (z16 & 0x8000) else 1.0
                    quat = (vx, vy, vz, wsign * sqrt(max(0.0, 1.0 - (vx*vx + vy*vy + vz*vz))))
                if fl & 8:
                    base_e = (0.0, 0.0, 0.0) if is_delta else rest_euler[j]
                    e = [base_e[m] + rot_scale[j, m] * rle_at(q, m, k) for m in range(3)]
                    quat = tuple(Rotation.from_euler("xyz", e).as_quat())
                    q += 6
                if fl & 1:
                    xyz = read("3e", q); q += 6
                if fl & 4:
                    xyz = tuple(xyz[m] + pos_scale[j, m] * rle_at(q, m, k) for m in range(3))
                    q += 6
                P[sample, j] = xyz
                Q[sample, j] = quat
        if count > 1:
            dots = (Q[1:] * Q[:-1]).sum(axis=-1)
            flips = np.cumprod(np.where(dots < 0, -1.0, 1.0), axis=0)
            Q[1:] *= flips[:, :, None]
        np.savez_compressed(nat_dir / f"anim_{desc_idx:03d}.npz", p=P.astype("f4"), q=Q.astype("f4"))
        return rec

    anim_meta = [decode_animdesc(i) for i in range(nanim)]

    # Parse ARC9 Lua sound EventTables
    lua_txt = read_member(GMA_MAIN, entries_main, base_main, lua_path).decode("utf8", "replace")
    lua_sha256 = hashlib.sha256(lua_txt.encode("utf8")).hexdigest()
    path_vars = {vn: vp for vn, vp in re.findall(r'local\s+(path\w*)\s*=\s*"([^"]+)"', lua_txt)}
    lua_anims = {}
    anim_block_m = re.search(r"SWEP\.Animations\s*=\s*\{(.*?)\n\}", lua_txt, re.S)
    if anim_block_m:
        body = anim_block_m.group(1)
        for key, blk in re.findall(r'(?ms)^\s*\["([^"]+)"\]\s*=\s*\{(.*?)(?=^\s*\["|\Z)', body):
            src_m = re.search(r'Source\s*=\s*(?:"([^"]+)"|\{([^}]+)\})', blk)
            srcs = [src_m.group(1)] if (src_m and src_m.group(1)) else (re.findall(r'"([^"]+)"', src_m.group(2)) if src_m else [])
            evts = []
            for pvar, sfile, texpr in re.findall(r'\{s\s*=\s*(path\w*)\s*\.\.\s*"([^"]+)"\s*,\s*t\s*=\s*([^,}]+)', blk):
                parts = texpr.strip().split("/")
                tsec = float(parts[0]) / float(parts[1]) if len(parts) == 2 else float(parts[0])
                pref = path_vars.get(pvar, default_snd_prefix)
                full = ("sound/" + pref + sfile).lower()
                loc = "main" if full in entries_main else ("shared" if full in entries_shared else "missing")
                evts.append(dict(file=full, time=round(tsec, 6), source_gma=loc))
            lua_anims[key] = dict(sources=srcs, events=evts)

    # VVD bone bounds
    vvd = read_member(GMA_MAIN, entries_main, base_main, vvd_path)
    num_verts = struct.unpack_from("<i", vvd, 16)[0]
    vdata_off = struct.unpack_from("<i", vvd, 52)[0]
    bone_vpos = {}
    for vi in range(num_verts):
        vo = vdata_off + vi * 48
        w0, w1, w2, b0, b1, b2, _ = struct.unpack_from("<3f4B", vvd, vo)
        px, py, pz = struct.unpack_from("<3f", vvd, vo + 16)
        bdom = b0 if (w0 >= w1 and w0 >= w2) else (b1 if w1 >= w2 else b2)
        if 0 <= bdom < nbones:
            bone_vpos.setdefault(names[bdom], []).append((px, py, pz))
    vvd_bounds = {bn: dict(count=len(pts), min=np.round(np.min(pts, 0), 3).tolist(), max=np.round(np.max(pts, 0), 3).tolist(), center=np.round(np.mean(pts, 0), 3).tolist())
                  for bn, pts in bone_vpos.items()}

    out = dict(
        tag=tag, package=str(GMA_MAIN), shared_package=str(GMA_SHARED), title=meta_main["title"],
        model=mdl_path, lua=lua_path, model_sha256=sha256, lua_sha256=lua_sha256,
        bone_count=nbones, names=names, orig_names=orig_names, parents=parents,
        rest_pos=rest_pos.tolist(), rest_quat=rest_quat.tolist(),
        anims=anim_meta, sequences=seq_meta, lua_anims=lua_anims, path_vars=path_vars, vvd_bounds=vvd_bounds,
    )
    (out_dir / "source.json").write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"INGEST_OK [{tag}] mdl={mdl_path} sha={sha256[:12]} bones={nbones} decoded_anims={len(needed_anims)}/{nanim} lua_keys={len(lua_anims)}", flush=True)
    return out


def main():
    meta_main, entries_main, base_main = gma_index(GMA_MAIN)
    _, entries_shared, _ = gma_index(GMA_SHARED)

    # 1. Primary LMG source: FiNN LMG (decode all non-SAW standard LMG sequences!)
    finn_seqs = {
        "idle", "shoot1", "draw", "draw_short", "holster", "lookat01",
        "blend_walk", "blend_move", "a_jog_to_walk",
        "sprint_offset", "sprint_loop", "a_walk_to_sprint", "a_sprint_to_walk",
        "super_sprint_in", "super_sprint", "super_sprint_out", "super_sprint_loop",
        "a_walk_to_super_sprint", "a_super_sprint_to_walk",
        "bipod_in", "bipod_out", "a_landdelta",
        "melee", "melee2", "jam_fix",
        "reload", "reload_short", "reload_fast", "reload_fast_empty",
    }
    finn = decode_one_mdl(
        "finn",
        "models/weapons/cod2019/c_lmg_finn.mdl",
        "models/weapons/cod2019/c_lmg_finn.vvd",
        "lua/weapons/arc9_cod2019_lm_finn.lua",
        "weapons/cod2019/finn/",
        entries_main, base_main, entries_shared, meta_main,
        only_seqs=finn_seqs,
    )

    # 2. Secondary Mag & 75-rd Drum source: MW19 AK-47!
    ak_seqs = {
        "idle", "reload", "reload_short", "reload_drum", "reload_drum_empty",
    }
    ak = decode_one_mdl(
        "ak47",
        "models/weapons/cod2019/c_rif_ak47.mdl",
        "models/weapons/cod2019/c_rif_ak47.vvd",
        "lua/weapons/arc9_cod2019_ar_ak47.lua",
        "weapons/cod2019/ak47/",
        entries_main, base_main, entries_shared, meta_main,
        only_seqs=ak_seqs,
    )

    # Print key FiNN mechanical geometry in UE cm (+X right, +Y forward, +Z up via basis C*S)
    C = np.array([[0., -1., 0.], [1., 0., 0.], [0., 0., 1.]])
    S = 2.54
    p0 = np.load(WORK / "finn/native" / f"anim_{finn['sequences']['idle']['anim_indices'][0]:03d}.npz")
    P, Q = p0["p"][0].astype("d"), p0["q"][0].astype("d")
    pars = np.array(finn["parents"])
    W = np.tile(np.eye(4), (len(pars), 1, 1))
    W[:, :3, 3] = P
    W[:, :3, :3] = Rotation.from_quat(Q).as_matrix()
    depths = np.zeros(len(pars), int)
    for j, k in enumerate(pars):
        if k >= 0: depths[j] = depths[k] + 1
    for d in range(1, depths.max() + 1):
        idx = np.where(depths == d)[0]
        W[idx] = W[pars[idx]] @ W[idx]
    # Transform to basis (cm) relative to tag_sling
    Wb = W.copy()
    Wb[:, :3, :3] = C @ W[:, :3, :3]
    Wb[:, :3, 3] = (W[:, :3, 3] @ C.T) * S
    id_f = {n: i for i, n in enumerate(finn["names"])}
    root = Wb[id_f["tag_sling"]] @ np.block([[C.T, np.zeros((3, 1))], [np.zeros((1, 3)), np.ones((1, 1))]])
    inv_r = np.linalg.inv(root)
    print("\n--- FINN KEY BONES IN GUN-LOCAL CM (+X right, +Y fwd, +Z up) ---")
    for bn in ("j_trigger", "j_charginghandle", "j_charginghandlelever", "j_bolt", "j_receiverlid", "j_ammotray", "j_mag1", "j_mag2", "j_bullet01", "j_bullet06", "j_bullet011", "j_wrist_le", "j_wrist_ri"):
        if bn in id_f:
            rel = inv_r @ Wb[id_f[bn]]
            print(f"  {bn:24s} pos=({rel[0,3]:6.2f}, {rel[1,3]:6.2f}, {rel[2,3]:6.2f}) cm")
    print("\n--- FINN KEY SEQ DURATIONS ---")
    for sn in sorted(finn_seqs):
        if sn in finn["sequences"]:
            ai = finn["sequences"][sn]["anim_indices"][0]
            am = finn["anims"][ai]
            print(f"  finn.{sn:24s} frames={am['frames']:4d} fps={am['fps']:5.1f} dur={am['duration']:6.3f}s")
    print("\n--- AK47 MAG/DRUM DURATIONS ---")
    for sn in sorted(ak_seqs):
        if sn in ak["sequences"]:
            ai = ak["sequences"][sn]["anim_indices"][0]
            am = ak["anims"][ai]
            print(f"  ak47.{sn:24s} frames={am['frames']:4d} fps={am['fps']:5.1f} dur={am['duration']:6.3f}s")


if __name__ == "__main__":
    main()
