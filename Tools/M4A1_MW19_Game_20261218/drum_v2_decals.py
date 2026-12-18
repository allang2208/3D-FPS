"""Generate crisp high-resolution tactical decal & micro-engraving maps for DrumV2 MW19.

Outputs (saved to target directory):
  - decal_front_face_markings.png  (1024x1024 RGBA: DataMatrix QR plate + 5.56x45 NATO / 60 RDS + curved winding arrow)
  - decal_front_face_height.png    (1024x1024 L: crisp engraved height/bump mask for front polymer moldings & laser QR)
  - decal_rear_scale_arc.png       (1024x1024 RGBA: recessed 60 / 45 / 30 / 15 radial ticks & numerals below witness arc)
  - decal_rear_scale_height.png    (1024x1024 L: crisp height/bump mask for rear molded scale)
  - decal_headstamp_556.png        (512x512 L: circular '5.56  NATO' engraved brass cartridge headstamp)
"""
from pathlib import Path
import math
import random
from PIL import Image, ImageDraw, ImageFont, ImageFilter


def _load_font(size, bold=True):
    candidates = (
        ['C:/Windows/Fonts/bahnschrift.ttf', 'C:/Windows/Fonts/arialbd.ttf', 'C:/Windows/Fonts/consolab.ttf']
        if bold else
        ['C:/Windows/Fonts/bahnschrift.ttf', 'C:/Windows/Fonts/arial.ttf', 'C:/Windows/Fonts/consola.ttf']
    )
    for p in candidates:
        if Path(p).exists():
            try:
                return ImageFont.truetype(p, size)
            except Exception:
                pass
    return ImageFont.load_default()


