"""Atomically publish all 174 staged /Game/Weapons/DualRevolversMW19_20261220 packages into live Content/."""
from pathlib import Path
import hashlib
import json
import os
import shutil

HERE = Path(__file__).resolve().parent
PROJ = HERE.parents[1]
JOB = PROJ / "Work" / HERE.name
HOST = Path("F:/FPSGAMEData/ArtProduction/DualRevolversMW19_20261220/Stage/Content")
LIVE = PROJ / "Content"
PREFIX = "/Game/Weapons/DualRevolversMW19_20261220/"


def digest_file(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def install_file(src, dst, sha):
    if dst.exists() and digest_file(dst) == sha:
        return
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = dst.with_name(f"{dst.name}.mw19rev-{os.getpid()}.tmp")
    with src.open("rb") as i, tmp.open("xb") as o:
        shutil.copyfileobj(i, o, 1024 * 1024)
    os.replace(tmp, dst)


def main():
    state = json.loads((JOB / "ue_import.json").read_text(encoding="utf8"))
    if not state.get("complete"):
        raise RuntimeError("Staging import incomplete!")
    files = []
    for pkg in state["saved"]:
        if not pkg.startswith(PREFIX):
            raise ValueError(f"Refusing to publish outside namespace: {pkg}")
        relative = Path(pkg.removeprefix("/Game/"))
        for ext in (".uasset", ".ubulk", ".uexp", ".uptnl"):
            rel = relative.with_suffix(ext)
            src = HOST / rel
            if ext != ".uasset" and not src.exists():
                continue
            sha = digest_file(src)
            files.append(dict(package=pkg, path=rel.as_posix(), sha256=sha, bytes=src.stat().st_size))
    for row in files:
        install_file(HOST / row["path"], LIVE / row["path"], row["sha256"])
    (JOB / "published.json").write_text(
        json.dumps(dict(source=str(HOST), content=str(LIVE.resolve()), packages=len(state["saved"]), files=files), indent=2),
        encoding="utf8",
    )
    print(f"Published {len(state['saved'])} UE packages ({len(files)} files) -> {LIVE / 'Weapons/DualRevolversMW19_20261220'}")


if __name__ == "__main__":
    main()
