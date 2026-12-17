"""Exact Source Engine MDL v48/v49 binary skeleton & animation extractor (pure Python).

Implements the exact Valve Source SDK studio.h binary layout:
  - studiohdr_t (408 B)
  - mstudiobone_t (216 B)
  - mstudioanimdesc_t (100 B), mstudioanimsections_t (8 B)
  - mstudioanim_t (STUDIO_ANIM_RAWPOS, STUDIO_ANIM_RAWROT, STUDIO_ANIM_ANIMPOS,
    STUDIO_ANIM_ANIMROT, STUDIO_ANIM_DELTA, STUDIO_ANIM_RAWROT2 / Quaternion64)
  - mstudioanimvalue_t RLE compressed channel decoding
  - mstudioseqdesc_t (212 B) -> animindexindex lookup
  - mstudioattachment_t (92 B)
"""
import math
import struct
from pathlib import Path
import numpy as np


STUDIO_ANIM_RAWPOS = 0x01
STUDIO_ANIM_RAWROT = 0x02
STUDIO_ANIM_ANIMPOS = 0x04
STUDIO_ANIM_ANIMROT = 0x08
STUDIO_ANIM_DELTA = 0x10
STUDIO_ANIM_RAWROT2 = 0x20


def read_cstr(data: bytes, offset: int) -> str:
    if offset <= 0 or offset >= len(data):
        return ""
    end = data.find(b"\x00", offset)
    if end < 0:
        end = len(data)
    return data[offset:end].decode("utf-8", errors="replace")


def unpack_quat48(data: bytes, offset: int) -> np.ndarray:
    """Valve Quaternion48 (6 bytes -> wxyz quaternion)."""
    u0, u1, u2 = struct.unpack_from("<HHH", data, offset)
    x = (u0 - 32768.0) / 32768.0
    y = (u1 - 32768.0) / 32768.0
    z = ((u2 & 0x7FFF) - 16384.0) / 16384.0
    w_sq = max(0.0, 1.0 - x * x - y * y - z * z)
    w = math.sqrt(w_sq)
    if u2 & 0x8000:
        w = -w
    return np.array([w, x, y, z], dtype=np.float64)


def unpack_quat64(data: bytes, offset: int) -> np.ndarray:
    """Valve Quaternion64 (8 bytes: 21-bit x, 21-bit y, 21-bit z, 1-bit wneg -> wxyz)."""
    val, = struct.unpack_from("<Q", data, offset)
    ix = val & 0x1FFFFF
    iy = (val >> 21) & 0x1FFFFF
    iz = (val >> 42) & 0x1FFFFF
    wneg = (val >> 63) & 0x1
    x = (ix - 1048576.0) / 1048576.5
    y = (iy - 1048576.0) / 1048576.5
    z = (iz - 1048576.0) / 1048576.5
    w = math.sqrt(max(0.0, 1.0 - x * x - y * y - z * z))
    if wneg:
        w = -w
    return np.array([w, x, y, z], dtype=np.float64)


def unpack_vec48(data: bytes, offset: int) -> np.ndarray:
    """Valve Vector48 (3 x IEEE-754 float16)."""
    return np.frombuffer(data[offset:offset + 6], dtype=np.float16).astype(np.float64)


def euler_xyz_to_quat(rx: float, ry: float, rz: float) -> np.ndarray:
    """Source Engine RadianEuler (rot about X, then Y, then Z: Q = Qz * Qy * Qx) -> wxyz."""
    cx, sx = math.cos(rx * 0.5), math.sin(rx * 0.5)
    cy, sy = math.cos(ry * 0.5), math.sin(ry * 0.5)
    cz, sz = math.cos(rz * 0.5), math.sin(rz * 0.5)
    w = cx * cy * cz + sx * sy * sz
    x = sx * cy * cz - cx * sy * sz
    y = cx * sy * cz + sx * cy * sz
    z = cx * cy * sz - sx * sy * cz
    return np.array([w, x, y, z], dtype=np.float64)


