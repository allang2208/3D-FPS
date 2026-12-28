"""Step 2a (R3): compose dedicated Left / Right / Top organic curved fine-line gold-wire engraving masks in mm space.

Major R3 filigree upgrades over R2:
  - ZERO boxy vertical gold rectangle ahead of left cocking serrations! (Serrations now start cleanly at Y=-14..-10,
    with a delicate curved shoulder scroll behind the 7th cartridge and balanced scrollwork behind serrations.)
  - ALL borders follow R3's smooth curved arcs (rounded trapezoid front window, curved dome height cap Z<=33.6,
    curved pill borders, rounded stadium dust cover channel & right waist window — zero sharp rectangular boxes!).
  - Harmonized airy Western gold-wire density across EVERY zone:
    * Compensator: lighter, airier delicate curling vines (~24% gold over 76% Colt royal blue, never dense blocks!)
    * Dust cover centerpiece heraldic eagle: +35% bolder & brighter line contrast so the eagle reads crisply at any range!
    * Rear slide tail panel (Y in [+19.5 .. +49.0]): richer balanced rosette matching front compensator brilliance!
"""
import math
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ORN = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M1911DeadeyeBounty_20261227\Ornament")
S = 16.0  # 16 px / mm
SIDE_Y = (-222.0, 82.0)
SIDE_Z = (-106.0, 50.0)
TOP_X = (-16.0, 16.0)
TOP_Y = SIDE_Y


def load_delicate_lines(name, gamma=1.70, crop_pct=0.0, floor=0.25):
    """Extract airy, crisp, thin engraving hairlines (delicate gold wire, never bloated blocks)."""
    im = Image.open(ORN / name).convert("L")
    if crop_pct > 0:
        dx = int(im.width * crop_pct); dy = int(im.height * crop_pct)
        im = im.crop((dx, dy, im.width - dx, im.height - dy))
    a = np.asarray(im, dtype=np.float32) / 255.0
    a = np.clip((a - floor) / (0.86 - floor), 0.0, 1.0)
    a = np.power(a, gamma)
    return Image.fromarray((a * 255.0).astype(np.uint8))


scroll_full = load_delicate_lines("scroll_band.jpg", gamma=1.72, crop_pct=0.04, floor=0.27)
rosette = load_delicate_lines("scroll_rosette.jpg", gamma=1.52, crop_pct=0.05, floor=0.24)
# Bolder, crisper heraldic eagle centerpiece!
eagle_raw = load_delicate_lines("eagle_band.jpg", gamma=1.16, crop_pct=0.0, floor=0.20)
eb = eagle_raw.point(lambda v: 255 if v > 28 else 0).getbbox()
eagle = eagle_raw.crop((max(0, eb[0] - 8), max(0, eb[1] - 8),
                        min(eagle_raw.width, eb[2] + 8), min(eagle_raw.height, eb[3] + 8)))

h_s = scroll_full.height
scroll_strip = scroll_full.crop((int(scroll_full.width * 0.03), int(h_s * 0.04),
                                 int(scroll_full.width * 0.97), int(h_s * 0.46)))


def fillet_2d(pts, radii, segs=6):
    n = len(pts)
    rlist = [radii] * n if isinstance(radii, (int, float)) else list(radii)
    out = []
    for i in range(n):
        p0 = np.array(pts[(i - 1) % n], float)
        p1 = np.array(pts[i], float)
        p2 = np.array(pts[(i + 1) % n], float)
        r = float(rlist[i])
        v1, v2 = p0 - p1, p2 - p1
        l1, l2 = np.linalg.norm(v1), np.linalg.norm(v2)
        if r <= 1e-4 or l1 < 1e-4 or l2 < 1e-4:
            out.append(tuple(p1)); continue
        d1, d2 = v1 / l1, v2 / l2
        ang = math.acos(max(-0.9999, min(0.9999, float(np.dot(d1, d2)))))
        if ang < 0.05 or ang > math.pi - 0.05:
            out.append(tuple(p1)); continue
        half = ang * 0.5
        t = min(r / math.tan(half), 0.45 * min(l1, l2))
        r = t * math.tan(half)
        t1, t2 = p1 + d1 * t, p1 + d2 * t
        bis = d1 + d2; bis /= (np.linalg.norm(bis) + 1e-9)
        cen = p1 + bis * (r / math.sin(half))
        a1 = math.atan2(t1[1] - cen[1], t1[0] - cen[0])
        a2 = math.atan2(t2[1] - cen[1], t2[0] - cen[0])
        da = (a2 - a1 + math.pi) % (2 * math.pi) - math.pi
        for k in range(segs + 1):
            a = a1 + da * (k / segs)
            out.append((float(cen[0] + r * math.cos(a)), float(cen[1] + r * math.sin(a))))
    return out


