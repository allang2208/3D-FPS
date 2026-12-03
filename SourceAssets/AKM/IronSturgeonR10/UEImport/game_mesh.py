"""Use the bound Red Ridge mesh pipeline for the R10 uniform exterior."""
import argparse
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import sys


HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[3]
SHARED = HERE.parents[1] / "IronSturgeonR9" / "UEImport"
REVISION = "R10_UniformBody"


def prepare_or_stage(batch, source=None, blender=None, editor=None):
    args = [sys.executable, str(SHARED / "stage.py"), str(batch)]
    if source:
        args.extend(["--source", str(source), "--blender", str(blender), "--editor", str(editor)])
    subprocess.run(args, check=True)
    if source:
        record_path = batch / "staged_import.json"
        record = json.loads(record_path.read_text(encoding="utf8"))
        record["revision"] = REVISION
        record_path.write_text(json.dumps(record, indent=2, ensure_ascii=False) + "\n", encoding="utf8")
    # Snapshot the shared publisher with this batch. Its local receipt then belongs
    # to this revision, and the previous revision keeps its original recipe and record.
    shutil.copyfile(SHARED / "publish.py", batch / "publish_mesh.py")


def publish(batch, ue=None):
    spec = importlib.util.spec_from_file_location("akm_uniform_publication", batch / "publish_mesh.py")
    publisher = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(publisher)
    publisher.publish(PROJECT, batch, ue)
    record = json.loads((batch / "published.json").read_text(encoding="utf8"))
    publisher.write_json(HERE / "import_receipt.json", record)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("batch", type=Path)
    parser.add_argument("--source", type=Path)
    parser.add_argument("--blender", type=Path)
    parser.add_argument("--editor", type=Path)
    args = parser.parse_args()
    prepare_or_stage(args.batch.resolve(), args.source, args.blender, args.editor)
