from pathlib import Path
import os, json, hashlib, shutil
here=Path(__file__).resolve().parent
project=here.parents[3]/"Work/HedgeMazeCamp/A32Stage"
base=Path(os.getenv("HM_SOURCE","F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze"))
batch=Path("F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA32")
src=base/"PlanA32"
relative="Content/ColdSteelData/hedgemaze_catalog.json"
target=project/relative
old=json.loads((batch/"Before"/relative).read_text(encoding="utf-8-sig"))
saved=json.loads((batch/"meshes.json").read_text(encoding='utf8'))
water=json.loads((batch/"water.json").read_text())
slots={"cloister_font":water["font"],"ossuary_pavilion":saved["ossuary_pavilion"],"ossuary_court_votives":saved["ossuary_court_votives"]}
version="V32_ClearwaterMoonCourt"
raw=(batch/"Before"/relative).read_bytes()
def rep(k,v):
    global raw
    key=json.dumps(k).encode()+b': '
    orig=key+json.dumps(old["version"] if k=="version" else old["meshes"][k]).encode()
    if raw.count(orig)!=1:raise RuntimeError("Unexpected source "+k)
    raw=raw.replace(orig,key+json.dumps(v).encode())
rep("version",version)
for k in ["cloister_font","ossuary_pavilion"]:rep(k,slots[k])
anchor=b'    "ossuary_votive_candles": '
if raw.count(anchor)!=1:raise RuntimeError("Missing hidden passage candles")
sep=b'\r\n' if b'\r\n' in raw else b'\n'
raw=raw.replace(anchor,b'    "ossuary_court_votives": '+json.dumps(slots['ossuary_court_votives']).encode()+b','+sep+anchor)
target.write_bytes(raw)
(batch/"bindings.json").write_text(json.dumps(dict(sha256=hashlib.sha256(raw).hexdigest(),meshes=slots,version=version),indent=2))
print("V32 private catalog ready")
