r"""Step 1: Backup + unify bipod catalog entries across all 6 LMGs & Snipers in gunsmith.json
and unify Cold-Steel workbench bipod icons to QJB-201's bipod icon (with 'false' = no-bipod icon).
"""
import hashlib, json, shutil
from pathlib import Path

GUNSMITH = Path(r"D:\FPS3D\FPSGAME\Content\ColdSteelData\gunsmith.json")
ICON_DIR = Path(r"D:\FPS3D\FPSGAME\Content\ColdSteelData\AttachmentIcons20260913")
FRAMED   = ICON_DIR / "FramedFirearms"
BACKUP   = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\UnifiedBipod201_20261226\Before")
BACKUP.mkdir(parents=True, exist_ok=True)


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for ch in iter(lambda: f.read(65536), b""):
            h.update(ch)
    return h.hexdigest()


def backup_file(p: Path, manifest: dict):
    if not p.exists():
        return
    rel = p.relative_to(Path(r"D:\FPS3D\FPSGAME"))
    dst = BACKUP / rel
    dst.parent.mkdir(parents=True, exist_ok=True)
    if not dst.exists():
        shutil.copy2(p, dst)
    manifest[str(rel).replace("\\", "/")] = {
        "sha256_before": sha256(dst),
        "bytes": dst.stat().st_size,
        "backup": str(dst),
    }


def main():
    manifest = {}
    targets_to_backup = [
        GUNSMITH,
        FRAMED / "ue_lmg201_bipod_false.png",
        ICON_DIR / "ue_lmg201_bipod_false.png",
        FRAMED / "ue_lmg201_category_bipod.png",
        ICON_DIR / "ue_lmg201_category_bipod.png",
        FRAMED / "bipod_false.png",
        ICON_DIR / "bipod_false.png",
        FRAMED / "ue_m249_bipod_false.png",
    ]
    for p in targets_to_backup:
        backup_file(p, manifest)

    # 1. Patch gunsmith.json
    data = json.loads(GUNSMITH.read_text(encoding="utf-8"))
    print("Top slots:", data.get("slots"))
    print("Top categories:", data.get("categories"))
    print("Top defaults:", data.get("defaults"))

    bipod_map = {
        "ue_lmg201":      ("lmg201_bipod", True),
        "ue_pkm_lowpoly": ("pkm_bipod", True),
        "ue_m249":        ("m249_bipod", True),
        "ue_m24":         ("m24_foldable_bipod", False),
        "ue_svd":         ("svd_bipod", True),
        "ue_svch":        ("svch_bipod", True),
    }

    unified_special = [
        "架设｜静止靠近箱体、矮墙或窗台等支撑面瞄准时自动架枪：后坐力 -66%，枪械稳定性 +66%，腰射散布 -45%；架设时限制移动与转角，换弹期间按住瞄准保持架设，取消瞄准解除。"
    ]

    found = set()
    for w in data["weapons"]:
        wid = w["id"]
        if wid not in bipod_map:
            continue
        found.add(wid)
        opt_id, has_underbarrel = bipod_map[wid]

        # Ensure bipod is in allowed
        if "bipod" not in w["allowed"]:
            w["allowed"].append("bipod")

        # Remove baked factory bipod ADS penalty from ue_lmg201.base!
        if wid == "ue_lmg201" and "ads_percent" in w.get("base", {}):
            old_val = w["base"].pop("ads_percent")
            print(f"Removed ue_lmg201.base.ads_percent = {old_val}")

        # Update SVD / SVCh neutral trait text to mention 脚架
        if wid in ("ue_svd", "ue_svch"):
            for tr in w.get("traits", []):
                txt = tr.get("text", "")
                if "与前握把全部可改造" in txt and "脚架" not in txt:
                    tr["text"] = txt.replace("与前握把全部可改造", "、前握把与脚架全部可改造")

        false_desc = (
            "默认配置，未安装双脚架。可在枪匠改造台加装战术双脚架，且不与前握把冲突。"
            if has_underbarrel
            else "默认配置，未安装双脚架。可在枪匠改造台加装战术双脚架。"
        )
        bipod_desc = (
            "双侧磷化钢支腿配滚花伸缩锁环与锯齿脚垫，安装于护木前下方，可与前握把同时安装。"
            if has_underbarrel
            else "双侧磷化钢支腿配滚花伸缩锁环与锯齿脚垫，安装于枪身前护木下方。"
        )

        w["options"]["bipod"] = [
            {
                "id": "false",
                "name": "无脚架",
                "description": false_desc,
                "effects": [],
                "stats": {},
                "special_effects": [],
            },
            {
                "id": opt_id,
                "name": "战术双脚架",
                "description": bipod_desc,
                "effects": [
                    {
                        "text": "开镜耗时 +10%",
                        "benefit": -1,
                    }
                ],
                "stats": {
                    "ads_percent": 0.1,
                },
                "special_effects": list(unified_special),
            },
        ]
        print(f"Updated {wid:16s} -> default=false (无脚架), option={opt_id} (战术双脚架, +10% ADS)")

    assert found == set(bipod_map.keys()), f"Missing weapons: {set(bipod_map) - found}"
    GUNSMITH.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    # 2. Unify Cold-Steel workbench icons:
    #    - category_bipod.png & bipod_tactical_bipod.png = QJB-201 bipod icon
    #    - ue_lmg201_bipod_false.png & ue_m249_bipod_false.png = bipod_false.png (no-bipod icon)
    src_bipod_framed = BACKUP / "Content/ColdSteelData/AttachmentIcons20260913/FramedFirearms/ue_lmg201_category_bipod.png"
    src_bipod_plain  = BACKUP / "Content/ColdSteelData/AttachmentIcons20260913/ue_lmg201_category_bipod.png"
    src_false_framed = BACKUP / "Content/ColdSteelData/AttachmentIcons20260913/FramedFirearms/bipod_false.png"
    src_false_plain  = BACKUP / "Content/ColdSteelData/AttachmentIcons20260913/bipod_false.png"

    for dst in (FRAMED / "category_bipod.png", FRAMED / "bipod_tactical_bipod.png"):
        shutil.copy2(src_bipod_framed, dst)
        print("Wrote framed 201 bipod icon:", dst.name)
    for dst in (ICON_DIR / "category_bipod.png", ICON_DIR / "bipod_tactical_bipod.png"):
        shutil.copy2(src_bipod_plain, dst)
        print("Wrote plain 201 bipod icon:", dst.name)

    for dst in (FRAMED / "ue_lmg201_bipod_false.png", FRAMED / "ue_m249_bipod_false.png"):
        shutil.copy2(src_false_framed, dst)
        print("Reset framed no-bipod icon:", dst.name)
    shutil.copy2(src_false_plain, ICON_DIR / "ue_lmg201_bipod_false.png")
    print("Reset plain no-bipod icon: ue_lmg201_bipod_false.png")

    (BACKUP / "backup_manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    print("BACKUP_MANIFEST_OK:", BACKUP / "backup_manifest.json")


if __name__ == "__main__":
    main()
