"""Geometry-only export from the approved masters. Never publish an FBX from this comparison."""
from pathlib import Path
import ast
import sys

import bpy

STAGE = Path(__file__).resolve().parent


def pure_exporter(name, function):
    tree = ast.parse((STAGE / name).read_text(encoding="utf-8-sig"))
    tree.body = [f for f in tree.body if isinstance(f, ast.FunctionDef) and f.name == function]
    if len(tree.body) != 1:
        raise RuntimeError("Exporter changed")
    variables = dict(bpy=bpy, FBX_DIR=STAGE, scene=bpy.context.scene)
    exec(compile(tree, name, "exec"), variables)
    return variables[function]


def isolate_images():
    if bpy.data.libraries:
        raise RuntimeError("An external Blender library is required")
    for im in bpy.data.images:
        if im.filepath and not im.packed_file:
            # No texture I/O needed for binary geometry, weights, UVs and material names.
            im.filepath_raw = "//" + Path(im.filepath).name


def open_scene(name):
    bpy.ops.wm.open_mainfile(filepath=str(STAGE / name), load_ui=False, use_scripts=False)
    isolate_images()


def svd():
    open_scene("SVD_Production_Master.blend")
    export = pure_exporter("assemble_svd_model_r1.py", "export_fbx_sel")
    objects = ["SK_M4_Infima", "SK_Manny_Arms_Export", "SM_SVD_Upgraded_ReceiverMetal",
               "SM_SVD_Upgraded_Furniture", "SM_SVD_Upgraded_Mag10", "SM_SVD_ScopeBody",
               "SM_SVD_ScopeLens", "SM_SVD_ScopeMount"]
    export(STAGE / "SK_SVD_ModularStock_Upgraded.fbx", [bpy.data.objects[o] for o in objects], True)
    open_scene("SVD_Companions_Master.blend")
    for key in ("SM_SVD_ext_mag", "SM_DropMag_svd", "SM_SVD_optic_bridge"):
        export(STAGE / (key + ".fbx"), [bpy.data.objects[key]])


def svch():
    # Rebuild slot 9 and apply SightsR2 delta only to the exported copy.
    name = "split_svch_factory_muzzle.py"
    tree = ast.parse((STAGE / name).read_text(encoding="utf-8-sig"))
    refs = {"PRJ": ".", "SRC_BLEND": "SVCH_RealFoldingSights_Editable.blend",
            "BOLT_RECIPE": "bolt_fit_recipe.json", "OUT_F": "."}
    for node in list(tree.body):
        if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", None) in refs:
            key = node.targets[0].id
            node.value = ast.parse("Path(" + repr(str(STAGE / refs.pop(key))) + ")", mode="eval").body
        if isinstance(node, ast.Expr) and getattr(node.value, "func", None) and \
                getattr(node.value.func, "attr", "") == "open_mainfile":
            node.value.keywords.append(ast.keyword(arg="use_scripts", value=ast.Constant(False)))
            tree.body.insert(tree.body.index(node) + 1, ast.parse("isolate_images()").body[0])
    if refs:
        raise RuntimeError(refs)
    exec(compile(ast.fix_missing_locations(tree), name, "exec"), dict(isolate_images=isolate_images))


def m24():
    open_scene("M24_ESR24M_BakedGameMaster.blend")
    export = pure_exporter("export_esr24m_fbx.py", "export_4lods_fbx")
    # These are ESR-24M author stages. The subsequent UGR-2 corrections remain separate.
    for key in ("SM_M24_m24_advanced_action", "SM_M24_AdvancedFront_ForIndependentGrip"):
        export(bpy.data.objects[key], key)


{"SR01": svd, "SR02": svch, "SR03": m24}[sys.argv[-1]]()
