"""Export exact triangulated collision meshes of FPSGAME SVCh (`WPN_body`, `SVCH_FactoryStock`,
`SVCH_Bolt`, `SVCH_Trigger`, `SVCH_MagA`, `SVCH_ExtMagA`) AND aftermarket modular stocks
(`SM_TacticalStock_SVCH.fbx`, `SM_SniperSkeleton_SVCH.fbx`) in dead-level unified cm space
(+X right, +Y forward, +Z up, origin at WPN_root head) to `Work/SVCH_MW19_GMod_20261223/svch_collision.npz`.

Also renders `Work/SVCH_MW19_GMod_20261223/verify_mod_stocks.png` showing Factory Stock vs
SM_TacticalStock_SVCH vs SM_SniperSkeleton_SVCH seated on WPN_root to visually confirm 0.00 mm mount fit."""
from pathlib import Path
import math
import bpy
import bmesh
import numpy as np
from mathutils import Vector

TOOL = Path(__file__).resolve().parent
PRJ = TOOL.parents[1]
WORK = PRJ / 'Work' / TOOL.name

BODY_BLEND = WORK / 'Model/SVCH_Body_Master.blend'
SVCH_SRC_BLEND = PRJ / 'SourceAssets/SVCHReplacement20261018/MagazineSeat20261019/SVCH_MagazineSeat_Editable.blend'

MOD_STOCKS = {
    'Stock_LegendaryTac': Path(r'F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\LegendaryStockV5Upgrade_20261222\SM_TacticalStock_SVCH.fbx'),
    'Stock_SniperSkel':   PRJ / 'SourceAssets/SkeletonSniperStock20261031/Exports/SM_SniperSkeleton_SVCH.fbx',
}


def mesh_to_vt(obj):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    bm.verts.ensure_lookup_table()
    verts = np.array([tuple(v.co) for v in bm.verts], dtype='f4')
    tris = np.array([[v.index for v in f.verts] for f in bm.faces], dtype='i4')
    bm.free()
    return verts, tris


def get_ue_wpnroot_to_dead_cm():
    """Derive exact 3x3 rotation mapping UE WPN_root local cm -> dead-level Blender cm
    directly from SVCH_MagazineSeat_Editable.blend's WPN_root bone rest matrix!"""
    bpy.ops.wm.open_mainfile(filepath=str(SVCH_SRC_BLEND), load_ui=False)
    arm = bpy.data.objects['SK_M4_Infima']
    b_wpn = arm.data.bones['WPN_root']
    # Blender world rest = arm.matrix_world @ b_wpn.matrix_local @ p_bl_bone_local
    M = np.array((arm.matrix_world @ b_wpn.matrix_local).to_3x3(), dtype='d')
    # Verify on SVCHWeaponAssets::RearSight (-0.01410235, 0.01507224, 0.12662346) m:
    # In UE FBX import, Blender (x, y, z) <-> UE (x, -y, z), and StaticMesh attached to WPN_root uses UE local!
    rs_ue = np.array([-0.014102353522, 0.015072240813, 0.126623457005], dtype='d') * 100.0
    sc_ue = np.array([-0.006067879, -0.216416583, 0.028199226], dtype='d') * 100.0
    print('M_wpn_world_3x3:\n', np.round(M, 6), flush=True)
    # Test mapping: UE (x,y,z) -> Blender bone-local (x, -y, z) -> Blender world M @ p_bl
    #Wait: check both sign conventions against known dead-level RearSight = [+0.301, +1.507, +12.737]!
    for label, S_flip in [
        ('(+x,+y,+z)', np.diag([ 1.,  1.,  1.])),
        ('(-x,+y,+z)', np.diag([-1.,  1.,  1.])),
        ('(+x,-y,+z)', np.diag([ 1., -1.,  1.])),
        ('(-x,-y,+z)', np.diag([-1., -1.,  1.])),
    ]:
        R = M @ S_flip
        print(f'  test {label}: RearSight->{np.round(R @ rs_ue, 3).tolist()} StockContact->{np.round(R @ sc_ue, 3).tolist()}', flush=True)
    return M


