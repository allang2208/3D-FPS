"""Recover exactly one pre-consolidation file from a verified archive into a fresh work folder."""
import argparse, hashlib, json, zipfile
from pathlib import Path
from rebuild import ROOT, LIBRARY, check


def extract(archive_dir, member, output):
    output = output.resolve()
    check(output.is_relative_to((ROOT/"Work").resolve()) and not output.exists(), "choose a new work folder")
    manifest = (archive_dir/"manifest.json").read_bytes()
    snap = json.loads(manifest)
    project = snap["project"]
    check(Path(project).name == project and archive_dir.name == project, "wrong project")
    entry = json.loads((ROOT/"SourceAssets"/LIBRARY/"Editions"/(project+".json")).read_bytes())
    check(hashlib.sha256(manifest).hexdigest() == entry["original_manifest"], "unexpected manifest")
    check(member in snap["files"] and Path(member).as_posix() == member, "supply a file within this project")
    metadata = snap["files"][member]
    target = output/project/member
    check(target.resolve().is_relative_to(output/project), "invalid relative path")
    with zipfile.ZipFile(archive_dir/"SourceAssets.zip") as archive:
        key = project+"/"+member
        check(archive.getinfo(key).file_size == metadata["bytes"], "unexpected file size")
        target.parent.mkdir(parents=True,exist_ok=False)
        with archive.open(key) as saved, target.open("xb") as dest:
            while block := saved.read(4*1024**2):
                dest.write(block)
    with target.open("rb") as f:
        check(hashlib.file_digest(f,"sha256").hexdigest()==metadata["sha256"], "readback failed, do not publish")
    print(target, metadata["sha256"])
    if metadata["links"]>1:
        print("Isolated copy only. Original hard-link aliases:", metadata["other_names"])


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("archive_dir",type=Path)
    cli.add_argument("member")
    cli.add_argument("output",type=Path)
    args = cli.parse_args()
    extract(args.archive_dir,args.member,args.output)
