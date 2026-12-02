"""FPSGAME Headless UE 5.8 Animation Sequence Importer (run via `run_ue_import.ps1`).

Reads JSON spec from env `FPSGAME_MOTION_IMPORT_SPEC` and writes receipt to
`FPSGAME_MOTION_IMPORT_RECEIPT`.

Example spec:
{
  "animations": [
    {
      "source_fbx": "D:/FPS3D/FPSGAME/SourceAssets/ChapelNunMotion/R1/Masters/A_ChapelNun_Greet.fbx",
      "destination_path": "/Game/NPCs/ChapelNun/Animations",
      "asset_name": "A_ChapelNun_Greet",
      "skeleton": "/Game/NPCs/ChapelNun/SKEL_ChapelNun",
      "preview_mesh": "/Game/NPCs/ChapelNun/SK_ChapelNun",
      "fps": 60,
      "loop": false,
      "enable_root_motion": false,
      "force_root_lock": true,
      "curves": {},
      "metadata": {"Source": "HY-Motion-1.0 + Blender 60fps Polish"}
    }
  ]
}
"""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path

import unreal as u


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def main() -> None:
    spec_path = Path(os.environ.get("FPSGAME_MOTION_IMPORT_SPEC", "")).resolve()
    receipt_path = Path(os.environ.get("FPSGAME_MOTION_IMPORT_RECEIPT", "")).resolve()
    if not spec_path.exists():
        raise RuntimeError(f"Motion import spec not found: {spec_path}")

    proj_file = Path(u.Paths.convert_relative_path_to_full(u.Paths.get_project_file_path())).resolve()
    if proj_file.name.lower() != "fpsgame.uproject":
        raise RuntimeError(f"Connected project is not FPSGAME: {proj_file}")

    # Disable UE 5.8 Interchange FBX override so deterministic FbxFactory + FbxImportUI applies
    u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")

    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    lib = u.EditorAssetLibrary
    at = u.AssetToolsHelpers.get_asset_tools()

    imported_records = []
    for entry in spec.get("animations", []):
        src_fbx = Path(entry["source_fbx"]).resolve()
        if not src_fbx.exists():
            raise RuntimeError(f"Source FBX not found: {src_fbx}")
        dest_path = str(entry["destination_path"]).rstrip("/")
        asset_name = str(entry["asset_name"])
        full_pkg = f"{dest_path}/{asset_name}"

        skel_path = str(entry["skeleton"])
        skeleton = u.load_asset(skel_path)
        if not skeleton:
            raise RuntimeError(f"Target USkeleton not found: {skel_path}")

        preview_mesh = u.load_asset(str(entry["preview_mesh"])) if entry.get("preview_mesh") else None
        fps = int(entry.get("fps", 60))
        loop = bool(entry.get("loop", False))
        enable_rm = bool(entry.get("enable_root_motion", False))
        force_lock = bool(entry.get("force_root_lock", not enable_rm))

        opts = u.FbxImportUI()
        opts.automated_import_should_detect_type = False
        opts.mesh_type_to_import = u.FBXImportType.FBXIT_ANIMATION
        opts.import_materials = False
        opts.import_textures = False
        opts.import_animations = True
        opts.import_mesh = False
        opts.import_as_skeletal = True
        opts.skeleton = skeleton

        imp = opts.anim_sequence_import_data
        imp.convert_scene = True
        imp.convert_scene_unit = True
        imp.import_uniform_scale = float(entry.get("import_uniform_scale", 1.0))
        imp.force_front_x_axis = False
        imp.set_editor_property("use_default_sample_rate", False)
        imp.set_editor_property("custom_sample_rate", fps)
        imp.set_editor_property("animation_length", u.FBXAnimationLengthImportType.FBXALIT_EXPORTED_TIME)

        if lib.does_asset_exist(full_pkg):
            existing = u.load_asset(full_pkg)
            if existing:
                old_imp = existing.get_editor_property("asset_import_data")
                if old_imp:
                    old_imp.convert_scene = True
                    old_imp.convert_scene_unit = True
                    old_imp.import_uniform_scale = float(entry.get("import_uniform_scale", 1.0))
                    old_imp.set_editor_property("use_default_sample_rate", False)
                    old_imp.set_editor_property("custom_sample_rate", fps)

        task = u.AssetImportTask()
        task.filename = str(src_fbx)
        task.destination_path = dest_path
        task.destination_name = asset_name
        task.factory = u.FbxFactory()
        task.options = opts
        task.automated = True
        task.save = False
        task.replace_existing = True
        task.replace_existing_settings = True
        at.import_asset_tasks([task])

        if not task.imported_object_paths:
            raise RuntimeError(f"UE5 FBX animation import failed for {src_fbx}")

        clip = u.load_asset(full_pkg)
        if not clip:
            raise RuntimeError(f"Imported AnimSequence could not be loaded: {full_pkg}")

        clip.set_editor_property("enable_root_motion", enable_rm)
        clip.set_editor_property("force_root_lock", force_lock)
        try:
            clip.set_editor_property("loop", loop)
        except Exception:
            pass
        if preview_mesh:
            clip.set_preview_skeletal_mesh(preview_mesh)

        for curve_name, values in (entry.get("curves") or {}).items():
            if u.AnimationLibrary.does_curve_exist(clip, curve_name, u.RawCurveTrackTypes.RCT_FLOAT):
                u.AnimationLibrary.remove_curve(clip, curve_name)
            u.AnimationLibrary.add_curve(clip, curve_name)
            u.AnimationLibrary.add_float_curve_keys(clip, curve_name, [i / float(fps) for i in range(len(values))], values)

        for mk, mv in (entry.get("metadata") or {}).items():
            lib.set_metadata_tag(clip, str(mk), str(mv))
        lib.set_metadata_tag(clip, "Pipeline", "FPSGAME MotionPipeline (Colab + Blender 60fps)")

        if not lib.save_loaded_asset(clip, False):
            raise RuntimeError(f"Failed saving AnimSequence: {full_pkg}")
        lib.save_loaded_asset(skeleton, False)

        play_len = float(clip.get_play_length()) if hasattr(clip, "get_play_length") else 0.0
        imported_records.append(
            {
                "asset_path": clip.get_path_name(),
                "source_fbx": str(src_fbx),
                "skeleton": skel_path,
                "fps": fps,
                "play_length_sec": round(play_len, 4),
                "loop": loop,
                "enable_root_motion": enable_rm,
                "force_root_lock": force_lock,
            }
        )
        print(f"IMPORTED_ANIM {clip.get_path_name()} ({play_len:.2f}s @ {fps}fps)", flush=True)

    receipt = {
        "schema_version": 1,
        "imported_at": utc_now_iso(),
        "project": str(proj_file),
        "spec": str(spec_path),
        "runtime_tested": False,
        "animations": imported_records,
    }
    receipt_path.parent.mkdir(parents=True, exist_ok=True)
    receipt_path.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"MOTION_IMPORT_RECEIPT -> {receipt_path}", flush=True)


if __name__ == "__main__":
    main()
