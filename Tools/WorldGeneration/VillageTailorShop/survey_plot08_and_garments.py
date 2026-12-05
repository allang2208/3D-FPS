"""Read-only UE5 survey of Plot 08 (08_NorthRuined) surroundings in L_AbandonedVillage.umap
and exact bounding boxes of existing clothing/armor SM_* meshes + SM_TailoringWorkbench.
"""
import json
from pathlib import Path
import unreal as ue

OUT = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsVillageTailorShop/plot08_garment_survey.json")
OUT.parent.mkdir(parents=True, exist_ok=True)

LEVEL = "/Game/WorldGeneration/TemperateHills/AbandonedVillage/L_AbandonedVillage"
world = ue.EditorLoadingAndSavingUtils.load_map(LEVEL)
if not world:
    raise RuntimeError("Failed to load " + LEVEL)

eas = ue.get_editor_subsystem(ue.EditorActorSubsystem) or ue.new_object(ue.EditorActorSubsystem)
actors = eas.get_all_level_actors()

nearby = []
interior_visions = []
for a in actors:
    lbl = a.get_actor_label()
    loc = a.get_actor_location()
    rot = a.get_actor_rotation()
    cls = a.get_class().get_name()
    if "InteriorVision" in lbl or "08" in lbl or "NorthRuined" in lbl:
        interior_visions.append({
            "label": lbl, "class": cls,
            "loc": [round(float(loc.x), 1), round(float(loc.y), 1), round(float(loc.z), 1)],
            "rot": [round(float(rot.pitch), 1), round(float(rot.yaw), 1), round(float(rot.roll), 1)],
            "tags": [str(t) for t in a.tags],
        })
    if -2400.0 <= float(loc.x) <= 100.0 and -5000.0 <= float(loc.y) <= -2400.0:
        b_org, b_ext = a.get_actor_bounds(False)
        nearby.append({
            "label": lbl, "class": cls,
            "loc": [round(float(loc.x), 1), round(float(loc.y), 1), round(float(loc.z), 1)],
            "rot_yaw": round(float(rot.yaw), 1),
            "bounds_min": [round(float(b_org.x - b_ext.x), 1), round(float(b_org.y - b_ext.y), 1), round(float(b_org.z - b_ext.z), 1)],
            "bounds_max": [round(float(b_org.x + b_ext.x), 1), round(float(b_org.y + b_ext.y), 1), round(float(b_org.z + b_ext.z), 1)],
            "tags": [str(t) for t in a.tags],
        })

# Check ISM instances inside [-2300..-200, -4900..-2700] across village prop/tree/wall actors
ism_near = []
for a in actors:
    lbl = a.get_actor_label()
    for c in a.get_components_by_class(ue.InstancedStaticMeshComponent):
        n = c.get_instance_count()
        if n == 0:
            continue
        mesh = c.static_mesh
        mname = mesh.get_name() if mesh else "None"
        hits = []
        for i in range(n):
            tf = c.get_instance_transform(i, True)
            p = tf.translation
            if -2100.0 <= float(p.x) <= -300.0 and -4700.0 <= float(p.y) <= -2950.0:
                hits.append([round(float(p.x), 1), round(float(p.y), 1), round(float(p.z), 1)])
        if hits:
            ism_near.append({"actor": lbl, "comp": c.get_name(), "mesh": mname, "count": len(hits), "sample": hits[:6]})

