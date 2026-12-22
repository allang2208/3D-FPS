"""Atomically publish staged /Game/Weapons/DualAkimboMW19_20261220 packages & register clean V9 dual meshes in modular_outfits.json."""
from pathlib import Path
import datetime
import hashlib
import json
import os
import re
import shutil

HERE = Path(__file__).resolve().parent
PROJ = HERE.parents[1]
JOB = PROJ / "Work" / HERE.name
HOST = Path("F:/FPSGAMEData/ArtProduction/DualAkimboMW19_20261220/Stage/Content")
LIVE = PROJ / "Content"
PREFIX = "/Game/Weapons/DualAkimboMW19_20261220/"


def digest_file(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def install_file(src, dst, sha):
    if dst.exists() and digest_file(dst) == sha:
        return
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = dst.with_name(f"{dst.name}.mw19akimbo-{os.getpid()}.tmp")
    with src.open("rb") as i, tmp.open("xb") as o:
        shutil.copyfileobj(i, o, 1024 * 1024)
    os.replace(tmp, dst)


def update_modular_outfits(state):
    """Register all 8 new clean V9 dual skeletal mesh paths in modular_outfits.json (preserving exact formatting & BOM)."""
    path = PROJ / "Content/ColdSteelData/modular_outfits.json"
    raw = path.read_bytes()
    s = raw.decode("utf-8-sig")
    nl = "\r\n" if "\r\n" in s else "\n"
    node = json.loads(s)
    profiles = node["profiles"]

    to_add = {}
    for alias, v in state["profiles"].items():
        mesh_path = v["mesh"]
        src_path = v["source"]
        if src_path not in profiles:
            raise KeyError(f"Source profile missing in modular_outfits.json: {src_path}")
        entry = dict(profiles[src_path])
        entry["hide_source_materials"] = v["hide"]
        entry["native_bare_arms"] = True
        if profiles.get(mesh_path) != entry:
            to_add[mesh_path] = entry

    if not to_add:
        print("modular_outfits.json already up to date!")
        return

    # Update existing keys in place or append new keys to "profiles" dict cleanly
    new_entries = {}
    for k, val in to_add.items():
        if k in profiles:
            pat = r"(?m)^    " + re.escape(json.dumps(k)) + r"\s*:\s*\{"
            hit = re.search(pat, s)
            if not hit:
                raise RuntimeError(f"Could not find existing key span: {k}")
            first = s.index("{", hit.start())
            _, end = json.JSONDecoder().raw_decode(s, first)
            payload = (nl + "    ").join(json.dumps(val, ensure_ascii=False, indent=2).splitlines())
            s = s[:first] + payload + s[end:]
        else:
            new_entries[k] = val

    if new_entries:
        start = re.search(r'(?m)^  "profiles"\s*:\s*(?=\{)', s).end()
        end = json.JSONDecoder().raw_decode(s, start)[1] - 1
        pos = len(s[:end].rstrip())
        payload = nl.join("  " + line for line in json.dumps(new_entries, ensure_ascii=False, indent=2).splitlines()[1:-1])
        s = s[:pos] + "," + nl + payload + s[pos:]

    json.loads(s)  # Validate JSON integrity
    backup_dir = JOB / "BeforeOutfits" / datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_dir.mkdir(parents=True, exist_ok=True)
    (backup_dir / "modular_outfits.json").write_bytes(raw)

    out_bytes = (b"\xef\xbb\xbf" if raw.startswith(b"\xef\xbb\xbf") else b"") + s.encode("utf8")
    tmp = path.with_name(f"{path.name}.mw19akimbo-{os.getpid()}.tmp")
    with tmp.open("xb") as fp:
        fp.write(out_bytes)
    os.replace(tmp, path)
    print(f"Updated modular_outfits.json with {len(to_add)} clean V9 dual mesh profiles (backup -> {backup_dir})")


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
    print(f"Published {len(state['saved'])} UE packages ({len(files)} files) -> {LIVE / 'Weapons/DualAkimboMW19_20261220'}")
    update_modular_outfits(state)


if __name__ == "__main__":
    main()
