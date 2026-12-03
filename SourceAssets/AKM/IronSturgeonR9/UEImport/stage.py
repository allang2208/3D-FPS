"""Prepare a private UE host and import the exterior while reusing the R8 finish."""
import argparse
import json
import os
import shutil
import subprocess
from pathlib import Path

from publish import MESH_PACKAGE, digest, write_json


HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[3]
FINISH = MESH_PACKAGE.parent / "ReferenceR8"
MATERIAL = FINISH / "M_RR_HexReliefFinish_R8.uasset"
FINISH_FILES = [MATERIAL, *(FINISH / f"T_R8_{name}.uasset" for name in
                            ("BaseColor", "NormalGL", "ORM", "Coat"))]


def prepare(batch):
    host = batch / "Host"
    config = host / "Config"
    config.mkdir(parents=True, exist_ok=True)
    descriptor = host / "RedRidgeMuzzleArt.uproject"
    write_json(descriptor, {
        "FileVersion": 3, "EngineAssociation": "5.8",
        "Plugins": [{"Name": name, "Enabled": True} for name in
                    ("PythonScriptPlugin", "EditorScriptingUtilities")],
    })
    (config / "DefaultEngine.ini").write_text(
        "[/Script/Engine.RendererSettings]\nr.AllowStaticLighting=False\nr.Substrate=True\n"
        "r.Substrate.ProjectGBufferFormat=0\n"
        "[/Script/PythonScriptPlugin.PythonScriptPluginSettings]\nbRemoteExecution=False\n",
        encoding="utf8")
    before = batch / "before.json"
    if not before.exists():
        write_json(before, {"mesh": digest(PROJECT / "Content" / MESH_PACKAGE),
                            "finish": {f.as_posix(): digest(PROJECT / "Content" / f) for f in FINISH_FILES}})
    for rel in FINISH_FILES:
        dst = host / "Content" / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(PROJECT / "Content" / rel, dst)
    return descriptor


def stage(batch, source, blender, editor):
    descriptor = prepare(batch)
    converter = PROJECT / "SourceAssets/AKM/IronSturgeonR6/UEImport/prepare_root_mesh.py"
    with (batch / "geometry.log").open("w", encoding="utf8") as log:
        subprocess.run([blender, "-b", "--factory-startup", "-t", "4", "--python-exit-code", "1",
                        "--python", str(converter), "--", str(source), str(batch)],
                       stdout=log, stderr=subprocess.STDOUT, check=True)
    stamp = batch / "staged_import.json"
    old_stamp = stamp.stat().st_mtime_ns if stamp.exists() else 0
    env = dict(os.environ, RED_RIDGE_R9_BATCH=str(batch), UE_SKIP_UBT_SDK_SETUP="1")
    with (batch / "console.log").open("w", encoding="utf8") as log:
        result = subprocess.run([editor, str(descriptor), "/Engine/Maps/Entry", "-run=pythonscript",
                                 "-script="+str(HERE/"import_mesh.py"), "-nullrhi", "-unattended", "-nop4",
                                 "-nosound", "-nosplash", "-AssetGatherAll=false", "-NoAssetRegistryCacheWrite",
                                 "-abslog="+str(batch/"import.log")], env=env, stdout=log,
                                stderr=subprocess.STDOUT)
    if not stamp.exists() or stamp.stat().st_mtime_ns == old_stamp:
        raise RuntimeError(f"Mesh import failed ({result.returncode}), see {batch/'import.log'}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("batch", type=Path)
    parser.add_argument("--source", type=Path)
    parser.add_argument("--blender")
    parser.add_argument("--editor")
    args = parser.parse_args()
    if args.source:
        stage(args.batch.resolve(), args.source.resolve(), args.blender, args.editor)
    else:
        prepare(args.batch.resolve())
