"""Publish only V24 windrows, sewn soil beds and the four cropped hazels."""
import base64,hashlib,os,json,msvcrt
from pathlib import Path
here=Path(__file__).resolve().parent
project=here.parents[3]
root=Path(os.getenv("HM_SOURCE","F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze"))
batch=Path("F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA24")
relative="Content/ColdSteelData/hedgemaze_catalog.json"
old=json.loads((batch/"Before"/relative).read_text(encoding="utf-8-sig"))
saved=json.loads((batch/"meshes.json").read_text())
kit=json.loads((root/"PlanA24/kit.json").read_text())
src=root/"PlanA24"
recipe=json.loads((here/"recipe.json").read_text())
grid=(src/"soil-grid.bin").read_bytes()
if len(grid)!=3267:raise RuntimeError("Incomplete V24 elevations")
recipe["soil_grid"]=base64.b64encode(grid).decode()
bases=json.loads((root/"PlanA23"/"t1_bases.json").read_text())
shapes=recipe["shapes"]
parapet=shapes.pop("HISM_OssuaryParapet")
shapes["HISM_OssuaryVotiveCandles"]=dict(fill=.32,round=True)
measured=dict(CryptBrazier="crypt_brazier",Candelabra="candelabra",VotiveCandles="votive_candles",
    GraveCross="grave_cross",Pavilion="pavilion",Sarcophagus="sarcophagus",WallNiche="wall_niche")
for i in range(5):
    stem="Parapet_V"+str(i)
    shapes["HISM_Ossuary"+stem]=parapet.copy()
    measured[stem]="parapet_v"+str(i) if i else "parapet_cover"
for name,key in measured.items():
    mesh=old["meshes"]["ossuary_"+key].rsplit("/",1)[1]
    shapes["HISM_Ossuary"+name]["feet"]=[bases[mesh]]
slots={key:saved[key] for key in kit if key.startswith("leaf_")}
for name in ("shrub_low","shrub_mid","shrub_wild","shrub_arching","garden_soil_bed_a","garden_soil_bed_b","garden_soil_bed_c"):
    slots[name]=saved[name]
target=project/relative
version='V24_RuinedCourt'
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
    # Retain the old garden_drift soft path for recovery. It has no active pool in V24.
    expected=dict(live,meshes={**live["meshes"],**slots},version=version,leaf_litter=recipe)
    if json.loads(raw.decode("utf-8-sig"))!=expected:raise RuntimeError("Catalog merge conflict")
    f.seek(0);f.write(raw);f.truncate();f.flush();os.fsync(f.fileno())
last.write_text(json.dumps(dict(version=version,meshes=slots,leaf_litter=recipe,sha256=hashlib.sha256(raw).hexdigest()),indent=2))
print("HM24 Published",len(slots),"asset slots,",len(shapes),"footprint rules",target)
