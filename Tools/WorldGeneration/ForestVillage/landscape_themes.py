"""Editor & standalone entry point for the 4 standard landscape PCG themes
(丘陵景观 / 道路景观 / 河流湖泊景观 / 平原景观).
"""
import json
import os
import runpy
from pathlib import Path

try:
    import unreal as u
except ImportError:
    u = None

catalog = json.loads(Path(__file__).with_suffix(".json").read_text(encoding="utf-8-sig"))


def preset(name):
    for theme in catalog["themes"]:
        if name in (theme["name"], theme["id"], *theme["aliases"]):
            return theme
    raise ValueError("Choose 丘陵景观, 道路景观, 河流湖泊景观 or 平原景观 (草原景观)")


def source_root():
    configured = os.environ.get("FPS_FOREST_THEMES_SOURCE")
    if configured:
        return Path(configured)
    if u is not None:
        project = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir()))
        local = project / catalog["source"]
        if local.is_dir():
            return local
    return Path(__file__).resolve().parents[3] / catalog["source"]


def point_input(theme, source):
    folder = Path(source) if source is not None else source_root() / theme["id"]
    if (folder / "theme.id").read_text(encoding="ascii").strip() != theme["id"]:
        raise ValueError("Wrong point set for " + theme["name"])
    files = ["planting.bin", "reference-meshes.txt"]
    if theme["id"] == "HillsLandscape":
        files += ["harvest-trees.f32", "study-granite.i32"]
    for f in files:
        if not (folder / f).is_file():
            raise FileNotFoundError(folder / f)
    return str(folder / "planting.bin")


def verify(name, source=None):
    """Verify a standard theme's on-disk source folder, metadata & UE Content assets (works inside or outside UE)."""
    theme = preset(name)
    folder = Path(source) if source is not None else source_root() / theme["id"]
    bin_path = Path(point_input(theme, source))
    project_root = Path(__file__).resolve().parents[3]
    content_root = project_root / "Content"

    issues = []
    if not (folder / "theme.json").is_file():
        issues.append(f"MISSING_THEME_JSON:{folder / 'theme.json'}")
    tmeta = json.loads((folder / "theme.json").read_text(encoding="utf-8")) if (folder / "theme.json").is_file() else {}
    bin_size = bin_path.stat().st_size
    if bin_size % 20 != 0:
        issues.append(f"BAD_BIN_STRIDE:{bin_size}")
    n_points = bin_size // 20
    if "total_instances" in tmeta and int(tmeta["total_instances"]) != n_points:
        issues.append(f"POINT_COUNT_MISMATCH:bin={n_points},json={tmeta['total_instances']}")

    ref_lines = [l.strip() for l in (folder / "reference-meshes.txt").read_text(encoding="utf-8").splitlines() if l.strip()]
    missing_assets = []
    for obj_path in ref_lines:
        pkg = obj_path.split(".")[0]
        if pkg.startswith("/Game/"):
            rel = pkg[len("/Game/"):] + ".uasset"
            if not (content_root / rel).is_file():
                missing_assets.append(pkg)
    if missing_assets:
        issues.append(f"MISSING_REF_MESHES:{len(missing_assets)}:{missing_assets[:5]}")

    for key, linfo in theme.get("layers", {}).items():
        gpath = linfo.get("graph", "")
        if gpath.startswith("/Game/"):
            rel = gpath[len("/Game/"):] + ".uasset"
            if not (content_root / rel).is_file():
                issues.append(f"MISSING_LAYER_GRAPH:{gpath}")

    g_main = theme.get("graph", "")
    if g_main.startswith("/Game/") and not (content_root / (g_main[len("/Game/"):] + ".uasset")).is_file():
        issues.append(f"MISSING_MAIN_GRAPH:{g_main}")

    if theme["id"] == "PlainsLandscape":
        for req_f in ("grass-slots.json", "theme-standard-recipe.json"):
            if not (folder / req_f).is_file():
                issues.append(f"MISSING_STANDARD_SPEC:{req_f}")
        near_g = theme["resources"].get("grass_graph", "")
        if near_g.startswith("/Game/") and not (content_root / (near_g[len("/Game/"):] + ".uasset")).is_file():
            issues.append(f"MISSING_NEAR_GRASS_GRAPH:{near_g}")

    return {
        "theme": theme["id"],
        "name": theme["name"],
        "standard_version": theme.get("standard_version", tmeta.get("standard_version", "")),
        "points": n_points,
        "reference_meshes": len(ref_lines),
        "passed": len(issues) == 0,
        "issues": issues,
    }


def _bake(requests):
    if u is None:
        raise RuntimeError("_bake must be called inside Unreal Editor Python")
    # Resolve sources before touching the shared map; a multi-theme build saves it only once.
    inputs = [(theme, point_input(theme, source)) for theme, source in requests]
    save = u.EditorLoadingAndSavingUtils
    world = save.load_map(catalog["map"])
    if not u.get_editor_subsystem(u.LevelEditorSubsystem).set_current_level_by_name("L_ForestPathVillage"):
        raise RuntimeError("Cannot select persistent forest village map")
    actors = u.get_editor_subsystem(u.EditorActorSubsystem).get_all_level_actors()
    region = next(a for a in actors if isinstance(a, u.ForestVillageRegion) and a.get_path_name().startswith(catalog["map"] + "."))
    templates = [
        c for a in actors if isinstance(a, u.PCGVolume) and "/L_ForestPathForest." in a.get_path_name()
        for c in a.get_components_by_class(u.InstancedStaticMeshComponent)
    ]
    for theme, file in inputs:
        if not templates or not region.bake_vegetation(file, templates, theme["id"]):
            raise RuntimeError("Could not rebuild " + theme["name"])
    if not save.save_map(world, catalog["map"]):
        raise RuntimeError("Cannot save landscape theme changes")

    for theme, file in inputs:
        if theme["id"] != "HillsLandscape":
            continue
        project = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()
        code = project / "Source/FPSGAME/WorldGeneration"
        output = project / "Saved/ForestEntryBake/ForestEntryReplacements.inl"
        if (code / "ForestEntryReplacementIndex.cpp").is_file() and code.resolve().is_relative_to(project):
            output = code / output.name
        if os.environ.get("FPS_FOREST_ENTRY_TABLE_OUT"):
            output = Path(os.environ["FPS_FOREST_ENTRY_TABLE_OUT"])
        # Use the already loaded trail actors. A staging host owns its own output.
        try:
            recipe = runpy.run_path(str(Path(__file__).with_name("bake_entry_replacements.py")))
            recipe["write_index"](u.get_editor_subsystem(u.EditorActorSubsystem).get_all_level_actors(), Path(file).parent, output)
        except Exception as error:
            if os.environ.get("FPS_FOREST_ENTRY_TABLE_OUT"):
                raise
            u.log_warning(f"Hills theme saved; entry table was not updated ({error}). Changed components use the live scan.")
        else:
            u.log(f"Forest entry replacement table: {output}")


def build(name, source=None):
    """Rebuild only the selected PCG component in the authoring host."""
    theme = preset(name)
    _bake([(theme, source)])
    return theme["graph"]


def build_all():
    """Explicitly compose all saved standard landscape themes, including any independent theme edits."""
    _bake([(theme, None) for theme in catalog["themes"]])


if __name__ == "__main__":
    print(build(os.environ["FPS_LANDSCAPE_THEME"]))
