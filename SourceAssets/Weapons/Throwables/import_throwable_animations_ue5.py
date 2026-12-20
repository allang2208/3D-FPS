"""Headless UE 5.8 importer for the 120 fps throwable library.

Package root: /Game/Weapons/Throwables/Animations/
Skeleton:     /Game/Weapons/AzureRunesword20260913/SK_AzureRunesword_Manny_Skeleton
Preview Mesh: /Game/Weapons/FrostCrystalSword20260915/Modules20260915/SK_FrostSword_Arms

Run via UnrealEditor-Cmd (while UE Editor GUI is closed):
  "E:/Program Files (x86)/UE_5.8/Engine/Binaries/Win64/UnrealEditor-Cmd.exe" ^
    D:/FPS3D/FPSGAME/FPSGAME.uproject -run=pythonscript ^
    -script=D:/FPS3D/FPSGAME/SourceAssets/Weapons/Throwables/import_throwable_animations_ue5.py ^
    -unattended -nosplash -NullRHI
"""
import json
import os
from pathlib import Path
import unreal as u

SRC_DIR = Path(u.Paths.project_dir()).resolve() / "SourceAssets/Weapons/Throwables"
CLIPS_DIR = SRC_DIR / "Clips"
RECEIPT_DIR = Path(os.environ.get("THROW_RECEIPT_DIR", "F:/FPSGAMEData/ArtProduction/Throwables/CODQuickThrow_V1"))
RECEIPT_DIR.mkdir(parents=True, exist_ok=True)

PKG_ROOT = "/Game/Weapons/Throwables/Animations"
ARMS_PATH = "/Game/Weapons/FrostCrystalSword20260915/Modules20260915/SK_FrostSword_Arms"
SKELETON_PATH = "/Game/Weapons/AzureRunesword20260913/SK_AzureRunesword_Manny_Skeleton"
REVISION = "CODQuickThrowAnim_V16_SmoothPinPull_20261216"
GRIP_REVISION = "GripV17_20261218"
GRIP_BC = PKG_ROOT + "/BC_ThrowableArms"

CLIP_NAMES = [
    "A_Throw_Frag_DrawPinPull",
    "A_Throw_Frag_CookIdle",
    "A_Throw_Frag_Release",
    "A_Throw_Frag_QuickThrow",
    "A_Throw_Frag_Cancel",
    "A_Throw_Frag_HeldDraw",
    "A_Throw_Frag_HeldIdle",
    "A_Throw_Frag_HeldWalk",
    "A_Throw_Frag_HeldSprint",
    "A_Throw_Frag_HeldHolster",
    "A_Throw_Upright_Draw",
    "A_Throw_Upright_HoldIdle",
    "A_Throw_Upright_Release",
    "A_Throw_Spear_Draw",
    "A_Throw_Spear_ChargeHold",
    "A_Throw_Spear_Release",
]

_ONLY_RAW = os.environ.get("THROW_ONLY_CLIPS", "").strip()
if _ONLY_RAW:
    selected = [c.strip() for c in _ONLY_RAW.split(",") if c.strip()]
    if not selected or not set(selected).issubset(CLIP_NAMES):
        raise ValueError("Unknown throwable clip selection")
    CLIP_NAMES = selected

A = u.AssetToolsHelpers.get_asset_tools()
L = u.EditorAssetLibrary

arms = u.load_asset(ARMS_PATH)
skeleton = u.load_asset(SKELETON_PATH)
if not arms or not skeleton:
    raise RuntimeError(f"Missing SK_FrostSword_Arms or skeleton: arms={arms}, skeleton={skeleton}")

def grip_compression():
    # The 100x rig root magnifies translation quantization. Scope precision
    # to this family and optimize against the actual first-person arms.
    if L.does_asset_exist(GRIP_BC):
        return u.load_asset(GRIP_BC)
    settings = L.duplicate_asset("/ACLPlugin/ACLAnimBoneCompressionSettings", GRIP_BC)
    if not settings:
        raise RuntimeError(f"Cannot create {GRIP_BC}")
    settings.set_editor_property("error_threshold", 0.00001)
    settings.set_editor_property("force_below_threshold", True)
    for codec in settings.get_editor_property("codecs"):
        codec.set_editor_property("ErrorThreshold", 0.00001)
        codec.set_editor_property("OptimizationTargets", [arms])
        codec.set_editor_property("KeyframeStrippingProportion", u.PerPlatformFloat(0.0))
        codec.set_editor_property("KeyframeStrippingThreshold", u.PerPlatformFloat(0.0))
    if not L.save_loaded_asset(settings, False):
        raise RuntimeError(f"Cannot save {GRIP_BC}")
    return settings