GARMENT_MESHES = [
    "/Game/Building/TailoringWorkbench20261204/Meshes/SM_TailoringWorkbench",
    "/Game/Characters/ModularOutfit20260924/ArcaneTemplarSet20261202/Display/SM_AT_Cuirass_Pickup",
    "/Game/Characters/ModularOutfit20260924/ArcaneTemplarSet20261202/Display/SM_AT_Legs_Pickup",
    "/Game/Characters/ModularOutfit20260924/ArcaneTemplarSet20261202/Display/SM_AT_Helmet_Pickup",
    "/Game/Characters/ModularOutfit20260924/ArcaneTemplarSet20261202/Display/SM_AT_Gauntlets_Pickup",
    "/Game/Characters/ModularOutfit20260924/ArcaneTemplarSet20261202/Display/SM_AT_Boots_Pickup",
    "/Game/Characters/ModularOutfit20260924/KnightPlateSet20261201/Display/SM_KP_Cuirass_Pickup",
    "/Game/Characters/ModularOutfit20260924/KnightPlateSet20261201/Display/SM_KP_Legs_Pickup",
    "/Game/Characters/ModularOutfit20260924/KnightPlateSet20261201/Display/SM_KP_Helmet_Pickup",
    "/Game/Characters/ModularOutfit20260924/KnightPlateSet20261201/Display/SM_KP_Gauntlets_Pickup",
    "/Game/Characters/ModularOutfit20260924/KnightPlateSet20261201/Display/SM_KP_Boots_Pickup",
    "/Game/Characters/ModularOutfit20260924/BlueMageRobe20261018/Pickups/SM_BlueMageRobe_Pickup",
    "/Game/Characters/ModularOutfit20260924/BlueMageHat20261019/Pickups/SM_BlueMageHat_Pickup",
    "/Game/Characters/ModularOutfit20260924/BlueMagePants20261019/Pickups/SM_BlueMagePants",
    "/Game/Characters/ModularOutfit20260924/BlueMageBoots20261019/Pickups/SM_BlueMageBoots",
    "/Game/Characters/ModularOutfit20260924/BlueMageGloves20261019/Pickups/SM_BlueMageGlove_Pickup",
    "/Game/Characters/ModularOutfit20260924/FieldRangerTop20261020/TailoredFinish20261021/Pickups/SM_FieldRangerTop",
    "/Game/Characters/ModularOutfit20260924/FieldRangerFeatherHat20261021/Pickups/SM_RangerFeatherHat",
    "/Game/Characters/ModularOutfit20260924/RangerLeatherPants20261021/RealisticCutV3/Pickups/SM_RangerLeatherPants",
    "/Game/Characters/ModularOutfit20260924/LeatherBootsUpgrade20261022/TailoredV2/Pickups/SM_LeatherBoots",
    "/Game/Characters/ModularOutfit20260924/ChainmailTorsoRepair20261021/Pickups/SM_ChainmailShirt",
    "/Game/Characters/ModularOutfit20260924/TrouserFit20261018/Pickups/SM_ChainmailPants",
    "/Game/Characters/ModularOutfit20260924/SteelArmet20261019/CrownRefine20261020/Pickups/SM_SteelArmet_Pickup",
    "/Game/Characters/ModularOutfit20260924/ArmoredBoots20261004/Pickups/SM_ArmoredBoots",
    "/Game/Characters/ModularOutfit20260924/ModernTacticalSet20261113/PatrolShirtR2/Display/SM_TS01_PatrolShirt_Pickup",
    "/Game/Characters/ModularOutfit20260924/ModernTacticalSet20261113/FieldTrousersR2/Display/SM_TS01_FieldTrousers_Pickup",
    "/Game/Characters/ModularOutfit20260924/ModernTacticalSet20261113/ExfilReferenceR4/Pickups/SM_TS01_Helmet",
    "/Game/Characters/ModularOutfit20260924/ModernTacticalSet20261113/RidgeBootsR2/Display/SM_TS01_RidgeBoots_Pickup",
    "/Game/Characters/ModularOutfit20260924/ModernTacticalSet20261113/CoyoteGlovesR2/Display/SM_TS01_CoyoteGloves_Pickup",
    "/Game/Characters/ModularOutfit20260924/WorkwearSet20261024/Pickups/SM_WorkJacket",
    "/Game/Characters/ModularOutfit20260924/WorkwearSet20261024/Hat/Pickups/SM_FieldHat_Pickup",
    "/Game/Characters/ModularOutfit20260924/ST6Beret20261023/SurfaceV2/Pickups/SM_ST6_Beret_Pickup",
    "/Game/Characters/ModularOutfit20260924/CharcoalGarmentRepair20260930/PickupsV3/SM_Charcoal_Garment",
    "/Game/Characters/ModularOutfit20260924/LowerBodyEquipment20261003/Pickups/SM_Jeans",
    "/Game/Characters/ModularOutfit20260924/LowerBodyEquipment20261003/Pickups/SM_Cargo",
    "/Game/Characters/ModularOutfit20260924/BootsEquipment20261004/Pickups/SM_Boots",
    "/Game/Characters/ModularOutfit20260924/ArcaneConduitBelt20261025/KeeperFixR2/Pickups/SM_ArcaneConduitBelt",
    "/Game/Characters/ModularOutfit20260924/LeatherQuiverBelt20261025/Pickups/SM_LeatherQuiverBelt",
    "/Game/Characters/ModularOutfit20260924/MeleeCombatBelt20261025/IntegrationR1/Pickups/SM_MeleeCombatBelt",
    "/Game/Characters/ModularOutfit20260924/TacticalMagazineBelt20261024/Pickups/SM_TacticalBelt",
    "/Game/Characters/SpecialDutyBackpack20261024/MeshyFitR1_20261024/SM_SpecialDutyBackpack",
    "/Game/Characters/FarreachBackpack20261024/SlimFitR2_20261024/SM_FarreachBackpack",
    "/Game/Characters/ModularOutfit20260924/GloveCompanionDetail20260928/Steel/Pickups/SM_Steel_Detail_Pickup",
    "/Game/Characters/ModularOutfit20260924/GloveCompanionDetail20260928/Fingerless/Pickups/SM_Fingerless_Detail_Pickup",
    "/Game/Characters/ModularOutfit20260924/BlackLeatherStitchWearV4/Pickups/SM_BlackLeatherDetail_Pickup",
]

mesh_info = {}
for p in GARMENT_MESHES:
    m = ue.EditorAssetLibrary.load_asset(p)
    if not m:
        mesh_info[p] = {"error": "MISSING"}
        continue
    bb = m.get_bounding_box()
    mats = [str(s.material_interface.get_path_name()) if s.material_interface else None for s in m.static_materials]
    mesh_info[p] = {
        "min": [round(float(bb.min.x), 2), round(float(bb.min.y), 2), round(float(bb.min.z), 2)],
        "max": [round(float(bb.max.x), 2), round(float(bb.max.y), 2), round(float(bb.max.z), 2)],
        "size": [round(float(bb.max.x - bb.min.x), 2), round(float(bb.max.y - bb.min.y), 2), round(float(bb.max.z - bb.min.z), 2)],
        "mat_slots": len(mats),
        "all_mats_valid": all(bool(x) for x in mats) and len(mats) > 0,
    }

report = {
    "nearby_actors": nearby,
    "interior_visions_and_08": interior_visions,
    "ism_near_plot08": ism_near,
    "garment_meshes": mesh_info,
}
OUT.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
print(f"SURVEY_DONE nearby={len(nearby)} ism_groups={len(ism_near)} meshes_ok={sum(1 for v in mesh_info.values() if 'size' in v)}/{len(GARMENT_MESHES)}")
