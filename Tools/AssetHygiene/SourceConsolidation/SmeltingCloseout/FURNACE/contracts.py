"""Source FBX, UE editor-layer and live-use bindings read only after production."""
from pathlib import Path
import hashlib
import json
import re
import struct
import numpy as np

from compare import fbx, child, arr, props, arrays, expanded, source_payload, sha, need

ROOT = Path(__file__).resolve().parents[5]
CONTENT = ROOT / "Content"
WORLD = ROOT / "Source/FPSGAME/WorldGeneration"
SOURCE = ROOT / "SourceAssets"
FURNACE = SOURCE / "BlastFurnace20260923"
CAST = SOURCE / "FurnaceCasting20260926"


def data(p):
    return json.loads(p.read_bytes())


def tag_value(blob, name):
    key = name.encode("ascii") + b"\0"
    i = blob.rindex(key) + len(key)
    n, = struct.unpack_from("<i", blob, i)
    need(1 < n < 128, name)
    return blob[i+4:i+3+n].decode("ascii")


def import_md5(pack, source):
    blob = pack.read_bytes()
    i = blob.rindex(b"AssetImportData\0") + 16
    n, = struct.unpack_from("<i", blob, i)
    record, = json.loads(blob[i+4:i+3+n])
    need((pack.parent / record["RelativeFilename"]).resolve() == source.resolve(), source)
    need(hashlib.md5(source.read_bytes()).hexdigest() == record["FileMD5"], source)
    return record["FileMD5"]


def mesh(fresh, approved, package, body):
    current, slots, settings = fbx(fresh)
    baseline, original_slots, original_settings = fbx(approved)
    name = fresh.stem
    need([name] == list(current) == list(baseline), name)
    need(settings == original_settings and slots == original_slots, name)
    need(settings["UnitScaleFactor"] == [100.] and settings["UpAxis"] == [2], name)
    obj, node = current[name]
    ref, refnode = baseline[name]
    need(props(node) == props(refnode), name)
    left, right = arrays(obj), arrays(ref)
    need(left.keys() == right.keys(), name)
    identical, residual = [], {}
    for layer, values in left.items():
        if np.array_equal(values, right[layer]):
            identical.append(layer)
        else:
            # Reopening the packed master recomputes tangent space with float precision.
            need(body and ("LayerElementTangent/" in layer or "LayerElementBinormal/" in layer), layer)
            residual[layer] = float(np.max(abs(values - right[layer])))
            need(residual[layer] < 3e-7, (layer, residual[layer]))
    need(len(left) == 11, list(left))
    e, layout, digest = source_payload(package)
    need(slots == layout["names"]["PolygonGroups__ImportedMaterialSlotName"], slots)
    pos = arr(obj,b"Vertices").reshape(-1,3) * [100,-100,100]
    ix = arr(obj,b"PolygonVertexIndex")
    need(np.all((ix < 0).reshape(-1, 3) == [False,False,True]), "Not all triangles")
    source_faces = np.where(ix < 0, ~ix, ix).reshape(-1,3)
    instances = e["Triangles__VertexInstanceIndex"]
    ue_faces = e["VertexInstances__VertexIndex"][instances]
    unique = {tuple(x) for x in ue_faces}
    keep = np.asarray([tuple(x) in unique for x in source_faces])
    need(np.array_equal(source_faces[keep], ue_faces), "UE oriented faces")
    omitted = np.flatnonzero(~keep)
    need(len(omitted) == (58 if body else 0), omitted)
    tiny = []
    if len(omitted):
        tri = pos[source_faces[omitted]]
        area = np.linalg.norm(np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0]),axis=1) / 2
        need(np.all((area > 0) & (area < .00005)), "Not a small triangle")
        tiny = [dict(index=int(k), areaCm2=float(s)) for k,s in zip(omitted,area)]
    normal = expanded(obj,b"Normal")
    if child(child(obj,b"LayerElementNormal"), b"MappingInformationType").props[0] == b"ByVertice":
        normal = normal[source_faces.ravel()]
    uv = expanded(obj,b"UV")
    uv[:,1] = 1 - uv[:,1]
    corners = np.repeat(keep, 3)
    nc = normal[corners] * [1,-1,1]
    errors = dict(positionCm=float(np.max(abs(pos - e["Vertices__Position"]))),
                  normalComponent=float(np.max(abs(nc - e["VertexInstances__Normal"][instances.ravel()]))),
                  uv=float(np.max(abs(uv[corners] - e["VertexInstances__TextureCoordinate"][instances.ravel()]))))
    need(errors["positionCm"] < 1e-5 and errors["normalComponent"] < 3e-7 and errors["uv"] < 1e-7, errors)
    groups = arr(child(obj,b"LayerElementMaterial"),b"Materials")
    need(np.array_equal(groups[keep], e["Triangles__PolygonGroupIndex"]), "triangle materials")
    blob = package.read_bytes()
    tags = {k:tag_value(blob,k) for k in ("CollisionPrims","CollisionComplexity","NaniteEnabled","Triangles","Vertices")}
    need(int(tags["Triangles"]) == len(ue_faces), tags)
    need(tags["CollisionPrims"] == "0" and tags["NaniteEnabled"] == str(body), tags)
    need(tags["CollisionComplexity"] == ("CTF_UseComplexAsSimple" if body else "CTF_UseSimpleAndComplex"), tags)
    return dict(name=name, reference=approved.relative_to(ROOT).as_posix(), sha256=sha(approved),
                outputSHA256=sha(fresh), importedMD5=import_md5(package,approved),
                package=package.relative_to(ROOT).as_posix(), packageSHA256=sha(package),
                editorGeometrySHA256=digest, slots=slots, ueTags=tags, sourceVertices=len(pos),
                sourceTriangles=len(source_faces), ueTriangles=len(ue_faces), tinyFacesNotInUE=tiny,
                exactArrays=len(identical), exactLayers=identical, tangentResidual=residual,
                orientedFacesMatch=True, perTriangleMaterialsMatch=True, ueCornerMaxError=errors)


