"""Build the authoritative weapon/shared asset path registry for the async preloader.

The equipment loads that stall the frame read their paths from compile-time
constants in the weapon family headers (for example PKMWeaponAssets::MeshPath),
not from any asset the preloader can walk to. Those literals are the source of
truth, so the registry is generated from them rather than hand-maintained.

Two things are surfaced:
  * literal paths used by runtime player/equipment code, plus equipment paths
    referenced by other runtime consumers (for example the gunsmith UI)
  * every Printf-built path template, which CANNOT be enumerated this way and
    therefore has to be handled by the owning family if it ever loads slowly

Usage:
  python generate_preload_registry.py            # report only
  python generate_preload_registry.py --write     # write the generated header
"""

import argparse
import re
from pathlib import Path

LITERAL = re.compile(r'TEXT\(\s*"(/Game/[^"]+)"')
DYNAMIC = re.compile(r'Printf\(\s*TEXT\(\s*"(/Game/[^"]*%s[^"]*)"')

GENERATED = "Source/FPSGAME/Characters/FPSPreloadAssetRegistry.gen.h"
EQUIPMENT_ROOTS = ("/Game/Weapons/", "/Game/Characters/", "/Game/Items/")
TOOL_SOURCE_MARKERS = ("commandlet", "authoring", "audit", "diagnosis", "regression", "test")


def is_player_source(source: Path, root: Path) -> bool:
    relative = source.relative_to(root)
    return relative.parts[0] in ("Weapons", "Characters") or (
        len(relative.parts) == 1
        and source.name.startswith(("FPSGAMECharacter", "FPSPlayer", "FPSWeapon"))
    )


def collect(root: Path):
    """Returns (concrete paths, dynamic templates).

    A literal regex matches inside Printf(TEXT("...")) too, but those strings are
    format templates rather than loadable paths -- TEXT("/Game/Weapons/QBZ191/%s/...")
    is not a package. They are split out by the '%' check so the registry only ever
    holds paths that FSoftObjectPath can actually resolve.
    """
    literals, dynamic = set(), []
    for source in sorted(list(root.rglob("*.h")) + list(root.rglob("*.cpp"))):
        # Generated output is not an input: otherwise retired asset paths keep
        # seeding themselves back into every subsequent registry generation.
        if source.name == Path(GENERATED).name or any(
            marker in source.stem.lower() for marker in TOOL_SOURCE_MARKERS
        ):
            continue
        # A literal in a monster authoring comparison is not a player preload
        # dependency. The old whole-module scan retained obsolete M07 revisions,
        # world assets and unrelated systems for the entire GameInstance lifetime.
        player_source = is_player_source(source, root)
        text = source.read_text(encoding="utf-8", errors="replace")
        for found in LITERAL.findall(text):
            if not player_source and not found.startswith(EQUIPMENT_ROOTS):
                continue
            if "%" in found:
                dynamic.append((source.name, found))
            else:
                literals.add(found)
    return literals, dynamic


def woven_candidate(root, destination):
    """Merge just the six Woven constants into an independent copy of the current registry."""
    prefix = "/Game/Items/MagicScroll/Woven/"
    sources = ("Items/EquipmentPlans.h", "Items/AlchemyPlans.h", "Items/ModificationPlans.h",
               "UI/ColdSteelPickupConsumable.cpp")
    expected = {"SM_WovenScroll", "MI_DesignGold", "MI_DesignRed", "MI_EnchantBlue",
                "MI_CraftIvory", "MI_AlchemyGreen"}
    paths = {p.split(".")[0] for s in sources
             for p in LITERAL.findall((root / s).read_text(encoding="utf-8-sig"))
             if p.startswith(prefix) and "%" not in p}
    if paths != {prefix + name for name in expected}:
        raise ValueError("The Woven pickup contract has changed")
    registry = root / "Characters" / Path(GENERATED).name
    raw = registry.read_bytes()
    lines = raw.decode("utf-8").splitlines(keepends=True)
    entries = [(n, match.group(1)) for n,line in enumerate(lines)
               if (match := re.fullmatch(r'\s*TEXT\("([^"]+)"\),\s*',line))]
    positions = [n for n, path in entries if path.startswith(prefix)]
    count = [n for n,line in enumerate(lines) if "constexpr int32 PathCount =" in line]
    if not positions or len(count)!=1 or positions != list(range(min(positions),max(positions)+1)):
        raise ValueError("Unexpected registry structure")
    if len(entries)!=len(set(p for _,p in entries)) or any(p not in paths for _,p in entries if p.startswith(prefix)):
        raise ValueError("Unknown or duplicated entries, preserve this file for review")
    total = len(entries) - len(positions) + len(paths)
    lines[count[0]] = re.sub(r"PathCount = [0-9]+;", f"PathCount = {total};", lines[count[0]])
    template = lines[positions[0]]
    first = next(p for n,p in entries if n==positions[0])
    lines[min(positions):max(positions)+1] = [template.replace(first,p) for p in sorted(paths)]
    if registry.read_bytes()!=raw or destination.resolve()==registry.resolve():
        raise ValueError("Changed registry or non-isolated destination")
    with destination.open("xb") as output:
        output.write("".join(lines).encode("utf8"))
    print("Woven candidate:", destination, total, "paths")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default="Source/FPSGAME")
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--woven-output", type=Path, help="Produce a Woven-only candidate in a new file")
    args = ap.parse_args()
    if args.woven_output:
        if args.write:
            ap.error("Use either --write or --woven-output")
        return woven_candidate(Path(args.root), args.woven_output)

    root = Path(args.root)
    literals, dynamic = collect(root)
    print(f"concrete paths  : {len(literals)}")
    print(f"dynamic templates: {len(dynamic)}")

    print("\ndynamic (not statically enumerable -- these need a per-family list):")
    for name, template in sorted(dynamic):
        print(f"  {name:44} {template}")

    if not args.write:
        return

    # Package paths only: the registry is handed to FSoftObjectPath, which resolves
    # the object name from the package.
    def is_loadable(path: str) -> bool:
        """Rejects fragments produced by string concatenation rather than a whole path.

        TEXT("/Game/Weapons/QBZ191/Attachments20260913/SM_QBZ191_") + Name yields a
        literal that ends in a separator or underscore; no package looks like that.
        """
        if path.endswith("/") or path.endswith("_"):
            return False
        leaf = path.rsplit("/", 1)[-1]
        return bool(leaf)

    packages = sorted({p.split(".")[0] for p in literals if is_loadable(p)})
    lines = [
        "// GENERATED by Tools/Performance/generate_preload_registry.py -- do not edit.",
        "//",
        "// Runtime player/equipment literals only; authoring and diagnostic sources",
        "// do not create preload dependencies. Inventory and body-config references",
        "// are collected separately and admitted before these optional candidates.",
        "#pragma once",
        "",
        "#include \"CoreMinimal.h\"",
        "",
        "namespace FPSPreloadRegistry",
        "{",
        f"    inline constexpr int32 PathCount = {len(packages)};",
        "    inline const TCHAR* const Paths[] = {",
    ]
    lines += [f'        TEXT("{path}"),' for path in packages]
    lines += [
        "    };",
        "}",
        "",
    ]
    out = Path(GENERATED)
    out.write_text("\n".join(lines), encoding="utf-8")
    print(f"\nwrote {out} ({len(packages)} packages)")


if __name__ == "__main__":
    main()
