"""Set up isolated F-drive AuthorHost for MaleFaceCustomizer20261129.

Follows WORKFLOW.md §4.1:
- Scripts live under D:/FPS3D/FPSGAME/Tools/MaleFaceCustomizer/
- AuthorHost & intermediate artifacts live under F:/FPSGAMEData/ArtProduction/MaleFaceCustomizer20261129/
- Read-only junctions link only the required source packages (AsianMale_Jason & JasonPlayer20261003).
- Output packages are written exclusively into AuthorHost/Content/Characters/ModularOutfit20260924/MaleFaceCustomizer20261129/.
"""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

PROD_ROOT = Path("F:/FPSGAMEData/ArtProduction/MaleFaceCustomizer20261129")
HOST = PROD_ROOT / "AuthorHost"
GAME_CONTENT = Path("F:/FPSGAMEData/Content")


def ensure_junction(link: Path, target: Path) -> None:
    if not target.exists():
        raise FileNotFoundError(f"Junction target missing: {target}")
    if link.exists():
        return
    link.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        ["cmd", "/c", "mklink", "/J", str(link), str(target)],
        check=True,
        capture_output=True,
        text=True,
    )


def main() -> None:
    PROD_ROOT.mkdir(parents=True, exist_ok=True)
    HOST.mkdir(parents=True, exist_ok=True)
    (PROD_ROOT / "Presets").mkdir(parents=True, exist_ok=True)
    (PROD_ROOT / "MorphData").mkdir(parents=True, exist_ok=True)
    (PROD_ROOT / "Before").mkdir(parents=True, exist_ok=True)
    (PROD_ROOT / "Logs").mkdir(parents=True, exist_ok=True)

    uproject = HOST / "MaleFaceAuthor.uproject"
    uproject.write_text(
        json.dumps(
            {
                "FileVersion": 3,
                "EngineAssociation": "5.8",
                "Plugins": [
                    {"Name": name, "Enabled": True}
                    for name in (
                        "MetaHumanCharacter",
                        "RigLogic",
                        "HairStrands",
                        "PythonScriptPlugin",
                        "EditorScriptingUtilities",
                        "GeometryScripting",
                    )
                ],
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    cfg = HOST / "Config/DefaultEngine.ini"
    cfg.parent.mkdir(parents=True, exist_ok=True)
    cfg.write_text(
        "\n".join(
            [
                "[/Script/Engine.RendererSettings]",
                "r.SkinCache.CompileShaders=True",
                "r.VirtualTextures=True",
                "r.GPUSkin.UnlimitedBoneInfluences=True",
                "r.GPUSkin.Support16BitBoneIndex=True",
                "",
                "[ConsoleVariables]",
                "TextureGraph.AllowCommandlets=1",
                "",
                "[/Script/WindowsTargetPlatform.WindowsTargetSettings]",
                "DefaultGraphicsRHI=DefaultGraphicsRHI_DX12",
                "-D3D12TargetedShaderFormats=PCD3D_SM5",
                "+D3D12TargetedShaderFormats=PCD3D_SM6",
                "",
            ]
        ),
        encoding="utf-8",
    )

    # Read-only dependency junctions into AuthorHost/Content
    ensure_junction(
        HOST / "Content/AsianMale_Jason",
        GAME_CONTENT / "AsianMale_Jason",
    )
    ensure_junction(
        HOST / "Content/Characters/ModularOutfit20260924/JasonPlayer20261003",
        GAME_CONTENT / "Characters/ModularOutfit20260924/JasonPlayer20261003",
    )

    # Physical writable output directory for this task only
    out_pkg_dir = HOST / "Content/Characters/ModularOutfit20260924/MaleFaceCustomizer20261129"
    out_pkg_dir.mkdir(parents=True, exist_ok=True)

    receipt = {
        "prod_root": str(PROD_ROOT),
        "author_host": str(uproject),
        "readonly_junctions": {
            str(HOST / "Content/AsianMale_Jason"): str(GAME_CONTENT / "AsianMale_Jason"),
            str(HOST / "Content/Characters/ModularOutfit20260924/JasonPlayer20261003"): str(
                GAME_CONTENT / "Characters/ModularOutfit20260924/JasonPlayer20261003"
            ),
        },
        "writable_output_dir": str(out_pkg_dir),
    }
    (PROD_ROOT / "author_host_receipt.json").write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    print("AUTHOR_HOST_READY", json.dumps(receipt))


if __name__ == "__main__":
    main()