class Trace:
    def __init__(self):
        self.additional = {}
        self.bindings = {}

    def check(self, file, *tokens):
        file = file.resolve(strict=True)
        blob = file.read_bytes()
        for token in tokens:
            need(token.encode("utf8") in blob, (file,token))
        self.additional[file.as_posix()] = hashlib.sha256(blob).hexdigest()
        return blob

    def package(self, path, *tokens):
        need(path.startswith("/Game/") and "." not in path, path)
        p = CONTENT / (path[6:]+".uasset")
        self.check(p, path, *tokens)
        self.bindings[path] = list(tokens)
        return p


def furnace(box, trace):
    base = FURNACE / "Authored"
    fresh = box / base.relative_to(ROOT)
    model = data(fresh/"extracted.json")
    manifest = data(base/"manifest.json")
    install = data(FURNACE/"install_receipt.json")["stages"]
    drawer = data(FURNACE/"drawer-verify.json")
    texture_sources = data(base/"library-textures.json")
    need(model["dimensionCM"] == manifest["measured_dimensions_cm"] == install["mesh"]["size_cm"], model)
    need(drawer["classified_into_other_tab"] and drawer["footprint"] == manifest["footprint_cells"], drawer)
    need(model["materials"] == install["mesh"]["slots"] == manifest["material_slots"], model)
    need(set(model["materials"]) == set(texture_sources["materials"]), "material provenance")
    package = trace.package(install["mesh"]["asset"], *[s.split(".")[0] for s in install["mesh"]["materials"]])
    checked = mesh(fresh/"SM_BlastFurnace.fbx",base/"SM_BlastFurnace.fbx",package,True)
    need(checked["sourceVertices"] == model["vertices"] == manifest["topology"]["vertices"], model)
    need(checked["sourceTriangles"] == model["polygons"] == manifest["triangle_count"], model)
    channels = ("AO", "Metallic", "Normal", "Roughness", "BaseColor")
    images = {}
    for slot in model["materials"]:
        per_material = []
        for channel in channels:
            name = slot + "_" + channel
            pkg = "/Game/Props/BlastFurnace20260923/Textures/T_" + name
            per_material.append(pkg)
            src = base / "Textures" / (name + ".png")
            need(model["textures"][src.name] == sha(src) == sha(fresh/"Textures"/src.name), src)
            images[name] = dict(sha256=sha(src), md5=import_md5(trace.package(pkg),src))
        trace.package("/Game/Props/BlastFurnace20260923/Materials/M_"+slot, *per_material)
    need(len(images) == len(model["textures"]) == 35, "incomplete pack")
    trace.package(install["palette"]["palette"],install["mesh"]["asset"])
    yard = "/Game/WorldGeneration/TemperateHills/VillageBlacksmith/SmeltingYard/Wear/M_SmithFurnace"
    trace.check(WORLD/"HillsBlacksmithYard.cpp",install["mesh"]["asset"],"FurnaceBay0","FurnaceBay1",
                yard+"Brick",yard+"Stone","BlastFurnace_Firebrick","BlastFurnace_Masonry")
    for suffix in ("Brick","Stone"):
        trace.package(yard+suffix)
    smoke = data(SOURCE/"FurnaceSmoke20260924/assets.json")
    plume = smoke["saved"][0].split(".")[0]
    emitter_names = [x["name"] for x in smoke["emitters_v5"].values()]
    params = ["User."+s for s in ("Heat","Rainfall","Puff","L1Gate","Ignition","Wind","SpawnRate","DetailReduction")]
    trace.check(WORLD/"FluidPresentationSubsystem.h", plume)
    state = (WORLD/"FluidPresentationSubsystem.cpp").read_text(encoding="utf-8-sig")
    need(all(('SetVariableFloat(TEXT("'+name+'")') in state for name in params[:5]), "smoke gates")
    trace.package(plume, *emitter_names, smoke["material_reused"], *params)
    trace.package(smoke["material_reused"],smoke["atlas"])
    trace.package(smoke["atlas"])
    trace.check(ROOT/"Tools/Fluids/author_furnace_black_smoke.py",*emitter_names)
    rollback = data(SOURCE/"FurnaceSmoke20260925/backup-manifest.json")["backup"]
    need(sha(ROOT/rollback["path"]) == rollback["sha256"].lower(), "smoke v4 backup")
    need(manifest["interface_points_ue_cm"]["ChargingMouth"][:2] == smoke["throat"]["centre_local_cm"][:2], smoke)
    return dict(mesh=checked, textures=images, pack=texture_sources["source_pack"], footprint=drawer["footprint"],
                drawer="other", interfaceCm=manifest["interface_points_ue_cm"], bays=["FurnaceBay0","FurnaceBay1"],
                smokeV5=dict(centreCm=smoke["throat"]["centre_local_cm"], openingRadius=smoke["throat"]["opening_radius_cm"],
                             params=params, emitters=emitter_names, peak=smoke["peak_particles_per_plume_v5"]),
                historicalV4=rollback, productionSource="Packed editable mesh and 35 images; not an author-script rerun.",
                keep="V4 smoke rollback backup, V5 shared atlas, 7 height maps and original modeling recipe retained separately.")


