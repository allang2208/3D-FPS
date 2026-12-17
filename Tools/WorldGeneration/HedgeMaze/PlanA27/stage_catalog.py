"""Rebind the leaf layer only. Keep V24 ground elevations and fitted prop feet intact."""
import msvcrt
from pathlib import Path
import os, json, hashlib, shutil
here=Path(__file__).resolve().parent
project=here.parents[3]/"Work/HedgeMazeCamp/A27Stage"
base=Path(os.getenv("HM_SOURCE","F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze"))
batch=Path("F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA27")
src=base/"PlanA27"
relative="Content/ColdSteelData/hedgemaze_catalog.json"
target=project/relative
old=json.loads((batch/"Before"/relative).read_text(encoding="utf-8-sig"))
saved=json.loads((batch/"meshes.json").read_text(encoding='utf8'))
slots={key:saved[key] for key in json.loads((src/"kit.json").read_text()) if key.startswith("leaf_")}
if len(slots)!=16 or not (batch/"map.json").exists():raise RuntimeError("Incomplete V27 mesh or map save")
recipe=old['leaf_litter'].copy()
recipe['shapes']={k:v.copy() for k,v in old['leaf_litter']['shapes'].items()}
settings=json.loads((here/"recipe.json").read_text())
# Measured extents in the shipped catalog take precedence over the modelling defaults.
for k,v in settings.pop("shapes").items():
    if k in recipe["shapes"]:recipe["shapes"][k]["fill"]=v["fill"]
recipe.update(settings)
version='V27_VaultLeafDrifts'
last=batch/"bindings.json"
previous=json.loads(last.read_text()) if last.exists() else {}
with open(target,"r+b") as f:
    msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
    raw=f.read()
    live=json.loads(raw.decode("utf-8-sig"))
    if live["version"] not in (old["version"],version):raise RuntimeError("Concurrent version change")
    if live.get("leaf_litter")!=previous.get("leaf_litter",old["leaf_litter"]) and live.get("leaf_litter")!=recipe:
        raise RuntimeError("Concurrent changes in leaf_litter")
    sep=b'\r\n' if b'\r\n' in raw else b'\n'
    def quoted(s):return json.dumps(s,ensure_ascii=False).encode()
    def block(obj):
        lines=json.dumps(obj,ensure_ascii=False,indent=2).splitlines()
        return sep.join(("  "+line).encode() for line in lines)[2:]
    token=b'  "meshes": {'
    if raw.count(token)!=1:raise RuntimeError("Ambiguous catalog")
    waiting=[]
    for key,value in slots.items():
        prior=live["meshes"].get(key)
        if prior==value:continue
        if prior!=old["meshes"].get(key):raise RuntimeError("Concurrent mesh "+key)
        if prior is None:
            waiting.append(b"    "+quoted(key)+b": "+quoted(value)+b",")
        else:
            if raw.count(quoted(prior))!=1:raise RuntimeError(key)
            raw=raw.replace(quoted(prior),quoted(value),1)
    if waiting:raw=raw.replace(token,token+sep+sep.join(waiting),1)
    if "leaf_litter" in live:raw=raw.replace(block(live["leaf_litter"]),block(recipe),1)
    else:raw=raw.replace(token,b'  "leaf_litter": '+block(recipe)+b','+sep+token,1)
    raw=raw.replace(quoted(old["version"]),quoted(version),1)
    # Retain the old garden_drift soft path for recovery. It has no active pool in V27.
    expected=dict(live,meshes={**live["meshes"],**slots},version=version,leaf_litter=recipe)
    if json.loads(raw.decode("utf-8-sig"))!=expected:raise RuntimeError("Catalog merge conflict")
    f.seek(0);f.write(raw);f.truncate();f.flush();os.fsync(f.fileno())
last.write_text(json.dumps(dict(version=version,meshes=slots,leaf_litter=recipe,sha256=hashlib.sha256(raw).hexdigest()),indent=2))
print("HM27 Published",len(slots),"asset slots,",len(recipe["shapes"]),"footprint rules",target)
