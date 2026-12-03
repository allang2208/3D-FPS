"""Publish one mesh, coordinating package reload with the owning UE editor."""
import hashlib
import json
import os
import shutil
from pathlib import Path
from uuid import uuid4

MESH_PACKAGE = Path("Weapons/AKMIronSturgeon/R6/SM_AKM_RedRidge_Exterior.uasset")


def digest(path):
    with path.open("rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def atomic_copy(source, target):
    target.parent.mkdir(parents=True,exist_ok=True)
    tmp = target.with_name(target.name+"."+uuid4().hex+".tmp")
    try:
        shutil.copyfile(source,tmp)
        os.replace(tmp,target)
    finally:
        tmp.unlink(missing_ok=True)


def write_json(path, data):
    tmp=path.with_suffix("."+uuid4().hex+".tmp")
    tmp.write_text(json.dumps(data,ensure_ascii=False,indent=2)+"\n",encoding="utf8")
    os.replace(tmp,path)


def publish(project, batch, ue=None):
    project, batch = Path(project).resolve(), Path(batch).resolve()
    source, target = batch/"Host/Content"/MESH_PACKAGE, project/"Content"/MESH_PACKAGE
    before = json.loads((batch/"before.json").read_text(encoding="utf8"))
    new = digest(source)
    current = digest(target)
    previous = before["mesh"]
    record = json.loads((batch/"staged_import.json").read_text(encoding="utf8"))
    if current not in (previous, new):
        raise RuntimeError("Published mesh changed independently; source kept in isolated host")
    backup = batch/"Before"/MESH_PACKAGE
    if current != new:
        pkg_name = "/Game/"+MESH_PACKAGE.with_suffix("").as_posix()
        loaded = None
        if ue:
            if Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir())).resolve()!=project:
                raise RuntimeError("Bridge is attached to a different project")
            loaded = ue.find_package(pkg_name)
            dirty = {p.get_path_name() for p in ue.EditorLoadingAndSavingUtils.get_dirty_content_packages()}
            if pkg_name in dirty:
                raise RuntimeError("Red Ridge mesh has unsaved editor changes")
            if loaded and ue.EditorLevelLibrary.get_pie_worlds(False):
                raise RuntimeError("Active PIE holds the existing exterior")
            if loaded:
                ue.EditorLoadingAndSavingUtils.fully_load_packages([loaded])
        if not backup.exists():
            atomic_copy(target,backup)
        if digest(backup)!=previous:
            raise RuntimeError("Could not preserve the previous mesh")
        def editor_refresh():
            if loaded:
                package=ue.find_package(pkg_name)
                ok,message=ue.EditorLoadingAndSavingUtils.reload_packages([package],ue.ReloadPackagesInteractionMode.ASSUME_NEGATIVE)
                if not ok or str(message):
                    raise RuntimeError("Could not reload Red Ridge mesh: "+str(message))
            elif ue:
                ue.AssetRegistryHelpers.get_asset_registry().scan_modified_asset_files([target.as_posix()])
        atomic_copy(source,target)
        try:
            editor_refresh()
        except Exception:
            atomic_copy(backup,target)
            editor_refresh()
            raise
    record.update(batch=batch.as_posix(),package_count=1,reused_finish=before["finish"],
                  published_packages=[dict(path=MESH_PACKAGE.as_posix(),before=previous,after=new,
                                           bytes=target.stat().st_size,backup=backup.as_posix())])
    write_json(batch/"published.json",record)
    write_json(Path(__file__).resolve().parent/"import_receipt.json",record)
    print("RED_RIDGE_R9_MESH_PUBLISHED",record["saved_mesh"])
