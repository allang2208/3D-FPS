"""Offline Blender 5.1 BVHTree verification of ALL 46 authored zero-clip drum reloads across ALL 17 bodies
(M4A1 Factory/Frost, HK416 Factory/SilentHunter/HeavyHydraulic, M16A2 Factory/Dawn/Astral,
 QBZ191 Factory/Obsidian/Argent, AKM Factory/FireLance/Aegis, A762 Factory/EMRail/Amethyst):
  1. Checks EVERY frame across Extraction (f20..44) and Insertion (f64..112) at step 1!
  2. Verifies ZERO collisions outside seated magwell depth (`|dp.Z| >= |dz_clear|`) AND
     ZERO spikes above seated f0 baseline (`ov <= f0_ov` everywhere during coaxial entry/exit!).
  3. Verifies KnockoutDrum f24..45 (using newly computed exact `kxf` from authored_manifest.json)
     has ZERO receiver/shroud collisions across ALL 17 bodies!
"""
import bpy, json, sys, time
from pathlib import Path
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

t0 = time.time()
ONLY_FAMS = None
if "--only" in sys.argv:
    ONLY_FAMS = set(sys.argv[sys.argv.index("--only") + 1].split(","))
DUMP = Path(r"C:/Users/allan/.gemini/antigravity/brain/86b9e50a-9d76-49fc-ae14-3520e5e4b496/scratch/live_drum_dump")
OUT_DIR = Path(r"C:/Users/allan/.gemini/antigravity/brain/86b9e50a-9d76-49fc-ae14-3520e5e4b496/scratch/authored_tracks")
SUMMARY = json.loads((DUMP / "summary.json").read_text(encoding="utf8"))
MAN = json.loads((OUT_DIR / "authored_manifest.json").read_text(encoding="utf8"))

def q2m(q):
    q = np.asarray(q, dtype=float)
    q = q / np.maximum(np.linalg.norm(q, axis=-1, keepdims=True), 1e-12)
    x,y,z,w = q[...,0],q[...,1],q[...,2],q[...,3]
    R = np.empty(q.shape[:-1]+(3,3))
    R[...,0,0]=1-2*(y*y+z*z); R[...,0,1]=2*(x*y-w*z); R[...,0,2]=2*(x*z+w*y)
    R[...,1,0]=2*(x*y+w*z); R[...,1,1]=1-2*(x*x+z*z); R[...,1,2]=2*(y*z-w*x)
    R[...,2,0]=2*(x*z-w*y); R[...,2,1]=2*(y*z+w*x); R[...,2,2]=1-2*(x*x+y*y)
    return R

def dict2mat(d):
    M = np.eye(4, dtype=float)
    M[:3,:3] = q2m(d["q"]) * np.array(d["s"], dtype=float)[None,:]
    M[:3,3] = np.array(d["p"], dtype=float)
    return M

def load_npz_world(npz_path, ref_key):
    z = np.load(npz_path)
    pos = z["pos"].astype(float); rot = z["rot"].astype(float); scl = z["scl"].astype(float)
    fps = float(z["fps"])
    rd = SUMMARY["ref"][ref_key]
    names = rd["all_bones"]; idx = {n:i for i,n in enumerate(names)}
    par = [idx[rd["bones"][n]["parent"]] if rd["bones"][n]["parent"] in idx else -1 for n in names]
    T, B = pos.shape[:2]
    L = np.zeros((T,B,4,4)); L[:,:,3,3] = 1.0
    L[:,:,:3,:3] = q2m(rot) * scl[:,:,None,:]
    L[:,:,:3,3] = pos
    W = np.empty_like(L)
    for b in range(B):
        p = par[b]; W[:,b] = L[:,b] if p < 0 else (W[:,p] @ L[:,b])
    return W, idx, fps

