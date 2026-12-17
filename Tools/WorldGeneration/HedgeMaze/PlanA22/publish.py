"""Bind the old V11 arch and the new garden pieces without altering room layout or external assets."""
import json,os,msvcrt
from pathlib import Path
base=Path("F:/FPSGAMEData/ArtProduction/HedgeMaze/20261215-PlanA22")
project=Path(__file__).resolve().parents[4]
relative="Content/ColdSteelData/hedgemaze_catalog.json"
old=json.loads((base/"Before"/relative).read_text(encoding="utf-8-sig"))
target=project/relative
slots=json.loads((base/"meshes.json").read_text(encoding='utf8'))
package="/Game/Dungeons/HedgeMaze/"
slots.update(vine_arch_ivy=package+"MeshesV11/SM_HM_V11_BotanicalVineArch_Ivy",
             wall_top_320=package+"MeshesV7/SM_HM_V7_HedgeTop_320",
             wall_clad_a=package+"MeshesV7/SM_HM_V7_HedgePanel_320x320_A",
             wall_clad_b=package+"MeshesV7/SM_HM_V7_HedgePanel_320x320_B")
with open(target,"r+b") as f:
    msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
    raw=f.read()
    live=json.loads(raw.decode("utf-8-sig"))
    if live['meshes']['vine_arch']!=package+"MeshesV11/SM_HM_V11_BotanicalVineArch":
        raise RuntimeError("Existing botanical arch has changed")
    for key,path in slots.items():
        prior=live['meshes'].get(key)
        if path==prior:continue
        if prior!=old['meshes'].get(key): raise RuntimeError("Concurrent change in "+key)
        if prior is None:
            if key!="garden_windfall": raise RuntimeError(key)
            token=b'  "meshes": {'
            sep=b'\r\n' if b'\r\n' in raw else b'\n'
            raw=raw.replace(token,token+sep+('    "garden_windfall": "'+path+'",').encode("utf8"),1)
        else:
            a=json.dumps(prior).encode("utf8")
            if raw.count(a)!=1:raise RuntimeError(key+" is not unique")
            raw=raw.replace(a,json.dumps(path).encode("utf8"),1)
    raw=raw.replace(b'"V21_PlanA_WildGrowth"',b'"V22_BotanicalArch"')
    if json.loads(raw.decode("utf-8-sig"))["meshes"]!={**live["meshes"],**slots}:raise RuntimeError("Conflict merging catalog")
    f.seek(0);f.write(raw);f.truncate();f.flush();os.fsync(f.fileno())
(base/"bindings.json").write_text(json.dumps(slots,indent=2),encoding="utf8")
print("V22 catalog published",len(slots),target)
