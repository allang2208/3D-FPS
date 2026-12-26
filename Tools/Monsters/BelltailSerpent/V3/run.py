"""Entry point for Blender 5.1 and Python 3.11. Import V2 libraries with V3 paths."""
import os
import sys
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path[:0] = [str(HERE),str(HERE.parent/"V2"),str(HERE.parent)]
import paths as p


def record():
    """Record the specific take and its dependencies without scanning other batches."""
    def entry(path):
        with path.open("rb") as f:
            sha = hashlib.file_digest(f,"sha256").hexdigest()
        return dict(path=str(path),bytes=path.stat().st_size,sha256=sha)

    spec = json.loads((p.CLIPS/p.CONTRACT).read_text(encoding="utf8"))
    actions = [c["name"] for c in spec["clips"]]
    v2 = HERE.parent/"V2"
    groups = {
        "tools": [HERE/name for name in ("run.py","paths.py","attacks.py","acting.py",
                  "author.py")],
        "libraries": [v2/name for name in ("paths.py","choreography.py","solve.py","blender_io.py")],
        "inputs": [p.RIG,p.OLD_CLIPS/p.CONTRACT,p.PREVIOUS/"geometry.npz",
                   next((p.BASE/"Textures").glob("*_1_texture_0.png")),
                   *(p.FBX/f"SK_BelltailSerpent_LOD{level}.fbx" for level in range(3)),
                   *(p.PREVIOUS/(name+".npz") for name in actions)],
        "outputs": [p.ANIMS,p.CLIPS/p.CONTRACT,*(p.CLIPS/(name+".fbx") for name in actions)],
        "samples": [p.SAMPLES/"geometry.npz",p.SAMPLES/p.CONTRACT,
                    *(p.SAMPLES/(name+".npz") for name in actions)],
        "receipts": [p.RECEIPT/"trajectories.json"]
    }
    if (p.RECEIPT/"retired.json").exists():
        groups["receipts"].append(p.RECEIPT/"retired.json")
    receipt = dict(version=p.VERSION,status="Pending visual approval",fps=p.FPS,
                   recovery=str(p.OLD_CLIPS.parent.parent),game_imported=False,nas_snapshot=None,
                   clips=len(actions),frames=sum(c["frames"] for c in spec["clips"]),
                   events=sum(len(c["event_frames"]) for c in spec["clips"]),
                   files={group:[entry(path) for path in files] for group,files in groups.items()})
    (p.RECEIPT/"manifest.json").write_text(json.dumps(receipt,indent=2,ensure_ascii=False),encoding="utf8")
    print(p.RECEIPT/"manifest.json",receipt["clips"],receipt["frames"],receipt["events"])


def main():
    assert p.OUT.name == "Motion_V3_20261224" and p.CLIPS != p.OLD_CLIPS
    args = sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else sys.argv[1:]
    if len(args)!=1:
        raise SystemExit("Expected one mode: bake | export | record")
    mode = args[0]
    os.environ["NUMBA_CACHE_DIR"] = str(p.WORK/"numba")
    for folder in (p.RECEIPT,p.ANIMS.parent,p.CLIPS,p.SAMPLES):
        folder.mkdir(parents=True,exist_ok=True)
    if mode == "bake":
        import shutil
        source,dest = p.PREVIOUS/"geometry.npz",p.SAMPLES/"geometry.npz"
        if not dest.exists():
            shutil.copy2(source,dest)
        assert hashlib.sha256(source.read_bytes()).digest()==hashlib.sha256(dest.read_bytes()).digest()
        import author
        author.bake_all()
    elif mode == "export":
        import blender_io
        blender_io.export()
    elif mode == "record":
        record()
    else:
        raise ValueError(mode)


if __name__=="__main__":
    main()
