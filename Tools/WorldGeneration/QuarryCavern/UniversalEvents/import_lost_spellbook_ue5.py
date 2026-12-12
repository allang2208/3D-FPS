"""UE commandlet. Import only LostSpellbook assets. Reuse the existing book & shrine materials."""
from pathlib import Path
import json
import sys
import unreal as u

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here))
import lost_spellbook_import_support as shrine
sys.path.insert(0,str(here.parents[2]/"Monsters/MagicCrystalObelisk"))
import mine_render_policy as render_policy

art = (here.parents[3] / "Content").resolve().parent / "ArtProduction"
src = art / "SourceAssets/WorldGeneration/QuarryCavern/UniversalEvents/LostSpellbook"
batch = art / "QuarryCavern/LostSpellbook_20261212"
batch.mkdir(parents=True, exist_ok=True)
name = "SM_DungeonEvent_LostSpellbook"


def trim(suffix, color, metal, roughness, glow):
    mat = shrine.make_or_replace_material(shrine.DST_MAT, "M_CAV_LostSpellbook_" + suffix, nanite=False)
    for i, (pin, value) in enumerate((
        (u.MaterialProperty.MP_BASE_COLOR, color),
        (u.MaterialProperty.MP_METALLIC, metal),
        (u.MaterialProperty.MP_ROUGHNESS, roughness),
        (u.MaterialProperty.MP_EMISSIVE_COLOR, glow),
    )):
        if isinstance(value, tuple):
            node = shrine.node(mat, u.MaterialExpressionConstant3Vector, -360, i*145,
                               constant=u.LinearColor(*value, 1.0))
        else:
            node = shrine.node(mat, u.MaterialExpressionConstant, -360, i*145, r=value)
        shrine.ed.connect_material_property(node, "", pin)
    shrine.compile_and_save(mat)
    return mat


stone = {"BlueCrystal": shrine.must_load(shrine.REUSED_MATS["blue_cry"]),
         "CrystalHostRock": shrine.must_load(shrine.REUSED_MATS["host_rock"]),
         "AltarStone": shrine.must_load(shrine.DST_MAT + "/M_CAV_BrokenDagger_AltarRock"),
         "GravelBase": shrine.must_load(shrine.REUSED_MATS["mine_floor"])}
book = {"BookCover": shrine.must_load("/Game/Weapons/SpellbookEvildeer20261009/Materials/M_BookCover"),
        "IndigoLeather": trim("Indigo", (.009, .014, .043), .04, .62, (.0, .0, .0)),
        "GoldInscription": trim("Gold", (.92, .54, .15), .59, .32, (.74, .37, .085))}
saved = {}
for asset, slots, nanite in [(name, stone, True), (name + "_Book", book, False)]:
    pkg, size, _, _ = shrine.import_mesh(src / (asset + ".fbx"), asset, slots, nanite, 4 if nanite else 0, True)
    if asset.endswith("_Book"):render_policy.reduce_detail(shrine.must_load(pkg))
    saved[pkg] = {"size_cm": size, "slots": {k: v.get_path_name() for k, v in slots.items()}}
(batch / "import.json").write_text(json.dumps(saved, indent=2), encoding="utf-8")
