"""Frame the full elongated R15 exterior with the existing gunsmith icon recipe."""
import argparse
import json
from pathlib import Path
import runpy


HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[3]
AKM = HERE.parents[1]


def stage(blender, art, batch):
    model = json.loads((art / "R15_SurfaceReady.json").read_text(encoding="utf8"))
    recipe = AKM / "IronSturgeonR6/Icon/build_icon.py"
    directory = batch / "Icon"
    directory.mkdir(exist_ok=True)
    # Freeze the same lighting, framing and grayscale treatment. Only the
    # framing distance is enlarged for the 40% longer front.
    source = recipe.read_text(encoding="utf8").replace(
        "camera_data.ortho_scale = .79", "camera_data.ortho_scale = 1.04").replace(
        "project = Path(__file__).resolve().parents[4]", f"project = Path({str(PROJECT)!r})")
    renderer = directory / "render_icon.py"
    renderer.write_text(source, encoding="utf8")
    runpy.run_path(str(renderer))["build"](blender, art / model["glb"], directory)


def install(art, batch):
    model = json.loads((art / "R15_SurfaceReady.json").read_text(encoding="utf8"))
    directory = batch / "Icon"
    ops = runpy.run_path(str(batch / "publish_mesh.py"))
    target_rel = Path("ColdSteelData/AttachmentIcons20260913/FramedFirearms/ue_akm_receiver_iron_sturgeon_red_ridge.png")
    staged, target = directory / target_rel.name, PROJECT / "Content" / target_rel
    record = json.loads((batch / "published.json").read_text(encoding="utf8"))
    if record["revision"] != model["revision"]:
        raise RuntimeError("R15 cosmetic mesh must be published before its thumbnail")
    r14_record = json.loads((AKM / "IronSturgeonR14/UEImport/import_receipt.json").read_text(encoding="utf8"))
    r14 = json.loads((Path(r14_record["batch"]) / "delivery.json").read_text(encoding="utf8"))
    old = r14["icon"]["sha256"]
    new = ops["digest"](staged)
    current = ops["digest"](target)
    if current not in (old, new):
        raise RuntimeError("Current gunsmith thumbnail differs from the R14 and R15 outputs")
    backup = batch / "Before" / target_rel
    if current != new:
        ops["atomic_copy"](target, backup)
        ops["atomic_copy"](staged, target)
    ops["write_json"](batch / "icon.json", {"path": target.as_posix(), "before": old, "after": new,
                      "backup_R14": backup.as_posix(), "model": (art / model["glb"]).as_posix()})


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["stage", "publish"])
    parser.add_argument("art", type=Path)
    parser.add_argument("batch", type=Path)
    parser.add_argument("--blender", type=Path)
    args = parser.parse_args()
    if args.action == "stage":
        stage(args.blender, args.art, args.batch)
    else:
        install(args.art, args.batch)
