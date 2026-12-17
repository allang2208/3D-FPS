from pathlib import Path
import os, json, hashlib, shutil
here=Path(__file__).resolve().parent
project=here.parents[3]/"Work/HedgeMazeCamp/A35Stage"
base=Path(os.getenv("HM_SOURCE","F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze"))
batch=Path("F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA35")
src=base/"PlanA35"
relative="Content/ColdSteelData/hedgemaze_catalog.json"
target=project/relative
old=json.loads((batch/"Before"/relative).read_text(encoding="utf-8-sig"))
saved=json.loads((batch/"meshes.json").read_text(encoding='utf8'))
# The current generator already knows these three roles. The hidden area keeps
# independent references to its prior assets when the updated module loads.
saved["ossuary_crypt_brazier"]=saved.pop("ossuary_court_brazier")
saved["ossuary_candelabra"]=saved.pop("ossuary_court_candelabra")
saved["secret_crypt_brazier"]=old["meshes"]["ossuary_crypt_brazier"]
saved["secret_candelabra"]=old["meshes"]["ossuary_candelabra"]
version="V35_MoonCourt"
raw=(batch/"Before"/relative).read_bytes()
def put(a,b):
    global raw
    if raw.count(a)!=1:raise RuntimeError("Unexpected baseline "+str(a))
    raw=raw.replace(a,b)
def quote(s):return json.dumps(s,ensure_ascii=False).encode()
put(b'"version": '+quote(old["version"]),b'"version": '+quote(version))
for role in ("ossuary_pavilion","ossuary_crypt_brazier","ossuary_candelabra"):
    key=quote(role)+b": "
    put(key+quote(old["meshes"][role]),key+quote(saved[role]))
anchor=b'    "ossuary_crypt_brazier": '
nl=b'\r\n' if b'\r\n' in raw else b'\n'
extra=b''.join(b'    '+quote(k)+b": "+quote(saved[k])+b','+nl for k in ('secret_crypt_brazier','secret_candelabra'))
put(anchor,extra+anchor)
target.write_bytes(raw)
(batch/"bindings.json").write_text(json.dumps(dict(sha256=hashlib.sha256(raw).hexdigest(),meshes=saved,version=version),indent=2))
print("V35 private catalog ready")
