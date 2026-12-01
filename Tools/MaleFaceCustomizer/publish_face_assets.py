"""Publish MaleFaceCustomizer20261129 UE assets from AuthorHost to F:/FPSGAMEData/Content
and atomically update Content/ColdSteelData/player_body.json via config_transaction.py.
"""

from __future__ import annotations

import hashlib
import json
import pathlib
import runpy
import shutil
from datetime import datetime

PROD_ROOT = pathlib.Path("F:/FPSGAMEData/ArtProduction/MaleFaceCustomizer20261129")
AUTHOR_CONTENT = PROD_ROOT / "AuthorHost/Content/Characters/ModularOutfit20260924/MaleFaceCustomizer20261129"
LIVE_CONTENT = pathlib.Path("F:/FPSGAMEData/Content/Characters/ModularOutfit20260924/MaleFaceCustomizer20261129")
GAME_ROOT = pathlib.Path("D:/FPS3D/FPSGAME")
PLAYER_BODY_JSON = GAME_ROOT / "Content/ColdSteelData/player_body.json"
BUILD_REPORT = PROD_ROOT / "build_report.json"
BEFORE_DIR = PROD_ROOT / "Before"
RECEIPT_PATH = PROD_ROOT / "publish_receipt.json"

OUT_PKG = "/Game/Characters/ModularOutfit20260924/MaleFaceCustomizer20261129"


def sha256_file(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> None:
    if not BUILD_REPORT.exists():
        raise FileNotFoundError(f"Missing {BUILD_REPORT}; run build_face_assets.py first.")
    report = json.loads(BUILD_REPORT.read_text(encoding="utf-8"))
    if report.get("bad_plugin_deps"):
        raise RuntimeError(f"Refusing to publish: non-empty /MetaHumanCharacter deps: {report['bad_plugin_deps']}")
    if report.get("errors"):
        raise RuntimeError(f"Refusing to publish: build errors present: {report['errors']}")

    # 1. Copy physical .uasset files from AuthorHost -> live F:/FPSGAMEData/Content
    if not AUTHOR_CONTENT.exists():
        raise FileNotFoundError(f"Missing AuthorHost output folder: {AUTHOR_CONTENT}")

    LIVE_CONTENT.mkdir(parents=True, exist_ok=True)
    published_files = []
    for src in sorted(AUTHOR_CONTENT.rglob("*.uasset")):
        rel = src.relative_to(AUTHOR_CONTENT)
        dst = LIVE_CONTENT / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        published_files.append({
            "relative": rel.as_posix(),
            "size_bytes": dst.stat().st_size,
            "sha256": sha256_file(dst),
        })

    if not published_files:
        raise RuntimeError("No .uasset files found to publish.")

    # 2. Backup pre-change player_body.json to F:/FPSGAMEData/ArtProduction/MaleFaceCustomizer20261129/Before/
    BEFORE_DIR.mkdir(parents=True, exist_ok=True)
    before_bytes = PLAYER_BODY_JSON.read_bytes()
    backup_path = BEFORE_DIR / "player_body.before.json"
    if not backup_path.exists():
        backup_path.write_bytes(before_bytes)

    # 3. Build scoped candidate update for heads.jason ONLY
    candidate = json.loads(before_bytes.decode("utf-8-sig"))
    grooms_map = report["grooms"]

    jason = candidate["heads"]["jason"]
    jason["mesh"] = f"{OUT_PKG}/SKM_Jason_head_Customizable.SKM_Jason_head_Customizable"
    jason.setdefault("materials", {})["mat_eye"] = f"{OUT_PKG}/Materials/MI_MFC_Eye.MI_MFC_Eye"
    # Base permanent groom = eyelashes only; eyebrows & beards become selectable modular tables below
    jason["grooms"] = [
        {
            "asset": grooms_map["Eyelashes/default"]["asset"],
            "binding": grooms_map["Eyelashes/default"]["binding"],
        }
    ]

    hair_keys = ["curly_fade", "side_swept", "clean", "slick_back", "messy", "casual", "swept_up", "layered", "buzz_cut"]
    hair_styles = jason.setdefault("hair_styles", {})
    for hk in hair_keys:
        hair_styles[hk] = {
            "grooms": [
                {
                    "asset": grooms_map[f"Hair/{hk}"]["asset"],
                    "binding": grooms_map[f"Hair/{hk}"]["binding"],
                }
            ]
        }
    hair_styles["bald"] = {"grooms": []}

    eyebrow_keys = ["default", "natural", "flat_thick", "slight_arch", "slit"]
    jason["eyebrow_styles"] = {
        ek: {
            "grooms": [
                {
                    "asset": grooms_map[f"Eyebrows/{ek}"]["asset"],
                    "binding": grooms_map[f"Eyebrows/{ek}"]["binding"],
                }
            ]
        }
        for ek in eyebrow_keys
    }

    beard_keys = ["short_stubble", "mid_stubble", "goatee", "short_full", "long_full"]
    beard_styles = {"none": {"grooms": []}}
    for bk in beard_keys:
        beard_styles[bk] = {
            "grooms": [
                {
                    "asset": grooms_map[f"Beards/{bk}"]["asset"],
                    "binding": grooms_map[f"Beards/{bk}"]["binding"],
                }
            ]
        }
    jason["beard_styles"] = beard_styles

    owned_paths = [
        ("heads", "jason", "mesh"),
        ("heads", "jason", "materials", "mat_eye"),
        ("heads", "jason", "grooms"),
        ("heads", "jason", "eyebrow_styles"),
        ("heads", "jason", "beard_styles"),
        *[("heads", "jason", "hair_styles", hk) for hk in hair_keys + ["bald"]],
    ]

    commit = runpy.run_path(str(GAME_ROOT / "Tools/PlayerBody/config_transaction.py"))["commit"]
    tx_receipt = commit(
        PLAYER_BODY_JSON,
        before_bytes,
        candidate,
        owned_paths=owned_paths,
        producer=__file__,
    )

    receipt = {
        "timestamp": datetime.now().isoformat(),
        "source_dir": str(AUTHOR_CONTENT),
        "published_dir": str(LIVE_CONTENT),
        "published_uasset_count": len(published_files),
        "published_files": published_files,
        "player_body_backup": str(backup_path),
        "config_transaction_receipt": tx_receipt,
        "git_commit": "",
        "git_push": "",
    }
    RECEIPT_PATH.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"PUBLISHED {len(published_files)} .uasset files to {LIVE_CONTENT}")
    print(f"player_body.json transaction committed: {tx_receipt}")
    print(f"Receipt saved to: {RECEIPT_PATH}")


if __name__ == "__main__":
    main()
