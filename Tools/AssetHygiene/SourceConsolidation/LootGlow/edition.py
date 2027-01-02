"""Build a self-contained pair of LootFX inputs under an unused commandlet host."""
from hashlib import sha256
from pathlib import Path
import json
import os
import sys

ROOT = Path(__file__).resolve().parents[4]
PROJECT = next(p for p in (ROOT, *ROOT.parents) if (p / "FPSGAME.uproject").is_file())
MASTERS = ROOT / "SourceAssets/ProductionMasters_20261228/LootGlowEditions"
TARGETS = ("M_LootBeam", "M_LootCenter")
AUTHOR = ROOT / "Tools/AssetPipeline/build_loot_glow.py"


def inputs():
    paths = [AUTHOR, Path(__file__).resolve(), MASTERS / "graph.json"]
    paths += [MASTERS / (key + ".hlsl") for key in TARGETS]
    paths += sorted(MASTERS.glob("LFX-*.json"))
    if len(paths) != 8 or any(p.resolve() != p or not p.is_file() for p in paths):
        raise ValueError("Expected the complete authoring set")
    return {p.relative_to(ROOT).as_posix(): sha256(p.read_bytes()).hexdigest() for p in paths}


def recipes():
    graph = json.loads((MASTERS / "graph.json").read_bytes())
    if graph["folder"] != "/Game/Items/LootFX" or tuple(graph["targets"]) != TARGETS:
        raise ValueError("Expected the approved pair")
    code = {}
    for key, item in graph["targets"].items():
        source = (MASTERS / (key + ".hlsl")).read_bytes()
        if sha256(source).hexdigest() != item["sha256"]:
            raise ValueError("Unregistered shader change in " + key)
        code[key] = source.decode("ascii")
    return graph, code


def signature(path, code):
    data = path.read_bytes()
    name = path.stem
    expected = ["/Game/Items/LootFX/" + name, "LootColor", "Intensity",
                "BLEND_Additive", "MSM_Unlit", "CMOT_Float1", code]
    expected += ["MaterialExpression" + node for node in
                 ("Custom", "DepthFade", "EyeAdaptationInverse", "Multiply",
                  "ScalarParameter", "TextureCoordinate", "Time", "VectorParameter")]
    if not all(value.encode("ascii") in data for value in expected):
        raise ValueError("Mismatched package or graph: " + str(path))
    return {"bytes": len(data), "sha256": sha256(data).hexdigest(),
            "code": sha256(code.encode("ascii")).hexdigest(), "markers": len(expected)}


def prepare(host):
    target = host.absolute()
    if (os.path.lexists(target) or target.resolve() != target
            or not target.is_relative_to(PROJECT / "Work") or ".." in host.parts):
        raise ValueError("Supply a new directory below FPSGAME/Work")
    recipes()
    manifest = inputs()
    target.mkdir(parents=True, exist_ok=False)
    (target / "Content").mkdir()
    with (target / "LootGlow.json").open("x", encoding="utf8") as out:
        json.dump(dict(root=ROOT.as_posix(), inputs=manifest), out, indent=2)
    plugins = [dict(Name=k, Enabled=True) for k in ("PythonScriptPlugin", "EditorScriptingUtilities")]
    with (target / "LootGlow.uproject").open("x", encoding="utf8") as out:
        json.dump(dict(FileVersion=3, EngineAssociation="5.8", Plugins=plugins), out, indent=2)


if __name__ == "__main__":
    prepare(Path(sys.argv[1]))
