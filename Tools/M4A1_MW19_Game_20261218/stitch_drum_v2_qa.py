"""Stitch DrumV2 MW19 Cycles 4-View, Extreme Macro, and Dual-4K UV Packing QA sheets."""
import json
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

OUT_DIR = Path(r'd:\FPS3D\FPSGAME\Work\M4A1_MW19_Game_20261218\DrumV2_MW19')
QA_DIR = OUT_DIR / 'QA'
REC = json.loads((OUT_DIR / 'drum_v2_audit_receipt.json').read_text(encoding='utf-8'))


def load_font(sz):
    for p in ('C:/Windows/Fonts/bahnschrift.ttf', 'C:/Windows/Fonts/arialbd.ttf'):
        if Path(p).exists():
            return ImageFont.truetype(p, sz)
    return ImageFont.load_default()


def stitch_2x2(items, out_png, cw=960, ch=680, bg=(214, 218, 224), hdr_bg=(36, 42, 52)):
    pad, hdr = 14, 34
    W = 2 * cw + 3 * pad
    H = 2 * (ch + hdr) + 3 * pad
    can = Image.new('RGB', (W, H), bg)
    dr = ImageDraw.Draw(can)
    fnt = load_font(18)
    for idx, (lbl, p) in enumerate(items):
        r, c = divmod(idx, 2)
        x0 = pad + c * (cw + pad)
        y0 = pad + r * (ch + hdr + pad)
        dr.rectangle([x0, y0, x0 + cw, y0 + hdr], fill=hdr_bg)
        dr.text((x0 + 12, y0 + 7), lbl, fill=(235, 240, 248), font=fnt)
        im = Image.open(p).convert('RGB').resize((cw, ch), Image.Resampling.LANCZOS)
        can.paste(im, (x0, y0 + hdr))
    can.save(out_png, optimize=True)
    print('WROTE_SHEET', out_png, can.size)


def stitch_uv(uv_sets, out_png):
    pad, hdr, uw = 16, 42, 1024
    can = Image.new('RGB', (2 * uw + 3 * pad, uw + hdr + 2 * pad), (20, 24, 30))
    dr = ImageDraw.Draw(can)
    fnt = load_font(20)
    for idx, st in enumerate(uv_sets):
        x0 = pad + idx * (uw + pad)
        y0 = pad
        lbl = (f"{st['set']} (4096x4096) | Util: {st['utilization_pct']:.2f}% | "
               f"Overlap: {st['overlap_pct']:.3f}% | Tris: {st['tris']:,}")
        dr.rectangle([x0, y0, x0 + uw, y0 + hdr], fill=(34, 42, 54))
        dr.text((x0 + 14, y0 + 10), lbl, fill=(236, 242, 250), font=fnt)
        im = Image.open(st['preview_png']).convert('RGB').resize((uw, uw), Image.Resampling.LANCZOS)
        can.paste(im, (x0, y0 + hdr))
    can.save(out_png, optimize=True)
    print('WROTE_SHEET', out_png, can.size)


def main():
    stitch_2x2(REC['qa_renders']['4view'], QA_DIR / 'DrumV2_Cycles_4View_Sheet.png')
    stitch_2x2(REC['qa_renders']['macro'], QA_DIR / 'DrumV2_Cycles_Macro_Sheet.png')
    stitch_uv(REC['uv_sets'], QA_DIR / 'DrumV2_UV_Packing_Sheet.png')


if __name__ == '__main__':
    main()
