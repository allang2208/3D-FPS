"""Install the checked R20 PSO with its R19 recovery package, using the editor bridge if needed."""
import hashlib
import json
import os
from pathlib import Path
import runpy
import shutil
import uuid

HERE=Path(__file__).resolve()
PROJECT=HERE.parents[4]
DATA=(PROJECT/"Content").resolve().parent
CONTENT=DATA/"Content"
REL="Weapons/AKMIronSturgeon/R19/SM_AKM_RedRidge_PSO1.uasset"
ART=DATA/"ArtProduction/SourceAssets/Weapons/AKMIronSturgeon"
OUT=ART/"R20_ReceiverFit/PSO"
HOST=Path((OUT/"staged_host.txt").read_text(encoding="utf8"))
R19=ART/"R19_RailFit/PSO"
legacy=runpy.run_path(str(HERE.parents[2]/"IronSturgeonR19/UEImport/release.py"))
refresh_editor=legacy["editor_refresh"]
refresh_editor.__globals__.update(PACKAGES=[REL],CONTENT=CONTENT)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def exchange(source,target):
    temp=target.with_name(target.name+"."+uuid.uuid4().hex+".tmp")
    try:
        shutil.copy2(source,temp)
        os.replace(temp,target)
    finally:
        temp.unlink(missing_ok=True)


def publish(run,ue=None):
    with legacy["publication_lock"]():
        checked=json.loads((OUT/"fit.json").read_text())
        imported=json.loads((OUT/"imported.json").read_text())
        prior=json.loads((R19/"published.json").read_text())
        staged=HOST/"Content"/REL
        target=CONTENT/REL
        backup=OUT/"Before"/target.name
        replace_hash=sha(staged)
        if sha(target) not in (prior["sha256"],replace_hash):
            raise RuntimeError("Concurrent formal PSO change; keeping both versions")
        refresh=refresh_editor(ue)
        if not backup.exists():
            if sha(target)!=prior["sha256"]:raise RuntimeError("R19 backup unavailable")
            backup.parent.mkdir(exist_ok=True)
            shutil.copy2(target,backup)
        if sha(backup)!=prior["sha256"]:raise RuntimeError("R19 recovery hash differs")
        try:
            if sha(target)!=replace_hash:exchange(staged,target)
            refresh()
            if sha(target)!=replace_hash:raise RuntimeError("Published package differs")
        except BaseException:
            if sha(target)==replace_hash:
                exchange(backup,target)
                refresh()
            raise
        imported.update(revision="R20_ReceiverFit",package_file=str(target),sha256=replace_hash,
            previous_package_sha256=prior["sha256"],previous_package=str(backup),
            previous_master=str(R19/"PSO1_RedRidge.blend"),master=str(OUT/"PSO1_RedRidge_R20.blend"),
            fit_report=str(OUT/"fit.json"),side_review=str(DATA/"ArtReviews/AKMIronSturgeon/R20-ReceiverFit/PSO/R20-PSO-seat-comparison.jpg"),
            contact_area_samples=checked["revision"]["contacting_scales"])
        (OUT/"published.json").write_text(json.dumps(imported,indent=2),encoding="utf8")
        print("Published R20 PSO",replace_hash)


if __name__=="__main__":
    entry=legacy["install"]
    entry.__globals__.update(__file__=str(HERE),publish=publish)
    entry(HOST)
