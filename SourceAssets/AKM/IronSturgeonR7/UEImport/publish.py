"""Install atlas dependencies before swapping the existing workbench exterior package."""
import hashlib
import json
import os
import shutil
from pathlib import Path
from uuid import uuid4


MESH = "SM_AKM_RedRidge_Exterior"
KIT = Path("Weapons/AKMIronSturgeon/R6")
ATLAS = KIT/"ReferenceR7"
PACKAGES = [ATLAS/("T_R7_"+role+".uasset") for role in ("BaseColor","NormalGL","ORM","Coat")]
PACKAGES += [ATLAS/"M_RR_ReferenceFinish_R7.uasset", KIT/(MESH+".uasset")]


def digest(file):
    return hashlib.sha256(file.read_bytes()).hexdigest() if file.is_file() else None


def atomic_copy(source,target):
    target.parent.mkdir(parents=True,exist_ok=True)
    tmp = target.with_name(target.name+"."+uuid4().hex+".tmp")
    try:
        shutil.copyfile(source,tmp)
        os.replace(tmp,target)
    finally:
        tmp.unlink(missing_ok=True)


def write_json(target,data):
    tmp=target.with_name(target.name+"."+uuid4().hex+".tmp")
    tmp.write_text(json.dumps(data,indent=2,ensure_ascii=False)+"\n", encoding="utf8")
    os.replace(tmp,target)


def record_initial(project,batch):
    target = batch/"before.json"
    if target.exists():
        return
    content = project/"Content"
    write_json(target, {p.as_posix():digest(content/p) for p in PACKAGES})


def publish(project, batch, ue=None):
    project, batch = Path(project).resolve(), Path(batch).resolve()
    content = project/"Content"
    staged = batch/"Host/Content"
    before = json.loads((batch/"before.json").read_text(encoding="utf8"))
    record = json.loads((batch/"staged_import.json").read_text(encoding="utf8"))
    records = []
    changed = []
    for path in PACKAGES:
        new = digest(staged/path)
        old = before[path.as_posix()]
        current = digest(content/path)
        if not new or current not in (old,new):
            raise RuntimeError("Missing staged package or production asset changed: "+str(path))
        if current!=new:
            changed.append(path)
        records.append(dict(path=path.as_posix(),before=old,after=new,
                            bytes=(staged/path).stat().st_size,
                            backup=(batch/"Before"/path).as_posix() if old else None))
    package_names = {p:"/Game/"+p.with_suffix("").as_posix() for p in changed}
    loaded={}
    if ue:
        if Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir())).resolve()!=project:
            raise RuntimeError("This editor does not own FPSGAME")
        dirty={p.get_path_name() for p in ue.EditorLoadingAndSavingUtils.get_dirty_content_packages()}
        if dirty.intersection(package_names.values()):
            raise RuntimeError("Unsaved target packages in editor: "+str(dirty.intersection(package_names.values())))
        loaded={path:ue.find_package(name) for path,name in package_names.items()}
        if any(loaded.values()):
            if ue.EditorLevelLibrary.get_pie_worlds(False):
                raise RuntimeError("Active PIE holds a target asset. Its mesh and source packages are preserved.")
            ue.EditorLoadingAndSavingUtils.fully_load_packages([p for p in loaded.values() if p])

    def refresh(path):
        if not ue:
            return
        if loaded.get(path):
            package=ue.find_package(package_names[path])
            changed_ok,message=ue.EditorLoadingAndSavingUtils.reload_packages(
                [package],ue.ReloadPackagesInteractionMode.ASSUME_NEGATIVE)
            if not changed_ok or str(message):
                raise RuntimeError(f"Could not reload {path}: {message}")
        else:
            ue.AssetRegistryHelpers.get_asset_registry().scan_modified_asset_files([(content/path).as_posix()])

    for path in changed:
        target = content/path
        original_hash = before[path.as_posix()]
        backup = batch/"Before"/path
        if original_hash and not backup.exists():
            atomic_copy(target, backup)
        if original_hash and digest(backup) != original_hash:
            raise RuntimeError("Previous package differs from rollback copy: "+str(path))
        atomic_copy(staged/path, target)
        try:
            refresh(path)
        except Exception:
            if original_hash:
                atomic_copy(backup, target)
                refresh(path)
            raise
    record.update(published_packages=records, package_count=len(records), batch=batch.as_posix(),
                  published_content=(content/KIT).resolve().as_posix(), rendered_by_import=False)
    write_json(batch/"published.json",record)
    write_json(project/"SourceAssets/AKM/IronSturgeonR7/UEImport/import_receipt.json",record)
    print("RED_RIDGE_REFERENCE_R7_PUBLISHED",len(records),record["saved_mesh"])
