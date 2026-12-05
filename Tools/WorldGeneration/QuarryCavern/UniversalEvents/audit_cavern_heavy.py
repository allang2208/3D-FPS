import unreal as u
lib = u.EditorAssetLibrary
assets = lib.list_assets("/Game/ForestPathStudy/VillageRegion/QuarryCavern", recursive=True, include_folder=False)
off = []
on_cnt = 0
for pkg in sorted(assets):
    ad = lib.find_asset_data(pkg)
    if not ad.is_valid() or str(ad.asset_class_path.asset_name) != "StaticMesh":
        continue
    obj = lib.load_asset(pkg)
    if not obj: continue
    ns = obj.get_editor_property("nanite_settings")
    tris = int(obj.get_num_triangles(0))
    if bool(ns.enabled):
        on_cnt += 1
    else:
        off.append((tris, obj.get_name(), pkg))
off.sort(reverse=True)
ge5k = [x for x in off if x[0] >= 5000]
total_off_tris = sum(x[0] for x in off)
print(f"[HEAVY-AUDIT] on={on_cnt} off={len(off)} off_ge_5k={len(ge5k)} total_off_tris={total_off_tris}")
for tris, name, pkg in off[:25]:
    print(f"  {tris:7d} tris | {name}")
