"""Stitch raw UE 5.8 D3D12 QA frames into two clean contact sheets for visual inspection."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

OUT_DIR = Path(r"F:/FPSGAMEData/ArtReviews/Throwables/XM108_UE5_D3D12_QA")
RAW_DIR = OUT_DIR / "Raw"

try:
    FONT = ImageFont.truetype("C:/Windows/Fonts/msyhbd.ttc", 22)
    TITLE_FONT = ImageFont.truetype("C:/Windows/Fonts/msyhbd.ttc", 28)
except Exception:
    FONT = ImageFont.load_default()
    TITLE_FONT = FONT


def stitch_sheet(title: str, items: list[tuple[str, str]], cols: int, out_path: Path, raw_dir: Path = RAW_DIR):
    tw, th = 640, 360
    pad = 16
    hdr = 56
    rows = (len(items) + cols - 1) // cols
    W = cols * tw + (cols + 1) * pad
    H = hdr + rows * (th + 34) + (rows + 1) * pad
    canvas = Image.new("RGB", (W, H), (16, 18, 22))
    draw = ImageDraw.Draw(canvas)
    draw.text((pad, 14), title, fill=(242, 245, 250), font=TITLE_FONT)

    for idx, (fname, label) in enumerate(items):
        r, c = divmod(idx, cols)
        x = pad + c * (tw + pad)
        y = hdr + pad + r * (th + 34 + pad)
        fp = raw_dir / fname
        if fp.exists():
            im = Image.open(fp).convert("RGB").resize((tw, th), Image.Resampling.LANCZOS)
            canvas.paste(im, (x, y))
        else:
            draw.rectangle([x, y, x + tw, y + th], fill=(60, 20, 20))
        draw.rectangle([x, y + th, x + tw, y + th + 32], fill=(28, 32, 40))
        draw.text((x + 10, y + th + 4), label, fill=(232, 238, 248), font=FONT)

    canvas.save(out_path)
    print(f"[SHEET] Saved {out_path} ({W}x{H})", flush=True)


if __name__ == "__main__":
    if (OUT_DIR / "RawHandheld").exists() and any((OUT_DIR / "RawHandheld").glob("*.png")):
        stitch_sheet(
            "UE 5.8 D3D12 Real-Engine QA — XM-108 Handheld Locomotion (V14) & Magic-Style Red Trajectory Arc",
            [
                ("01_HeldDraw_022s.png",        "1. HeldDraw (t=0.22s · Backpack Right-Click Raise)"),
                ("02_HeldIdle_Ready.png",       "2. HeldIdle (Pin Intact · Upright Ready Stance)"),
                ("03_HeldWalk_StrideA.png",     "3. HeldWalk Stride A (Weighted Carry Sway)"),
                ("04_HeldWalk_StrideB.png",     "4. HeldWalk Stride B (Counter-Phase Swing)"),
                ("05_HeldSprint_DriveA.png",    "5. HeldSprint Drive A (Tactical Carry Pump)"),
                ("06_HeldSprint_DriveB.png",    "6. HeldSprint Drive B (Anti-Phase Arm Drive)"),
                ("07_CookAim_RedArc_1P.png",    "7. 1P Hold-Aim + Live C++ Red Trajectory Arc"),
                ("08_RedArc_SideOverview.png",  "8. Side View: Parabolic Red Arc + Landing Ring + Bounce"),
            ],
            cols=4,
            out_path=OUT_DIR / "Sheet_UE5_D3D12_Handheld_And_RedArc.png",
            raw_dir=OUT_DIR / "RawHandheld",
        )
    if RAW_DIR.exists() and any(RAW_DIR.glob("*.png")):
        stitch_sheet(
            "UE 5.8 D3D12 Real-Engine QA — XM-108 4K PBR Macro & 1P In-Hand Grip/Pin-Yank (V13)",
            [
                ("01_Macro_XM108_UE5_D3D12.png", "1. SM_XM108_Frag_Full Macro (9.30cm · 4K SM6 PBR)"),
                ("02_1P_Present_022s.png",       "2. 1P Draw Present (t=0.22s · hand_r Grip Fit)"),
                ("03_1P_PinGrab_038s.png",       "3. 1P Pin Grab (t=0.38s · Left Finger Hook)"),
                ("04_1P_PinYank_050s.png",       "4. 1P Pin Yank (t=0.50s · Hex Ring on index_03_l)"),
                ("05_1P_CookIdle_120s.png",      "5. 1P CookIdle (t=1.20s · Live Studio Delta Sway)"),
                ("11_Blast_004s_IgnitionFlash.png", "6. Blast t=0.04s Preview"),
            ],
            cols=3,
            out_path=OUT_DIR / "Sheet_UE5_D3D12_1P_XM108.png",
        )
        stitch_sheet(
            "UE 5.8 D3D12 Real-Engine QA — AXM108ExplosionFX AAA Shockwave + Smoke/Dust/Mist Timeline",
            [
                ("11_Blast_004s_IgnitionFlash.png",     "t=0.04s · Ignition Flash + Fireball + Early Mach Dome"),
                ("12_Blast_014s_MachDomeShock.png",     "t=0.14s · Supersonic Mach Condensation Dome + Shock Ring"),
                ("13_Blast_032s_GroundMistCurtain.png", "t=0.32s · Ground Dust/Mist Shock Curtain + Debris Spray"),
                ("14_Blast_072s_BillowMistRoll.png",    "t=0.72s · Surging Rolling Ground Mist + Charcoal Smoke"),
                ("15_Blast_155s_SmokePlumeHaze.png",    "t=1.55s · Wide Expanding Mist Veil + Rising Smoke Plume"),
                ("16_Blast_300s_LingeringDust.png",     "t=3.00s · Lingering Battlefield Smoke/Mist + Scorch Crater"),
            ],
            cols=3,
            out_path=OUT_DIR / "Sheet_UE5_D3D12_AAA_Blast_Timeline.png",
        )