def flow(box, trace):
    fresh = box / CAST.relative_to(ROOT)
    assets = data(CAST/"assets.json")
    geom = data(fresh/"geometry.json")
    need(geom == data(CAST/"geometry.json") == assets["geometry"], geom)
    base = "/Game/Fluids/FurnaceCasting20260926/"
    pair = [base+"M_Casting"+part for part in ("Stream","Pool")]
    buffered = [p+"Buffered" for p in pair]
    pkg = trace.package(base+geom["mesh"],*pair)
    for path in pair+buffered:
        trace.package(path)
    checked = mesh(fresh/(geom["mesh"]+".fbx"),CAST/(geom["mesh"]+".fbx"),pkg,False)
    need(checked["sourceTriangles"] == geom["triangles"] and checked["sourceVertices"] == geom["vertices"], geom)
    droplet = assets["niagara"].split(".")[0]
    trace.package(droplet,base+"M_CastingDroplet","User.Flow","User.ImpactHeight","User.SparkGate","User.DetailReduction")
    trace.package(base+"M_CastingDroplet")
    trace.check(WORLD/"FluidPresentationSubsystem.h",base+geom["mesh"],droplet)
    # The source digest of this shared file is maintained separately by SMT-METALS.
    init = (WORLD/"FluidPresentationSubsystem.cpp").read_text(encoding="utf-8-sig")
    required = ["AddProduct(Recipe.Output)", "!Recipe.bCampfire", "Smelting->Catalog()",
                "PickupMesh(Def,0)", "PickupMaterial(Def)", 'AddProduct(TEXT("steelIngot"))', *buffered]
    need(all(token in init for token in required), "SMT-METALS preload contract")
    trace.check(WORLD/"FurnaceCasting.cpp", *buffered, "ArrivalSeconds=.4776727", "PourSeconds=3.2",
                "SolidSeconds=5.4", "PickupMaterial(Recipe->Output)", "PickupMesh(Recipe->Output",
                "ECollisionEnabled::NoCollision", "UpdateCastingRack", "TimeRate")
    trace.check(WORLD/"CastingRack.cpp", "Lane<4", "PickupMesh(Def)", "PickupMaterial(Def)", 'TEXT("sulfurCake")',
                "IsSmeltingIngot", "Products")
    trace.check(SOURCE/"CastingStation20260926/install_buffered_materials.py", "M_CastingPoolBuffered", "M_CastingStreamBuffered")
    trace.check(ROOT/"Tools/Fluids/author_furnace_casting.py", "from author_furnace_tap_metal import ensure_emitter")
    trace.check(ROOT/"Tools/Fluids/author_furnace_tap_metal.py", "def ensure_emitter")
    trace.check(ROOT/"Tools/Fluids/furnace_material_graph.py", "def node")
    trace.check(ROOT/"Source/FPSGAME/Building/SmeltingSystem.cpp", "ColdSteelData/smelting-recipes.json")
    trace.check(ROOT/"Source/FPSGAME/Building/SmeltingCasting.cpp", "SettleCasting", "CastingBlocked")
    recipes = data(CONTENT/"ColdSteelData/smelting-recipes.json")["recipes"]
    catalog = data(CONTENT/"ColdSteelData/items.json")
    products = {}
    mapping = ROOT/"Source/FPSGAME/Production/ProductionHarvestAssets.cpp"
    for r in recipes:
        raw, out = r["input"]["item"],r["output"]["item"]
        need(raw in catalog and out in catalog, r)
        trace.check(mapping, '"'+raw+'"','"'+out+'"')
        prefix = "/Game/Items/Smelting/Ingot/"
        output_mesh = prefix + ("SM_SulfurCake" if out=="sulfurCake" else "SM_Ingot")
        material = prefix + "MI_" + out
        if out=="platinumIngot":
            tier = "/Game/Items/CraftingMaterialTiers20261026/"
            output_mesh, material = tier+"SM_Ingot_Platinum",tier+"MI_Ingot_Platinum"
        trace.package(output_mesh)
        trace.package(material)
        products[r["id"]] = dict(recipe=r, mesh=output_mesh, material=material)
    need(len(products) == 9 and {"smelt_lead","smelt_tungsten"}.issubset(products), products)
    return dict(mesh=checked, geometry=geom, times=assets["timing_seconds"], defaultMaterials=pair,
                bufferedOverrides=buffered, products=products, rackLanes=4, displayedPerLane=3,
                preloadOwner="SMT-METALS-R01", preloadCalls=required, activeTap=droplet,
                keep="The earlier Niagara tap is not the current template. Its author helper ensure_emitter remains active.")


def validate(tag, box):
    trace = Trace()
    result = furnace(box, trace) if tag=="FURNACE" else flow(box, trace)
    for name in ("assets","flames","flight","slow_burn"):
        trace.check(ROOT/"Tools/Skills"/("build_fireball_"+name+".py"))
    trace.check(ROOT/"Tools/Fluids/fluid_contact_nodes.py")
    result.update(bindings=trace.bindings, additionalInputs=trace.additional)
    return result