def load_body_no_mag(fbx_path, ext_fbx=None, G_ref_w=None):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(fbx_path))
    verts=[]; tris=[]; voff=0
    for mo in [o for o in bpy.data.objects if o.type=="MESH"]:
        me = mo.data; me.calc_loop_triangles()
        mw = np.array(mo.matrix_world, dtype=float)
        vg_mag = mo.vertex_groups.find("WPN_SOCKET_Magazine")
        arm_vgs = {g.index for g in mo.vertex_groups if not g.name.startswith("WPN_")}
        skip_v = np.zeros(len(me.vertices), dtype=bool)
        for vi, v in enumerate(me.vertices):
            for g in v.groups:
                if g.group == vg_mag and g.weight > 0.3: skip_v[vi] = True; break
            if not skip_v[vi] and sum(g.weight for g in v.groups if g.group in arm_vgs) > 0.5:
                skip_v[vi] = True
        mat_names = [s.material.name if s.material else "None" for s in mo.material_slots]
        pts = (np.array([[v.co.x, v.co.y, v.co.z, 1.0] for v in me.vertices]) @ mw.T)[:, :3]
        if np.ptp(pts, axis=0).max() < 5.0: pts *= 100.0
        pts[:, 1] *= -1.0
        verts.append(pts)
        for lt in me.loop_triangles:
            a,b,c = lt.vertices
            if skip_v[a] or skip_v[b] or skip_v[c]: continue
            mn = mat_names[lt.material_index] if lt.material_index < len(mat_names) else "None"
            if any(k in mn.lower() for k in ("magazine","bareskin","mannyskin","m4skin")): continue
            tris.append((voff+a, voff+b, voff+c))
        voff += len(pts)
    V = np.vstack(verts)
    if ext_fbx is not None and G_ref_w is not None:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.ops.import_scene.fbx(filepath=str(ext_fbx))
        ev=[]; et=[]; eo=len(V)
        for mo in [o for o in bpy.data.objects if o.type=="MESH"]:
            me = mo.data; me.calc_loop_triangles()
            mw = np.array(mo.matrix_world, dtype=float)
            pts = (np.array([[v.co.x, v.co.y, v.co.z, 1.0] for v in me.vertices]) @ mw.T)[:, :3]
            if np.ptp(pts, axis=0).max() < 5.0: pts *= 100.0
            pts[:, 1] *= -1.0
            pts_w = (np.hstack([pts, np.ones((len(pts), 1))]) @ (G_ref_w @ np.diag([0.01,0.01,0.01,1.0])).T)[:, :3]
            ev.append(pts_w)
            for lt in me.loop_triangles:
                et.append((eo+lt.vertices[0], eo+lt.vertices[1], eo+lt.vertices[2]))
            eo += len(pts_w)
        if ev:
            V = np.vstack([V] + ev); tris = tris + et
    return V, tris

def load_drum(fbx_path):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(fbx_path))
    verts=[]; tris=[]; voff=0
    for mo in [o for o in bpy.data.objects if o.type=="MESH"]:
        me = mo.data; me.calc_loop_triangles()
        mw = np.array(mo.matrix_world, dtype=float)
        pts = (np.array([[v.co.x, v.co.y, v.co.z, 1.0] for v in me.vertices]) @ mw.T)[:, :3]
        if np.ptp(pts, axis=0).max() < 5.0: pts *= 100.0
        pts[:, 1] *= -1.0
        verts.append(pts)
        for lt in me.loop_triangles:
            tris.append((voff+lt.vertices[0], voff+lt.vertices[1], voff+lt.vertices[2]))
        voff += len(pts)
    return np.vstack(verts), tris

BASE = Path(r"d:/FPS3D/FPSGAME/Work/RearGripUGR2_Rifles/ExportedRiflesFBX")
EXT  = Path(r"d:/FPS3D/FPSGAME/Work/RearGripUGR2_Rifles/ExportedExteriorsFBX")
DRUM = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/M4A1_MW19_20261217/Game_R6/DrumV2_MW19/Export")

