"""Read the local MW22 workshop archive in place. No mounting, Lua execution, or game package export."""
from pathlib import Path
from dataclasses import dataclass
from hashlib import sha256
import os, sys, re, struct
import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[2]
WORK = PROJECT / "Work" / HERE.name / "R1"
sys.path.insert(0, str(PROJECT / "Tools/GModMotion"))
from inventory import index, script, model_ref

GMA = Path(os.getenv("FPS_GMOD_MW22_SHOTGUNS",
    "E:/SteamLibrary/steamapps/workshop/content/4000/3582884045/gmpublisher.gma"))
CLASS = "mg_iw9_charlie725"
PARTS = ("receiver", "barrel", "forend", "stock")
ATTACHMENTS = (("barrel", "tag_barrel_attach"), ("guard", "tag_guard_attach"), ("stock", "tag_stock_attach"))


@dataclass
class Part:
    key: str
    p: np.ndarray
    n: np.ndarray
    uv: np.ndarray
    tri: np.ndarray
    image: np.ndarray


def u32(buf, at):
    return struct.unpack_from("<I", buf, at)[0]


def name(buf, at):
    q = at + u32(buf, at)
    return buf[q:buf.index(b"\0", q)].decode("ascii")


def texture(buf):
    """Top level of the local VTF 7.x diffuse maps, stored as DXT5."""
    w, h = struct.unpack_from("<HH", buf, 16)
    if buf[:4] != b"VTF\0" or u32(buf, 52) != 15:
        raise ValueError("Expected DXT5 albedo")
    raw = buf[-(w*h):]
    return np.asarray(Image.frombytes("RGBA", (w, h), raw, "bcn", (3, "DXT5")))[:, :, :3].copy()


def bind(d):
    result = {}
    for k in range(u32(d, 156)):
        at = u32(d, 160) + 216*k
        m = np.eye(4)
        m[:3] = np.frombuffer(d, "<f4", 12, at+96).reshape(3, 4)
        result[name(d, at)] = m
    return result


def decode(read, path, key, root, joint):
    """Source v49, single-LOD VVD, v7 VTX. Keep the default bodygroup of each visible part."""
    d, v, t = [read(path[:-4] + ext) for ext in (".mdl", ".vvd", ".dx90.vtx")]
    if (d[:4], u32(d, 4), v[:4], u32(v, 48), u32(t, 0), u32(t, 20)) != (b"IDST", 49, b"IDSV", 0, 7, 1):
        raise ValueError(path + " requires a different MDL layout")
    if u32(d, 8) != u32(v, 8) or u32(v, 8) != u32(t, 16):
        raise ValueError("Incompatible model companions")
    pose = bind(d)
    # Attachments were authored at different scene origins. Bone merge maps local bind into host.
    mat = np.linalg.inv(root[joint]) @ pose[joint] if joint else np.eye(4)
    vertices = np.ndarray((u32(v, 16), 8), "<f4", v, u32(v, 56)+16, strides=(48, 4))
    pos, faces, groups, base_index = [], [], [], 0
    for g in range(u32(d, 232)):
        body = u32(d, 236)+g*16
        label = name(d, body)
        if key == "receiver" and label not in ("receiver", "tag_trigger"):
            continue
        model = body + u32(d, body+12)
        num = u32(d, model+80)
        if not num:
            continue
        offset = u32(d, model+84)//48
        pos.append(vertices[offset:offset+num])
        groups.append(label)
        bp = u32(t, 32) + g*8
        sub = bp + u32(t, bp+4)
        lod = sub + u32(t, sub+4)
        for j in range(u32(t, lod)):
            mesh = model + u32(d, model+76)+116*j
            draw = lod+u32(t, lod+4)+j*9
            if u32(t, draw) != 1:
                raise ValueError("Expected single group")
            gp = draw+u32(t, draw+4)
            if u32(t, gp+16) != 1 or t[gp+u32(t, gp+20)+18] != 1:
                raise ValueError("Expected triangle list")
            lookup = np.ndarray((u32(t, gp),), "<u2", t, gp+u32(t, gp+4)+4, strides=(9,))
            indices = np.frombuffer(t, "<u2", u32(t, gp+8), gp+u32(t, gp+12))
            faces.append(lookup[indices].astype(np.int32).reshape(-1,3) + base_index + u32(d, mesh+12))
        base_index += num
    raw = np.vstack(pos)
    p = raw[:,:3] @ mat[:3,:3].T + mat[:3,3]
    n = raw[:,3:6] @ mat[:3,:3].T
    tri = np.vstack(faces)
    tex = texture(read("materials/fritz/weapons/charlie725/wpn_p14_sh_charlie725_"+key+"_v0_rgb.vtf"))
    part = Part(key, p, n, raw[:,6:8].copy(), tri, tex)
    info = dict(model=path, joint=joint, bodygroups=groups, vertices=len(p), triangles=len(tri),
                albedo=[tex.shape[1], tex.shape[0]])
    return part, info, pose


def assembly():
    files_used, parts, components = {}, [], {}
    with GMA.open("rb") as f:
        metadata, files, start = index(f)
        def read(key):
            off, length, _ = files[key]
            f.seek(start + off)
            payload = f.read(length)
            files_used[key] = sha256(payload).hexdigest()
            return payload
        swep = "lua/weapons/"+CLASS+"/"
        vm = model_ref(script(read(swep+"shared.lua")), ["VModel"])
        defaults = script(read(swep+"customization.lua"))
        part, components["receiver"], root = decode(read, vm, "receiver", None, None)
        parts.append(part)
        for key, (code, joint) in zip(PARTS[1:], ATTACHMENTS):
            ident = "att_vm_p14_sh_charlie725_"+code+"_v0"
            if not re.search(r'\{\s*"'+ident+'"', defaults):
                raise ValueError("Unexpected default "+ident)
            src = next(q for q in files if q.endswith("/"+ident+".lua") and "/charlie725/" in q)
            mdl = re.search(r'ATTACHMENT\.Model\s*=\s*Model\("([^"]+)"', script(read(src)))[1].lower()
            part, components[key], _ = decode(read, mdl, key, root, joint)
            parts.append(part)
    all_points = np.vstack([part.p for part in parts])
    # Orthographic display space. Preserve the exact aspect ratio, use no physical units.
    middle = (all_points.max(0)+all_points.min(0))*0.5
    size = np.ptp(all_points[:,0])
    for part in parts:
        part.p = (part.p - middle) / size
    return parts, dict(revision="R1", workshop="3582884045", title=metadata["title"], weapon=CLASS,
        pose="Reference bind, default closed exterior. No animation or additional attachments.",
        geometry="Unitless projected exterior. Overall displayed length = 1000 CAD drawing units.",
        components=components, sha256=files_used)