def make_seamless_strip(art: Image.Image, target_w: int, target_h: int) -> Image.Image:
    sc = target_h / art.height
    tw = max(8, int(round(art.width * sc)))
    tile = np.asarray(art.resize((tw, target_h), Image.LANCZOS), dtype=np.float32)
    tile_m = tile[:, ::-1]
    ov = max(8, int(tw * 0.14))
    step = max(4, tw - ov)
    out = np.zeros((target_h, target_w + tw), dtype=np.float32)
    w_ov = 0.5 - 0.5 * np.cos(np.linspace(0, np.pi, ov, dtype=np.float32))
    x, k = 0, 0
    while x < target_w:
        src = tile_m if (k % 2 == 1) else tile
        if k == 0:
            out[:, x:x + tw] = src
        else:
            out[:, x:x + ov] = out[:, x:x + ov] * (1.0 - w_ov[None, :]) + src[:, :ov] * w_ov[None, :]
            out[:, x + ov:x + tw] = src[:, ov:]
        x += step; k += 1
    return Image.fromarray(np.clip(out[:, :target_w], 0, 255).astype(np.uint8))


class Canvas:
    def __init__(self, u_range, v_range):
        self.u0, self.u1 = u_range
        self.v0, self.v1 = v_range
        self.W = int(round((self.u1 - self.u0) * S))
        self.H = int(round((self.v1 - self.v0) * S))
        self.R = np.zeros((self.H, self.W), dtype=np.uint8)
        self.G = np.zeros((self.H, self.W), dtype=np.uint8)
        self.B = np.zeros((self.H, self.W), dtype=np.uint8)

    def px(self, u, v):
        return ((u - self.u0) * S, (self.v1 - v) * S)

    def box_px(self, u0, u1, v0, v1):
        x0, y1 = self.px(u0, v0)
        x1, y0 = self.px(u1, v1)
        return [int(round(x0)), int(round(y0)), int(round(x1)), int(round(y1))]

    def mask_rrect(self, u0, u1, v0, v1, r=0.0, feather=0.0):
        m = Image.new("L", (self.W, self.H), 0)
        ImageDraw.Draw(m).rounded_rectangle(self.box_px(u0, u1, v0, v1), radius=int(r * S), fill=255)
        if feather > 0:
            m = m.filter(ImageFilter.GaussianBlur(feather * S))
        return m

    def mask_poly(self, pts_uv, feather=0.0):
        m = Image.new("L", (self.W, self.H), 0)
        ImageDraw.Draw(m).polygon([self.px(u, v) for u, v in pts_uv], fill=255)
        if feather > 0:
            m = m.filter(ImageFilter.GaussianBlur(feather * S))
        return m

    def outline_rrect(self, u0, u1, v0, v1, r=0.0, w=0.30):
        im = Image.fromarray(self.B)
        ImageDraw.Draw(im).rounded_rectangle(self.box_px(u0, u1, v0, v1), radius=int(r * S),
                                             outline=255, width=max(1, int(round(w * S))))
        self.B = np.asarray(im)

    def outline_poly(self, pts_uv, w=0.30):
        im = Image.fromarray(self.B)
        ps = [self.px(u, v) for u, v in pts_uv]
        ImageDraw.Draw(im).line(ps + [ps[0]], fill=255, width=max(1, int(round(w * S))), joint="curve")
        self.B = np.asarray(im)

    def line_uv(self, p0, p1, w=0.28):
        im = Image.fromarray(self.B)
        ImageDraw.Draw(im).line([self.px(*p0), self.px(*p1)], fill=255, width=max(1, int(round(w * S))))
        self.B = np.asarray(im)

    def fill_art(self, art, u0, u1, v0, v1, mask=None, mode="cover", gain=0.90, field_strength=200):
        b = self.box_px(u0, u1, v0, v1)
        bw, bh = b[2] - b[0], b[3] - b[1]
        if bw <= 2 or bh <= 2:
            return
        if mode == "cover":
            sc = max(bw / art.width, bh / art.height)
            a = art.resize((max(1, int(art.width * sc)), max(1, int(art.height * sc))), Image.LANCZOS)
            ox, oy = (a.width - bw) // 2, (a.height - bh) // 2
            a = a.crop((ox, oy, ox + bw, oy + bh))
        elif mode == "contain":
            sc = min(bw / art.width, bh / art.height)
            a0 = art.resize((max(1, int(art.width * sc)), max(1, int(art.height * sc))), Image.LANCZOS)
            a = Image.new("L", (bw, bh), 0)
            a.paste(a0, ((bw - a0.width) // 2, (bh - a0.height) // 2))
        elif mode == "strip":
            a = make_seamless_strip(art, bw, bh)
        else:
            a = art.resize((bw, bh), Image.LANCZOS)

        if gain != 1.0:
            a = a.point(lambda v: int(min(255, v * gain)))
        layer = Image.new("L", (self.W, self.H), 0)
        layer.paste(a, (b[0], b[1]))
        la = np.asarray(layer, dtype=np.float32)
        if mask is not None:
            ma = np.asarray(mask, dtype=np.float32) / 255.0
            la *= ma
            fa = (ma * field_strength).astype(np.uint8)
        else:
            fm = self.mask_rrect(u0, u1, v0, v1)
            fa = (np.asarray(fm, dtype=np.float32) * (field_strength / 255.0)).astype(np.uint8)
        self.R = np.maximum(self.R, np.clip(la, 0, 255).astype(np.uint8))
        self.G = np.maximum(self.G, fa)

    def save(self, path):
        Image.merge("RGB", (Image.fromarray(self.R), Image.fromarray(self.G), Image.fromarray(self.B))).save(path)


def build_side(is_left: bool) -> Canvas:
    c = Canvas(SIDE_Y, SIDE_Z)

    # 1. Compensator side panel (curved generous corner arcs, airy fine scrollwork capped below curved dome Z<=33.4!)
    m_comp = c.mask_rrect(-211.8, -175.0, 16.6, 33.0, 3.0)
    c.fill_art(scroll_strip, -211.8, -175.0, 16.6, 33.0, m_comp, mode="cover", gain=0.84, field_strength=175)
    c.outline_rrect(-212.4, -174.4, 16.0, 33.5, 3.4, w=0.30)

    # 2. Curved rounded-trapezoid front window border + sleek lower slide rail scroll vine
    fwin_border = fillet_2d([(-169.3, 22.0), (-115.8, 22.0), (-124.0, 37.0), (-169.3, 37.0)], 3.2, segs=6)
    c.outline_poly(fwin_border, w=0.30)
    m_low = c.mask_rrect(-170.5, -24.5, 15.6, 20.0, 1.4)
    c.fill_art(scroll_strip, -170.5, -24.5, 15.6, 20.0, m_low, mode="strip", gain=0.82, field_strength=175)
    c.outline_rrect(-171.2, -23.8, 15.1, 20.4, 1.7, w=0.26)

    # Graceful curved scroll flourish on the front diagonal strut shoulder (-115..-103, Z=21..32)
    strut_tri = fillet_2d([(-115.0, 21.5), (-105.0, 21.5), (-105.0, 31.8), (-114.0, 31.8)], 2.2, 5)
    c.fill_art(rosette, -115.0, -105.0, 21.5, 31.8, c.mask_poly(strut_tri, feather=0.35), mode="cover", gain=0.84)

    # Subtle scroll curl on mid arch hoop flank (-65..-53)
    mid_poly = fillet_2d([(-64.2, 33.0), (-53.8, 33.0), (-56.8, 39.2), (-64.8, 39.2)], 1.6, 4)
    c.fill_art(rosette, -64.8, -53.8, 33.0, 39.2, c.mask_poly(mid_poly, feather=0.3), mode="cover", gain=0.84)

    # 3. Left vs Right mid-waist & rear transition (ZERO ugly rectangle box ahead of serrations!)
    if is_left:
        # Delicate organic curved corner scroll tucked behind 7th cartridge & under curved step (-23.8..-14.8)
        sh_poly = fillet_2d([(-23.8, 16.0), (-15.2, 16.0), (-16.8, 33.2), (-23.8, 29.8)], 2.4, 5)
        c.fill_art(rosette, -23.8, -15.2, 16.0, 33.2, c.mask_poly(sh_poly, feather=0.35), mode="cover", gain=0.86)
    else:
        # Right waist rounded stadium border (matches R3 rrect r=4.0 mm!)
        c.outline_rrect(-104.2, -28.8, 21.1, 31.5, 4.4, w=0.30)
        # Clean rounded scroll below ejection port (Y=-21..+6)
        m_ej = c.mask_rrect(-20.8, 5.5, 16.3, 25.4, 2.2)
        c.fill_art(scroll_strip, -20.8, 5.5, 16.3, 25.4, m_ej, mode="cover", gain=0.84, field_strength=175)
        c.outline_rrect(-21.4, 6.1, 15.8, 25.9, 2.5, w=0.26)

    # 4. Rear slide tail panel BEHIND cocking serrations (Y in [+19.8, +49.0], Z in [16.5, 34.0]) — rich balanced rosette!
    m_tail = c.mask_rrect(20.6, 48.2, 17.0, 33.6, 3.0)
    c.fill_art(rosette, 20.6, 48.2, 17.0, 33.6, m_tail, mode="cover", gain=0.98, field_strength=185)
    c.outline_rrect(19.9, 48.9, 16.4, 34.2, 3.4, w=0.30)

    # 5. Extended dust cover lightening channel (Y in [-205.5, -69.5], Z in [3.4, 11.4]):
    # Bold centerpiece heraldic eagle (+35% punch!) + tapering scrolls + smooth stadium frame!
    c.outline_rrect(-206.0, -69.0, 3.0, 11.8, 4.4, w=0.34)
    c.outline_rrect(-211.2, -64.5, 1.8, 13.4, 2.0, w=0.26)
    m_ch = c.mask_rrect(-203.8, -71.2, 3.8, 11.0, 3.6)
    c.fill_art(eagle, -182.0, -93.0, 3.5, 11.3, m_ch, mode="contain", gain=1.08, field_strength=195)
    m_tip_f = c.mask_rrect(-202.8, -162.5, 4.3, 10.5, 3.0, feather=0.9)
    m_tip_r = c.mask_rrect(-112.5, -72.2, 4.3, 10.5, 3.0, feather=0.9)
    c.fill_art(scroll_strip, -202.8, -162.5, 4.3, 10.5, m_tip_f, mode="strip", gain=0.84, field_strength=185)
    c.fill_art(scroll_strip, -112.5, -72.2, 4.3, 10.5, m_tip_r, mode="strip", gain=0.84, field_strength=185)

    # 6. Organic curved frame engraving panels ONLY (zero trigger guard hoop, zero frontstrap/backstrap bleed!)
    frame_front_poly = fillet_2d([
        (-64.5, 1.9), (-53.0, 1.9), (-46.5, -2.4), (-37.0, 3.2), (-25.0, 3.2),
        (-25.0, 13.3), (-64.5, 13.3),
    ], 2.2, 5)
    m_ff = c.mask_poly(frame_front_poly, feather=0.4)
    c.fill_art(scroll_strip, -64.5, -25.0, -2.4, 13.3, m_ff, mode="cover", gain=0.88, field_strength=175)
    c.outline_poly(fillet_2d([(-63.5, 2.5), (-52.5, 2.5), (-46.5, -1.5), (-37.5, 3.6), (-26.0, 3.6),
                              (-26.0, 12.7), (-63.5, 12.7)], 2.0, 5), w=0.25)

    tang_poly = fillet_2d([(38.0, 1.5), (55.5, 1.5), (50.8, -13.8), (41.0, -10.0)], 2.4, 5)
    m_tang = c.mask_poly(tang_poly, feather=0.5)
    c.fill_art(rosette, 38.0, 55.5, -13.8, 1.5, m_tang, mode="cover", gain=0.88, field_strength=175)

    web_poly = fillet_2d([(-11.5, -12.0), (3.8, -12.0), (3.8, -31.5), (-5.8, -29.5)], 2.4, 5)
    m_web = c.mask_poly(web_poly, feather=0.5)
    c.fill_art(rosette, -11.5, 3.8, -31.5, -12.0, m_web, mode="cover", gain=0.86, field_strength=170)

    return c


left_c = build_side(True)
right_c = build_side(False)
left_c.save(ORN / "DE_Engrave_Left_R3.png")
right_c.save(ORN / "DE_Engrave_Right_R3.png")

top = Canvas(TOP_X, TOP_Y)
for (ya, yb) in ((-122.0, -114.5), (-65.0, -53.5)):
    mh = top.mask_rrect(-7.4, 7.4, ya + 0.8, yb - 0.8, 1.8)
    top.fill_art(scroll_strip, -7.4, 7.4, ya + 0.8, yb - 0.8, mh, mode="cover", gain=0.86)
    top.outline_rrect(-7.9, 7.9, ya + 0.4, yb - 0.4, 2.0, w=0.26)
mt = top.mask_rrect(-6.2, 6.2, -19.0, 21.5, 2.6)
top.fill_art(scroll_strip.rotate(90, expand=True), -6.2, 6.2, -19.0, 21.5, mt, mode="cover", gain=0.90)
top.outline_rrect(-6.8, 6.8, -19.6, 22.1, 3.0, w=0.30)
top.save(ORN / "DE_Engrave_Top_R3.png")

for tag, cv in (("Left", left_c), ("Right", right_c)):
    prev = Image.merge("RGB", (
        Image.fromarray(np.maximum(cv.R, cv.B)),
        Image.fromarray((cv.G.astype(np.float32) * 0.35).astype(np.uint8)),
        Image.fromarray(cv.B),
    )).resize((cv.W // 2, cv.H // 2), Image.LANCZOS)
    prev.save(ORN / f"DE_Engrave_{tag}_preview_R3.png")

print("ENGRAVE_MASKS_R3_OK", left_c.W, left_c.H, top.W, top.H)
