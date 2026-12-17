"""Rebuildable Fab inputs for the HedgeMaze garden pass. No purchase or library mutation."""
import json, os, sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import acquire_quixel_hedgemaze_v7 as fab

base = Path(os.getenv("HM_SOURCE", str(fab.SRC_ROOT)))
out = base / "PlanA19"
fab.FAB_ROOT = out / "Fab"
targets = {
    "leaf_litter":["4480baf1-31dd-4f70-b3be-f955c54af19e"],
    "stone":["3c0071db-1a9f-4fca-9022-6a2270348404","8d4287ef-627d-449a-8bcb-5bdff48aa2dc"],
    "vine":["1f72cba2-ec6e-40b6-a4ea-94b1aa010833"]
}
out.mkdir(exist_ok=True, parents=True)
sources = {}
for name, choices in targets.items():
    for uid in choices:
        try:
            folder=fab.FAB_ROOT/name
            if (folder/"listing.json").exists() and (folder/"extracted").exists():
                item=json.loads((folder/"listing.json").read_text(encoding="utf-8"))
                if item['uid']!=uid:
                    continue
            else:
                item=fab.req(f"{fab.BASE}/{uid}").json()
                if not item.get("isFree") and not any((l.get("priceTier") or {}).get("price")==0 for l in item.get("licenses",[])):
                    print(name,uid,"not explicitly free, skipped")
                    continue
            if (item.get("user") or {}).get("sellerName")!="Quixel Megascans":
                continue
            if (folder/"extracted").exists():
                import hashlib
                archive=next(folder.glob("*.zip"))
                record=dict(title=item["title"],uid=uid,archive=archive.name,sha256=hashlib.sha256(archive.read_bytes()).hexdigest())
            else:
                record=fab.acquire_one(dict(role=name,uid=uid,kind="surface"))
            record["url"]="https://www.fab.com/listings/"+uid
            sources[name]=record
            break
        except Exception as err:
            print(name,uid,type(err).__name__)
for prefix,manifest,names in [('FabV3','fab-v3-manifest.json',['sprig_boxwood','walkway_mossy_stone']),('FabV7','fab-v7-manifest.json',['english_ivy_rkeit','surf_yew_bark'])]:
    records=json.loads((base/manifest).read_text(encoding='utf-8'))['assets']
    for name in names:
        sources[name]=dict(source=prefix+'/'+name,uid=records[name]['uid'],manifest=manifest)
(out/'sources.json').write_text(json.dumps(sources,indent=2),encoding='utf-8')
print("Sources:",list(sources))