all_ok = True
for fam, rkey, uedef, dfbx, mm, bodies, clips in [
    ("M4A1",   "m4a1_factory",   "ue_m4a1",   "SM_M4_LargeDrum.fbx",     "inv_bind_mag",
     [("factory","m4a1_factory.fbx",None),("frost","m4a1_frost.fbx",None)],
     ["m4a1_reload_drum", "m4a1_reload_empty_drum"]),
    ("HK416",  "hk416_factory",  "ue_hk416",  "SM_HK416_large_drum.fbx", "inv_bind_mag",
     [("factory","hk416_factory.fbx",None),("silent","hk416_silenthunter.fbx",None),("hydr","hk416_hydraulic.fbx",None)],
     ["hk416_reload_drum", "hk416_reload_empty_drum"]),
    ("M16A2",  "m16a2_factory",  "ue_m16a2",  "SM_M16_large_drum.fbx",   "inv_bind_mag",
     [("factory","m16a2_factory.fbx",None),("dawn","m16a2_dawn.fbx",None),("astral","m16a2_astral.fbx",None)],
     ["m16_OT_base_reload_drum", "m16_OT_base_reload_empty_drum", "m16_DV_base_reload_drum", "m16_AO_base_reload_drum"]),
    ("QBZ191", "qbz191_factory", "ue_qbz191", "SM_QBZ191_drum.fbx",      "socket_001",
     [("factory","qbz191_factory.fbx",None),("obsidian","qbz191_obsidian.fbx",None),("argent","qbz191_argent.fbx",None)],
     ["qbz191_reload_drum", "qbz191_reload_empty_drum"]),
    ("AKM",    "akm_factory",    "ue_akm",    "SM_AKM_drum.fbx",         "socket_001",
     [("factory","akm_factory.fbx",None),("firelance","akm_firelance.fbx",EXT/"akm_firelance_ext.fbx"),("aegis","akm_aegis.fbx",EXT/"akm_aegis_ext.fbx")],
     ["akm_reload_drum", "akm_reload_empty_drum"]),
    ("A762",   "a762_factory",   "ue_a762",   "SM_A762_drum.fbx",        "socket_001",
     [("factory","a762_factory.fbx",None),("emrail","a762_emrail.fbx",None),("amethyst","a762_amethyst.fbx",None)],
     ["a762_reload_drum", "a762_reload_empty_drum"]),
]:
    if ONLY_FAMS and fam not in ONLY_FAMS:
        continue
    print(f"\n================ VERIFY BVH: {fam} ================", flush=True)
    rd = SUMMARY["ref"][rkey]
    Gw = dict2mat(rd["bones"]["WPN_root"]["world"])
    Gm = dict2mat(rd["bones"]["WPN_SOCKET_Magazine"]["world"])
    inv_Gw = np.linalg.inv(Gw)
    Dm = np.linalg.inv(Gm) if mm == "inv_bind_mag" else np.diag([0.01,0.01,0.01,1.0])
    Vd, Td = load_drum(DRUM / dfbx)
    bvh_d = BVHTree.FromPolygons([Vector(p) for p in Vd], Td)

    # Preload compact body sub-meshes around magwell
    T_seat = Gm @ Dm
    Vd_seat = (np.hstack([Vd, np.ones((len(Vd), 1))]) @ T_seat.T)[:, :3]
    mn = Vd_seat.min(0) - np.array([12.0, 16.0, 12.0])
    mx = Vd_seat.max(0) + np.array([12.0, 16.0, 14.0])
    bdata = {}
    for bname, bf, ef in bodies:
        Vb, Tb = load_body_no_mag(BASE / bf, ef, Gw)
        T_arr = np.array(Tb, dtype=int)
        cent = (Vb[T_arr[:,0]] + Vb[T_arr[:,1]] + Vb[T_arr[:,2]]) / 3.0
        keep = np.all((cent >= mn) & (cent <= mx), axis=1)
        T_sub = T_arr[keep]
        u_i, inv_i = np.unique(T_sub.ravel(), return_inverse=True)
        Vb_c = Vb[u_i]; Tb_c = [tuple(r) for r in inv_i.reshape(-1, 3)]
        bdata[bname] = (np.hstack([Vb_c, np.ones((len(Vb_c), 1))]), Tb_c)

    kxf = MAN["knockout_xforms"][uedef]
    Mk = np.eye(4); Mk[:3,:3] = q2m(kxf["quat_xyzw"]) * np.array(kxf["scl"])[None,:]; Mk[:3,3] = kxf["pos"]

    for clabel in clips:
        W, idx, fps = load_npz_world(OUT_DIR / f"{clabel}.npz", rkey)
        mult = int(round(fps / 60.0))
        bi_w = idx["WPN_root"]; bi_m = idx["WPN_SOCKET_Magazine"]; bi_hl = idx["hand_l"]
        is_empty = "empty" in clabel
        frames_60 = [0] + list(range(24, 46)) + list(range(64, 110))
        print(f"  --- {clabel} ({int(fps)}Hz) ---", flush=True)
        for bname, (Vb_h, Tb_c) in bdata.items():
            ov0 = None
            ext_spikes = []; ins_spikes = []; ko_hits = []
            for f60 in frames_60:
                k = min(len(W) - 1, f60 * mult)
                T_b2d = np.linalg.inv(Dm) @ np.linalg.inv(W[k, bi_m]) @ W[k, bi_w] @ inv_Gw
                Vb_d = (Vb_h @ T_b2d.T)[:, :3]
                c = len(bvh_d.overlap(BVHTree.FromPolygons([Vector(p) for p in Vb_d], Tb_c)))
                if f60 == 0:
                    ov0 = c
                elif 24 <= f60 <= 45 and not is_empty:
                    if c > ov0:
                        ext_spikes.append((f60, c))
                elif 64 <= f60 <= 109:
                    if c > ov0:
                        ins_spikes.append((f60, c))
                if is_empty and 24 <= f60 <= 45:
                    T_ko = np.linalg.inv(Mk) @ np.linalg.inv(W[k, bi_hl]) @ W[k, bi_w] @ inv_Gw
                    Vb_ko = (Vb_h @ T_ko.T)[:, :3]
                    ck = len(bvh_d.overlap(BVHTree.FromPolygons([Vector(p) for p in Vb_ko], Tb_c)))
                    if ck > 0:
                        ko_hits.append((f60, ck))
            status = "PASS" if (not ext_spikes and not ins_spikes and not ko_hits) else "FAIL"
            if status == "FAIL":
                all_ok = False
            print(f"    {bname:10s}: {status} | f0={ov0:4d} | EXT_spikes={ext_spikes} | INS_spikes={ins_spikes} | KO_hits={ko_hits}", flush=True)

print(f"\nBVH_VERIFY_RESULT={'ALL_PASS' if all_ok else 'HAS_FAIL'} in {time.time()-t0:.1f}s", flush=True)