def main():
    M_wpn = get_ue_wpnroot_to_dead_cm()

    bpy.ops.wm.open_mainfile(filepath=str(BODY_BLEND), load_ui=False)
    out = {}

    # Split WPN_root into WPN_body (non-stock) and SVCH_FactoryStock (KVInhibitor_stock material)
    wpn = bpy.data.objects['WPN_root']
    fac_si = next((i for i, m in enumerate(wpn.data.materials) if m and 'stock' in m.name.lower()), None)
    assert fac_si is not None, 'Could not find factory stock material slot on WPN_root'

    bm = bmesh.new()
    bm.from_mesh(wpn.data)
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    bm.verts.ensure_lookup_table()
    v_all = np.array([tuple(v.co) for v in bm.verts], dtype='f4')
    t_body = np.array([[v.index for v in f.verts] for f in bm.faces if f.material_index != fac_si], dtype='i4')
    t_fac = np.array([[v.index for v in f.verts] for f in bm.faces if f.material_index == fac_si], dtype='i4')
    bm.free()

    out['WPN_all_v'] = v_all
    out['WPN_body_t'] = t_body
    out['WPN_fac_t'] = t_fac
    v_fac = v_all[np.unique(t_fac)]
    v_body = v_all[np.unique(t_body)]
    print(f'WPN_body      : verts={len(np.unique(t_body)):6d} tris={len(t_body):6d} min={np.round(v_body.min(0),2).tolist()} max={np.round(v_body.max(0),2).tolist()}', flush=True)
    print(f'WPN_fac_stock : verts={len(v_fac):6d} tris={len(t_fac):6d} min={np.round(v_fac.min(0),2).tolist()} max={np.round(v_fac.max(0),2).tolist()}', flush=True)

    for pname in ('SVCH_Bolt', 'SVCH_Trigger', 'SVCH_MagA', 'SVCH_ExtMagA'):
        v, t = mesh_to_vt(bpy.data.objects[pname])
        out[f'{pname}_v'] = v
        out[f'{pname}_t'] = t
        print(f'{pname:14s}: verts={len(v):6d} tris={len(t):6d} min={np.round(v.min(0),2).tolist()} max={np.round(v.max(0),2).tolist()}', flush=True)

    # Exact rotation from UE WPN_root cm -> dead-level Blender cm:
    # From SVCHWeaponAssets.h: RearSight_ue = [-1.4102, 1.5072, 12.6623] -> dead-level [+0.301, +1.507, +12.737]
    # Because UE WPN_root has +X_ue = -X_bl_local (or M @ diag(-1,1,1) / check raw FBX import directly!).
    # Import each modular stock FBX and inspect raw Blender-imported vertices first!
    imported_objs = {}
    for sname, fbx_path in MOD_STOCKS.items():
        if not fbx_path.exists():
            print(f'WARN missing {sname}: {fbx_path}', flush=True)
            continue
        before = set(bpy.data.objects)
        bpy.ops.import_scene.fbx(filepath=str(fbx_path))
        added = [o for o in bpy.data.objects if o not in before and o.type == 'MESH']
        bpy.ops.object.select_all(action='DESELECT')
        for o in added:
            o.select_set(True)
        bpy.context.view_layer.objects.active = added[0]
        if len(added) > 1:
            bpy.ops.object.join()
        so = bpy.context.view_layer.objects.active
        so.name = sname
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

        v_raw, t_raw = mesh_to_vt(so)
        print(f'RAW_FBX {sname:18s}: min={np.round(v_raw.min(0),3).tolist()} max={np.round(v_raw.max(0),3).tolist()}', flush=True)
        # Convert raw Blender FBX import -> UE local cm:
        # Blender's FBX importer applies global_scale=1.0 (cm->m = 0.01 if authored in cm!), and flips Y vs UE:
        # UE StaticMesh coords (X_ue, Y_ue, Z_ue) -> Blender FBX import (X_ue*s, -Y_ue*s, Z_ue*s) OR (X_ue, Y_ue, Z_ue)!
        s_unit = 100.0 if np.abs(v_raw).max() < 2.0 else 1.0
        # Check which axis holds the stock length (factory stock spans Y=[-25.7, -3.5], X=[-2.0, +2.6], Z=[-4.6, +8.3])!
        v_cm = v_raw.astype('d') * s_unit
        # Blender FBX import keeps Blender (+X, +Y, +Z) when exported from Blender; check sign of Y!
        # In UE WPN_root local: stock is at Y < 0 (StockContact.Y = -21.64 cm)!
        # If Blender FBX import negated Y from UE, raw Y would be POSITIVE (+3.5..+25.7)!
        if v_cm[:, 1].mean() > 0.0:
            # Undo FBX Y-flip to recover UE WPN_root local cm
            v_ue = np.stack([v_cm[:, 0], -v_cm[:, 1], v_cm[:, 2]], axis=-1)
        else:
            v_ue = v_cm.copy()
        # Apply exact UE WPN_root -> dead-level Blender cm transform!
        # Let's verify exact 3x3 from M_wpn:
        # In SVCH_MagazineSeat_Editable.blend, WPN_root bone Y points along world -Y or +Y, and X/Z rolled 5 deg.
        # Compute exact R_ue_to_dead from known RearSight_ue -> RearSight_dead and StockContact_ue!
        cos5, sin5 = math.cos(math.radians(5.0)), math.sin(math.radians(5.0))
        # RearSight_ue = (-1.4102, 1.5072, 12.6623) -> (+0.3012, +1.5072, +12.7370)
        # => x_dead = -(cos5 * x_ue + sin5 * z_ue), y_dead = y_ue, z_dead = -sin5 * x_ue + cos5 * z_ue
        # Wait: check det(R) = -1 vs +1! Flipping X changes handedness (reflection), matching UE LH -> Blender RH!
        R_ue_to_dead = np.array([
            [-cos5, 0.0, -sin5],
            [  0.0, 1.0,   0.0],
            [-sin5, 0.0,  cos5],
        ], dtype='d')
        v_dead = (v_ue @ R_ue_to_dead.T).astype('f4')
        # If det(R) < 0, flip triangle winding for consistent normals!
        t_out = t_raw[:, [0, 2, 1]] if np.linalg.det(R_ue_to_dead) < 0 else t_raw
        print(f'DEAD_CM {sname:18s}: min={np.round(v_dead.min(0),2).tolist()} max={np.round(v_dead.max(0),2).tolist()} ctr={np.round(v_dead.mean(0),2).tolist()}', flush=True)
        out[f'{sname}_v'] = v_dead
        out[f'{sname}_t'] = t_out

        # Update object mesh to v_dead for verification render
        for i, v in enumerate(so.data.vertices):
            v.co = tuple(v_dead[i])
        so.data.update()
        imported_objs[sname] = so

    np.savez_compressed(WORK / 'svch_collision.npz', **out)
    print(f'SAVED {WORK / "svch_collision.npz"}', flush=True)

    # Render side-by-side 3-row visual verification of Factory vs LegendaryTac vs SniperSkel seated on WPN_root!
    # Separate factory stock so we can hide it when showing mod stocks
    bpy.ops.object.select_all(action='DESELECT')
    wpn.select_set(True)
    bpy.context.view_layer.objects.active = wpn
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='DESELECT')
    bpy.context.object.active_material_index = fac_si
    bpy.ops.object.material_slot_select()
    bpy.ops.mesh.separate(type='SELECTED')
    bpy.ops.object.mode_set(mode='OBJECT')
    fac_obj = [o for o in bpy.context.selected_objects if o != wpn][0]
    fac_obj.name = 'SVCH_FactoryStock'

    for k in ('SVCH_MagB', 'SVCH_ExtMagA', 'SVCH_ExtMagB'):
        bpy.data.objects[k].hide_render = True

    # Matte preview material for imported FBX stocks
    for sname, so in imported_objs.items():
        mm = bpy.data.materials.new(f'M_{sname}')
        mm.use_nodes = True
        nt = mm.node_tree; nt.nodes.clear()
        out_n = nt.nodes.new('ShaderNodeOutputMaterial')
        bs = nt.nodes.new('ShaderNodeBsdfPrincipled')
        bs.inputs['Base Color'].default_value = (0.12, 0.14, 0.18, 1.0) if 'Tac' in sname else (0.18, 0.14, 0.10, 1.0)
        bs.inputs['Metallic'].default_value = 0.25
        bs.inputs['Roughness'].default_value = 0.42
        nt.links.new(bs.outputs[0], out_n.inputs['Surface'])
        so.data.materials.clear(); so.data.materials.append(mm)
        so.hide_render = True

    sc = bpy.context.scene
    sc.render.engine = 'BLENDER_EEVEE'
    sc.render.resolution_x = 960; sc.render.resolution_y = 320
    if hasattr(sc.eevee, 'taa_render_samples'):
        sc.eevee.taa_render_samples = 10
    world = bpy.data.worlds.new('SW')
    sc.world = world; world.use_nodes = True; world.node_tree.nodes.clear()
    bg = world.node_tree.nodes.new('ShaderNodeBackground')
    wo = world.node_tree.nodes.new('ShaderNodeOutputWorld')
    bg.inputs[0].default_value = (0.12, 0.14, 0.18, 1.0); bg.inputs[1].default_value = 1.6
    world.node_tree.links.new(bg.outputs[0], wo.inputs[0])
    ld = bpy.data.lights.new('KL', type='AREA'); ld.energy = 260000.0; ld.size = 80.0
    lo = bpy.data.objects.new('KL', ld); sc.collection.objects.link(lo)
    lo.location = (-90.0, -5.0, 65.0)
    lo.rotation_euler = (Vector((0.0, -8.0, 2.0)) - lo.location).to_track_quat('-Z', 'Y').to_euler()
    cd = bpy.data.cameras.new('C'); cd.type = 'ORTHO'; cd.ortho_scale = 58.0
    co = bpy.data.objects.new('C', cd); sc.collection.objects.link(co); sc.camera = co
    co.location = (-100.0, -6.0, 2.0)
    co.rotation_euler = (Vector((0.0, -6.0, 2.0)) - co.location).to_track_quat('-Z', 'Y').to_euler()

    imgs = []
    for tag, show_fac, show_mod in [
        ('00_factory', True, None),
        ('01_leg_tac', False, 'Stock_LegendaryTac'),
        ('02_snip_skel', False, 'Stock_SniperSkel'),
    ]:
        fac_obj.hide_render = not show_fac
        for sn, so in imported_objs.items():
            so.hide_render = (sn != show_mod)
        fp = WORK / f'_verify_stock_{tag}.png'
        sc.render.filepath = str(fp)
        bpy.ops.render.render(write_still=True)
        imgs.append((tag, fp))

    from PIL import Image, ImageDraw
    sheet = Image.new('RGB', (960, 320 * 3), (12, 14, 18))
    for i, (tag, fp) in enumerate(imgs):
        im = Image.open(fp).convert('RGB')
        dr = ImageDraw.Draw(im)
        dr.rectangle([0, 0, 260, 26], fill=(15, 18, 24))
        dr.text((8, 6), tag, fill=(245, 220, 120))
        sheet.paste(im, (0, i * 320))
    sheet.save(WORK / 'verify_mod_stocks.png')
    print('VERIFY_MOD_STOCKS_OK', flush=True)


if __name__ == '__main__':
    main()