def _draw_rotated_text(canvas, text, center_xy, angle_deg, font, fill):
    tmp = Image.new('RGBA', (260, 100), (0, 0, 0, 0))
    d = ImageDraw.Draw(tmp)
    bbox = d.textbbox((0, 0), text, font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    d.text(((260 - tw) // 2 - bbox[0], (100 - th) // 2 - bbox[1]), text, font=font, fill=fill)
    rot = tmp.rotate(angle_deg, resample=Image.Resampling.BICUBIC, expand=True)
    x = int(round(center_xy[0] - rot.width * 0.5))
    y = int(round(center_xy[1] - rot.height * 0.5))
    canvas.alpha_composite(rot, (x, y))


def generate_drum_decals(out_dir: Path):
    """Build crisp planar decals aligned directly to canonical drum XZ coordinates.

    Front/Rear planar coordinate mapping (meters, relative to drum cylinder center (0, CYL_Z)):
      u = (x / R_MAP) * 0.5 + 0.5,  v = ((z - CYL_Z) / R_MAP) * 0.5 + 0.5
      where R_MAP = 0.062 m covers the full drum disk [-0.062, +0.062].
      In PIL image space (top-left origin): px = u * W, py = (1 - v) * H.
    """
    out_dir.mkdir(parents=True, exist_ok=True)
    R_MAP = 0.062

    def to_px(x_m, dz_m, sz):
        u = (x_m / R_MAP) * 0.5 + 0.5
        v = (dz_m / R_MAP) * 0.5 + 0.5
        return (u * sz, (1.0 - v) * sz)

    # ------------------------------------------------------------------
    # 1. FRONT FACE MARKINGS (-Y face viewed from front: +X is left in front view?
    #    Wait: in canonical coords, looking FROM -Y TOWARD +Y (front view):
    #      world +Z is UP, world +X is RIGHT? Check cross(cam_fwd=+Y, up=+Z) = +X!
    #      YES! Looking along +Y with +Z up, +X is to the RIGHT!
    #      Verify against VIEW 02: QR DataMatrix is on the RIGHT (3 o'clock = +X),
    #      curved winding arrow is at 5 o'clock (+X, -Z), and '5.56x45 NATO / 60 RDS'
    #      is at 6 o'clock (X=0, Z=-0.043 m)!
    # ------------------------------------------------------------------
    S = 1024
    front_col = Image.new('RGBA', (S, S), (0, 0, 0, 0))
    front_h = Image.new('L', (S, S), 128)
    df_c = ImageDraw.Draw(front_col)
    df_h = ImageDraw.Draw(front_h)

    # (a) Subtle MW19 laser-etched muted silver-gray DataMatrix 2D Property Plate at 3 o'clock
    rng = random.Random(20261218)
    qr_cx, qr_cy = to_px(0.0414, 0.0005, S)
    qr_half = int(0.0044 / (2.0 * R_MAP) * S)
    pad = 3
    df_c.rectangle(
        [qr_cx - qr_half - pad, qr_cy - qr_half - pad, qr_cx + qr_half + pad, qr_cy + qr_half + pad],
        fill=(18, 20, 22, 185), outline=(72, 76, 80, 120), width=1,
    )
    df_h.rectangle(
        [qr_cx - qr_half - pad, qr_cy - qr_half - pad, qr_cx + qr_half + pad, qr_cy + qr_half + pad],
        fill=118,
    )
    cells = 14
    cell_sz = (2 * qr_half) / cells
    for r in range(cells):
        for c in range(cells):
            on = False
            if c == 0 or r == cells - 1:
                on = True
            elif r == 0:
                on = (c % 2 == 0)
            elif c == cells - 1:
                on = (r % 2 == 1)
            else:
                on = rng.random() > 0.48
            if on:
                x0 = qr_cx - qr_half + c * cell_sz
                y0 = qr_cy - qr_half + r * cell_sz
                bright = rng.randint(110, 138)
                df_c.rectangle([x0 + 0.5, y0 + 0.5, x0 + cell_sz - 0.5, y0 + cell_sz - 0.5], fill=(bright, bright - 2, bright - 3, 185))
                df_h.rectangle([x0 + 0.5, y0 + 0.5, x0 + cell_sz - 0.5, y0 + cell_sz - 0.5], fill=138)

    # (b) Crisp molded bottom inscription: "5.56x45 NATO" / "60 RDS" at 6 o'clock
    f_big = _load_font(27, bold=True)
    f_sml = _load_font(23, bold=True)
    for text, dz, fnt in (
        ('5.56×45 NATO', -0.0410, f_big),
        ('60 RDS', -0.0468, f_sml),
    ):
        tx, ty = to_px(0.0, dz, S)
        tmp_h = Image.new('RGBA', (S, S), (0, 0, 0, 0))
        _draw_rotated_text(tmp_h, text, (tx, ty), 0.0, fnt, (255, 255, 255, 255))
        mask = tmp_h.split()[3]
        _draw_rotated_text(front_col, text, (tx, ty), 0.0, fnt, (124, 126, 122, 165))
        h_layer = Image.new('L', (S, S), 166)
        front_h.paste(h_layer, (0, 0), mask)

    # (c) Crisp curved winding directional arrow at 5 o'clock
    pts = []
    for k in range(25):
        ang = math.radians(122.0 + 26.0 * k / 24.0)
        pts.append(to_px(0.0432 * math.sin(ang), 0.0432 * math.cos(ang), S))
    df_c.line(pts, fill=(132, 134, 128, 175), width=5, joint='curve')
    df_h.line(pts, fill=168, width=5, joint='curve')
    p_tip = pts[-1]
    p_prev = pts[-3]
    dx, dy = p_tip[0] - p_prev[0], p_tip[1] - p_prev[1]
    L = max(1e-5, math.hypot(dx, dy))
    ux, uy = dx / L, dy / L
    nx, ny = -uy, ux
    tri = [
        (p_tip[0] + ux * 10, p_tip[1] + uy * 10),
        (p_tip[0] - ux * 10 + nx * 9, p_tip[1] - uy * 10 + ny * 9),
        (p_tip[0] - ux * 10 - nx * 9, p_tip[1] - uy * 10 - ny * 9),
    ]
    df_c.polygon(tri, fill=(132, 134, 128, 180))
    df_h.polygon(tri, fill=168)

    front_h = front_h.filter(ImageFilter.GaussianBlur(radius=0.8))
    front_col.save(out_dir / 'decal_front_face_markings.png')
    front_h.save(out_dir / 'decal_front_face_height.png')

    # ------------------------------------------------------------------
    # 2. REAR SCALE ARC (+Y face viewed from rear: looking along -Y with +Z up,
    #    -X is RIGHT and +X is LEFT! We encode in canonical (x, dz) directly so
    #    world-aligned projection never flips text horizontally!)
    #    Wait: when viewing +Y face from +Y looking toward -Y, a point at (+x, dz)
    #    appears on the LEFT of the image! So to read left-to-right on the +Y face,
    #    we must mirror U horizontally (u = (-x / R_MAP) * 0.5 + 0.5) inside the shader!
    #    Let's draw normally left-to-right here and use u = (-x / R_MAP)*0.5 + 0.5 on +Y!
    # ------------------------------------------------------------------
    rear_col = Image.new('RGBA', (S, S), (0, 0, 0, 0))
    rear_h = Image.new('L', (S, S), 128)
    dr_c = ImageDraw.Draw(rear_col)
    dr_h = ImageDraw.Draw(rear_h)

    def to_px_rear(xr_m, dz_m, sz):
        # xr_m > 0 is viewer's RIGHT when looking at the rear (+Y) face!
        u = (xr_m / R_MAP) * 0.5 + 0.5
        v = (dz_m / R_MAP) * 0.5 + 0.5
        return (u * sz, (1.0 - v) * sz)

    # Molded capacity ticks and numerals along inner arc R = 0.0268..0.0308 m
    f_tick = _load_font(20, bold=True)
    for k in range(13):
        ang_deg = -64.0 + 128.0 * k / 12.0
        a = math.radians(ang_deg)
        major = (k % 3 == 0)
        r0 = 0.0294 if major else 0.0299
        r1 = 0.0314
        p0 = to_px_rear(r0 * math.sin(a), r0 * math.cos(a), S)
        p1 = to_px_rear(r1 * math.sin(a), r1 * math.cos(a), S)
        col = (190, 184, 168, 210) if major else (130, 132, 134, 155)
        w_line = 4 if major else 2
        dr_c.line([p0, p1], fill=col, width=w_line)
        dr_h.line([p0, p1], fill=165 if major else 150, width=w_line)

    for lbl, ang_deg in (('60', -52.0), ('45', -17.0), ('30', +17.0), ('15', +52.0)):
        a = math.radians(ang_deg)
        px, py = to_px_rear(0.0268 * math.sin(a), 0.0268 * math.cos(a), S)
        _draw_rotated_text(rear_col, lbl, (px, py), -ang_deg, f_tick, (168, 168, 162, 185))
        tmp_m = Image.new('RGBA', (S, S), (0, 0, 0, 0))
        _draw_rotated_text(tmp_m, lbl, (px, py), -ang_deg, f_tick, (255, 255, 255, 255))
        rear_h.paste(Image.new('L', (S, S), 160), (0, 0), tmp_m.split()[3])

    rear_h = rear_h.filter(ImageFilter.GaussianBlur(radius=0.7))
    rear_col.save(out_dir / 'decal_rear_scale_arc.png')
    rear_h.save(out_dir / 'decal_rear_scale_height.png')

    # ------------------------------------------------------------------
    # 3. 5.56 NATO BRASS CARTRIDGE HEADSTAMP (512x512 L height/engraving)
    # ------------------------------------------------------------------
    HS = 512
    hs = Image.new('L', (HS, HS), 200)
    dhs = ImageDraw.Draw(hs)
    c = HS // 2
    # Outer rim bevel & primer pocket groove
    dhs.ellipse([c - 242, c - 242, c + 242, c + 242], outline=125, width=10)
    dhs.ellipse([c - 122, c - 122, c + 122, c + 122], outline=65, width=14)
    dhs.ellipse([c - 108, c - 108, c + 108, c + 108], fill=215)  # domed primer cup
    # Circular stamped 'NATO' at top, '5.56' at bottom, NATO cross-in-circle at right/left
    f_hs = _load_font(44, bold=True)
    tmp_hs = Image.new('RGBA', (HS, HS), (0, 0, 0, 0))
    _draw_rotated_text(tmp_hs, 'NATO', (c, c - 178), 0.0, f_hs, (255, 255, 255, 255))
    _draw_rotated_text(tmp_hs, '5.56', (c, c + 178), 0.0, f_hs, (255, 255, 255, 255))
    # NATO crosshair circle emblem at 3 o'clock & 9 o'clock
    dtmp = ImageDraw.Draw(tmp_hs)
    for sx in (c - 176, c + 176):
        dtmp.ellipse([sx - 18, c - 18, sx + 18, c + 18], outline=(255, 255, 255, 255), width=5)
        dtmp.line([(sx - 24, c), (sx + 24, c)], fill=(255, 255, 255, 255), width=5)
        dtmp.line([(sx, c - 24), (sx, c + 24)], fill=(255, 255, 255, 255), width=5)
    hs.paste(Image.new('L', (HS, HS), 52), (0, 0), tmp_hs.split()[3])
    hs = hs.filter(ImageFilter.GaussianBlur(radius=1.0))
    hs.save(out_dir / 'decal_headstamp_556.png')

    return {
        'front_col': out_dir / 'decal_front_face_markings.png',
        'front_h': out_dir / 'decal_front_face_height.png',
        'rear_col': out_dir / 'decal_rear_scale_arc.png',
        'rear_h': out_dir / 'decal_rear_scale_height.png',
        'headstamp': out_dir / 'decal_headstamp_556.png',
    }


if __name__ == '__main__':
    res = generate_drum_decals(Path(r'd:\FPS3D\FPSGAME\Work\M4A1_MW19_Game_20261218\DrumV2_MW19\Decals'))
    for k, v in res.items():
        print('DECAL_OK', k, v)