def qmul(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    aw, ax, ay, az = a
    bw, bx, by, bz = b
    return np.array([
        aw * bw - ax * bx - ay * by - az * bz,
        aw * bx + ax * bw + ay * bz - az * by,
        aw * by - ax * bz + ay * bw + az * bx,
        aw * bz + ax * by - ay * bx + az * bw,
    ], dtype=np.float64)


def qrot(q: np.ndarray, v: np.ndarray) -> np.ndarray:
    w, x, y, z = q
    t = 2.0 * np.cross(np.array([x, y, z]), v)
    return v + w * t + np.cross(np.array([x, y, z]), t)


def decode_anim_value(data: bytes, offset: int, frame: int) -> int:
    """Decode Valve RLE mstudioanimvalue_t for a given frame index."""
    if offset <= 0 or offset >= len(data):
        return 0
    k = frame
    ptr = offset
    while True:
        valid, total = struct.unpack_from("<BB", data, ptr)
        if total == 0:
            return 0
        if k < total:
            break
        k -= total
        ptr += (valid + 1) * 2
        if ptr >= len(data):
            return 0
    if valid > k:
        val, = struct.unpack_from("<h", data, ptr + (k + 1) * 2)
        return val
    val, = struct.unpack_from("<h", data, ptr + valid * 2)
    return val


class SourceMDL:
    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.data = self.path.read_bytes()
        d = self.data
        magic, self.version, _, raw_name, self.length = struct.unpack_from("<4sii64si", d, 0)
        assert magic == b"IDST", f"Bad MDL magic {magic}"
        self.name = raw_name.split(b"\x00", 1)[0].decode("utf-8", errors="replace")

        (
            self.numbones, self.boneindex,
            _, _,
            _, _,
            self.numlocalanim, self.localanimindex,
            self.numlocalseq, self.localseqindex,
        ) = struct.unpack_from("<10i", d, 156)

        self.numlocalattachments, self.localattachmentindex = struct.unpack_from("<ii", d, 240)

        # Parse bones (mstudiobone_t = 216 bytes)
        self.bones = []
        for i in range(self.numbones):
            bo = self.boneindex + i * 216
            sznameindex, parent = struct.unpack_from("<ii", d, bo)
            pos = np.array(struct.unpack_from("<3f", d, bo + 32), dtype=np.float64)
            qx, qy, qz, qw = struct.unpack_from("<4f", d, bo + 44)
            rot = np.array(struct.unpack_from("<3f", d, bo + 60), dtype=np.float64)
            posscale = np.array(struct.unpack_from("<3f", d, bo + 72), dtype=np.float64)
            rotscale = np.array(struct.unpack_from("<3f", d, bo + 84), dtype=np.float64)
            self.bones.append(dict(
                index=i,
                name=read_cstr(d, bo + sznameindex),
                parent=parent,
                pos=pos,
                quat=np.array([qw, qx, qy, qz], dtype=np.float64),
                rot=rot,
                posscale=posscale,
                rotscale=rotscale,
            ))

        # Parse attachments (mstudioattachment_t = 92 bytes)
        self.attachments = []
        for i in range(self.numlocalattachments):
            ao = self.localattachmentindex + i * 92
            sznameindex, flags, localbone = struct.unpack_from("<iii", d, ao)
            mat = np.array(struct.unpack_from("<12f", d, ao + 12), dtype=np.float64).reshape(3, 4)
            self.attachments.append(dict(
                index=i,
                name=read_cstr(d, ao + sznameindex),
                flags=flags,
                bone=localbone,
                bone_name=self.bones[localbone]["name"] if 0 <= localbone < len(self.bones) else "",
                local_mat=mat,
            ))

        # Parse local anims (mstudioanimdesc_t = 100 bytes)
        self.anims = []
        for i in range(self.numlocalanim):
            ao = self.localanimindex + i * 100
            (
                baseptr, sznameindex, fps, flags, numframes,
                nummovements, movementindex,
                ikrulezeroframeindex,
                unused1, unused2, unused3, unused4, unused5,
                animblock, animindex,
                numikrules, ikruleindex, animblockikruleindex,
                numlocalhierarchy, localhierarchyindex,
                sectionindex, sectionframes,
            ) = struct.unpack_from("<iifiiiii5iiiiiiiiii", d, ao)
            self.anims.append(dict(
                index=i,
                offset=ao,
                name=read_cstr(d, ao + sznameindex),
                fps=fps,
                flags=flags,
                numframes=numframes,
                animblock=animblock,
                animindex=animindex,
                sectionindex=sectionindex,
                sectionframes=sectionframes,
            ))

        # Parse local sequences (mstudioseqdesc_t = 212 bytes)
        self.seqs = []
        for i in range(self.numlocalseq):
            so = self.localseqindex + i * 212
            baseptr, szlabelindex, szactivitynameindex, flags = struct.unpack_from("<iiii", d, so)
            groupsize0, groupsize1 = struct.unpack_from("<ii", d, so + 100)
            animindexindex, = struct.unpack_from("<i", d, so + 124)
            anim_ids = []
            if animindexindex != 0 and groupsize0 > 0 and groupsize1 > 0:
                cnt = groupsize0 * groupsize1
                anim_ids = list(struct.unpack_from(f"<{cnt}h", d, so + animindexindex))
            self.seqs.append(dict(
                index=i,
                name=read_cstr(d, so + szlabelindex),
                activity=read_cstr(d, so + szactivitynameindex),
                flags=flags,
                groupsize=(groupsize0, groupsize1),
                anim_ids=anim_ids,
            ))

    def _parse_anim_block(self, start_offset: int, frame: int) -> dict:
        """Read mstudioanim_t linked list at start_offset for local frame index."""
        d = self.data
        tracks = {}
        ptr = start_offset
        visited = set()
        while 0 < ptr < len(d) and ptr not in visited:
            visited.add(ptr)
            bone_idx, flags, nextoffset = struct.unpack_from("<BBh", d, ptr)
            if bone_idx == 255 or bone_idx >= self.numbones:
                break
            b = self.bones[bone_idx]
            cur = ptr + 4
            rot_q = None
            pos_v = None
            is_delta = bool(flags & STUDIO_ANIM_DELTA)

            if flags & STUDIO_ANIM_RAWROT2:
                rot_q = unpack_quat64(d, cur)
                cur += 8
            elif flags & STUDIO_ANIM_RAWROT:
                rot_q = unpack_quat48(d, cur)
                cur += 6
            elif flags & STUDIO_ANIM_ANIMROT:
                offs = struct.unpack_from("<hhh", d, cur)
                ang = np.zeros(3, dtype=np.float64)
                for c in range(3):
                    val = decode_anim_value(d, cur + offs[c], frame) if offs[c] != 0 else 0
                    ang[c] = val * b["rotscale"][c] + (0.0 if is_delta else b["rot"][c])
                rot_q = euler_xyz_to_quat(ang[0], ang[1], ang[2])
                cur += 6

            if flags & STUDIO_ANIM_RAWPOS:
                pos_v = unpack_vec48(d, cur)
                cur += 6
            elif flags & STUDIO_ANIM_ANIMPOS:
                offs = struct.unpack_from("<hhh", d, cur)
                pos_v = np.zeros(3, dtype=np.float64)
                for c in range(3):
                    val = decode_anim_value(d, cur + offs[c], frame) if offs[c] != 0 else 0
                    pos_v[c] = val * b["posscale"][c] + (0.0 if is_delta else b["pos"][c])
                cur += 6

            tracks[bone_idx] = (pos_v, rot_q, is_delta)
            if nextoffset == 0:
                break
            ptr += nextoffset
        return tracks

    def sample_anim_local(self, anim_idx: int, frame: int):
        """Return list of (pos, quat_wxyz) in local bone space for every bone at frame."""
        a = self.anims[anim_idx]
        frame = max(0, min(a["numframes"] - 1, int(frame)))
        if a["sectionframes"] > 0 and a["sectionindex"] != 0:
            sec = frame // a["sectionframes"]
            local_frame = frame - sec * a["sectionframes"]
            sec_off = a["offset"] + a["sectionindex"] + sec * 8
            animblock, animindex = struct.unpack_from("<ii", self.data, sec_off)
            assert animblock == 0, f"External .ani animblock={animblock} not supported inline"
            start_off = a["offset"] + animindex
        else:
            assert a["animblock"] == 0, f"External .ani animblock={a['animblock']} not supported inline"
            start_off = a["offset"] + a["animindex"]
            local_frame = frame

        tracks = self._parse_anim_block(start_off, local_frame)
        out = []
        for i, b in enumerate(self.bones):
            p = b["pos"].copy()
            q = b["quat"].copy()
            if i in tracks:
                pv, qv, is_delta = tracks[i]
                if pv is not None:
                    p = (p + pv) if is_delta else pv
                if qv is not None:
                    q = qmul(q, qv) if is_delta else qv
            out.append((p, q))
        return out

    def sample_anim_delta_tracks(self, anim_idx: int, frame: int) -> dict:
        """Return raw delta bone tracks {bone_idx: (pos_delta_or_None, quat_delta_or_None, is_delta)}."""
        a = self.anims[anim_idx]
        frame = max(0, min(a["numframes"] - 1, int(frame)))
        if a["sectionframes"] > 0 and a["sectionindex"] != 0:
            sec = frame // a["sectionframes"]
            local_frame = frame - sec * a["sectionframes"]
            sec_off = a["offset"] + a["sectionindex"] + sec * 8
            animblock, animindex = struct.unpack_from("<ii", self.data, sec_off)
            assert animblock == 0, f"External .ani animblock={animblock} not supported inline"
            start_off = a["offset"] + animindex
        else:
            assert a["animblock"] == 0, f"External .ani animblock={a['animblock']} not supported inline"
            start_off = a["offset"] + a["animindex"]
            local_frame = frame
        return self._parse_anim_block(start_off, local_frame)

    def local_to_world(self, loc: list) -> dict:
        """Forward kinematics: local [(pos, quat_wxyz), ...] -> dict bone_name -> (world_pos_in, world_quat_wxyz)."""
        world = {}
        world_list = [None] * self.numbones
        for i, b in enumerate(self.bones):
            lp, lq = loc[i]
            par = b["parent"]
            if par < 0:
                wp, wq = lp.copy(), lq.copy()
            else:
                pp, pq = world_list[par]
                wp = pp + qrot(pq, lp)
                wq = qmul(pq, lq)
            world_list[i] = (wp, wq)
            world[b["name"]] = (wp, wq)
        return world

    def sample_anim_world_with_delta(self, base_loc: list, delta_anim_idx: int, delta_frame: int, weight: float = 1.0) -> dict:
        """Apply Source STUDIO_DELTA additive layer (post-multiply q_base * slerp(I, q_delta, w)) onto base_loc."""
        tracks = self.sample_anim_delta_tracks(delta_anim_idx, delta_frame)
        w = max(0.0, min(1.0, float(weight)))
        loc = []
        for i in range(self.numbones):
            lp, lq = base_loc[i][0].copy(), base_loc[i][1].copy()
            if i in tracks and w > 1e-6:
                pv, qv, _ = tracks[i]
                if pv is not None:
                    lp = lp + pv * w
                if qv is not None:
                    if w < 1.0 - 1e-6:
                        # SLERP identity -> qv by w
                        qa = qv if qv[0] >= 0.0 else -qv
                        c = max(-1.0, min(1.0, float(qa[0])))
                        if c > 0.999999:
                            q_eff = np.array([1.0, 0.0, 0.0, 0.0], dtype=np.float64)
                        else:
                            th = math.acos(c)
                            s = math.sin(th)
                            q_eff = (math.sin((1.0 - w) * th) * np.array([1.0, 0.0, 0.0, 0.0]) + math.sin(w * th) * qa) / s
                            q_eff = q_eff / np.linalg.norm(q_eff)
                    else:
                        q_eff = qv
                    lq = qmul(lq, q_eff)
            loc.append((lp, lq))
        return self.local_to_world(loc)

    def sample_anim_world(self, anim_idx: int, frame: int):
        """Return dict bone_name -> (world_pos_source_inches, world_quat_wxyz)."""
        return self.local_to_world(self.sample_anim_local(anim_idx, frame))


if __name__ == "__main__":
    import sys
    for p in sys.argv[1:]:
        m = SourceMDL(p)
        print(f"\n=== {m.path.name} ({m.name}) | bones={m.numbones} anims={m.numlocalanim} seqs={m.numlocalseq} ===")
        print("  Sequences:")
        for s in m.seqs:
            a_info = []
            for aid in s["anim_ids"][:2]:
                if 0 <= aid < len(m.anims):
                    a = m.anims[aid]
                    a_info.append(f"{a['name']}({a['numframes']}f@{a['fps']:.1f}fps={a['numframes']/max(a['fps'],1):.3f}s)")
            print(f"    seq[{s['index']}] {s['name']:22s} flags={s['flags']} -> {', '.join(a_info)}")
        print("  Attachments:", [(a["name"], a["bone_name"]) for a in m.attachments])
        hand_bones = [b["name"] for b in m.bones if any(k in b["name"].lower() for k in ("hand", "arm", "clav", "forearm", "wrist", "thumb", "index", "middle", "ring", "pinky", "grenade", "pin", "spoon", "molotov", "spear", "weapon", "cam", "tag_"))]
        print(f"  Key bones ({len(hand_bones)}/{m.numbones}):", hand_bones[:40])