grip_names = {name for name in CLIP_NAMES if name.startswith("A_Throw_Frag_")}
grip_bc = grip_compression() if grip_names else None
if grip_names and not grip_bc:
    raise RuntimeError(f"Missing {GRIP_BC}")
receipt = dict(revision=GRIP_REVISION if grip_names else REVISION, complete=False, animations={}, assets=[])
if grip_bc:
    receipt["grip_compression"] = grip_bc.get_path_name()

for name in CLIP_NAMES:
    src = CLIPS_DIR / f"{name}.json"
    if not src.exists():
        raise RuntimeError(f"Missing clip JSON: {src}")
    data = json.loads(src.read_text("utf-8"))
    path = f"{PKG_ROOT}/{name}"
    seq = u.load_asset(path)
    if not seq:
        factory = u.AnimSequenceFactory()
        factory.set_editor_property("target_skeleton", skeleton)
        factory.set_editor_property("preview_skeletal_mesh", arms)
        seq = A.create_asset(name, PKG_ROOT, u.AnimSequence, factory)
        if not seq:
            raise RuntimeError(f"Cannot create AnimSequence {path}")

    authored_rate = u.FrameRate(numerator=int(data["fps"]), denominator=1)
    seq.get_editor_property("platform_target_frame_rate").set_editor_property("default", authored_rate)
    controller = seq.get_editor_property("controller")
    if controller is None:
        controller = u.AnimDataController()
        controller.set_model(seq.get_editor_property("data_model_interface"))

    frames = data["frames"]
    controller.open_bracket(f"CODThrow {name}", False)
    try:
        controller.remove_all_bone_tracks(False)
        controller.set_frame_rate(authored_rate, False)
        controller.set_number_of_frames(u.FrameNumber(value=len(frames) - 1), False)
        for bone in data["bones"]:
            if not controller.add_bone_curve(bone, False):
                raise RuntimeError(f"Cannot add bone track {bone}")
            keys = [f[bone] for f in frames]
            ok = controller.set_bone_track_keys(
                bone,
                [u.Vector(*k[0]) for k in keys],
                [u.Quat(k[1][1], k[1][2], k[1][3], k[1][0]) for k in keys],
                [u.Vector(*k[2]) for k in keys],
                False,
            )
            if not ok:
                raise RuntimeError(f"Cannot key bone track {bone}")
    finally:
        controller.close_bracket(False)

    seq.set_preview_skeletal_mesh(arms)
    seq.set_editor_property("enable_root_motion", False)
    seq.set_editor_property("force_root_lock", False)
    L.set_metadata_tag(seq, "Throwable.AuthorSource", str(src))
    if name in grip_names:
        seq.set_editor_property("bone_compression_settings", grip_bc)
    L.set_metadata_tag(seq, "Throwable.Revision", GRIP_REVISION if name in grip_names else REVISION)
    if not u.WeaponAnimationAuthoring.finalize_authored_animation(seq):
        raise RuntimeError(f"Cannot finalize animation {path}")
    if not L.save_loaded_asset(seq, False):
        raise RuntimeError(f"Cannot save animation {path}")

    reloaded = u.load_asset(path)
    expected_sec = (len(frames) - 1) / float(data["fps"])
    if not reloaded or abs(reloaded.get_play_length() - expected_sec) > 0.01:
        raise RuntimeError(f"Readback failed for {path}: got {reloaded.get_play_length() if reloaded else None} vs {expected_sec}")

    receipt["assets"].append(reloaded.get_path_name())
    receipt["animations"][path] = dict(
        revision=GRIP_REVISION if name in grip_names else REVISION,
        archetype=data.get("archetype", ""),
        frames=len(frames),
        fps=int(data["fps"]),
        seconds=round(expected_sec, 4),
        play_length=round(float(reloaded.get_play_length()), 4),
        loop=bool(data.get("loop", False)),
        events=data.get("events", {}),
    )
    u.log(f"THROW_ANIM_SAVED {path} ({reloaded.get_play_length():.3f}s)")

receipt["complete"] = True
(RECEIPT_DIR / "import_receipt.json").write_text(json.dumps(receipt, indent=2), encoding="utf-8")
u.log(f"THROW_ALL_IMPORTED total={len(receipt['assets'])}")
