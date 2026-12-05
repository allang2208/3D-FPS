"""Stack the deskewed reference photo and an R5 context render at the same scale (photo pixels)."""
import sys
from PIL import Image, ImageDraw, ImageFont

W = r"D:\FPS3D\FPSGAME\Work\AKMLegendaryDesignReview20261204"
render = sys.argv[1] if len(sys.argv) > 1 else W + r"\ctx_r5_right.png"
out = sys.argv[2] if len(sys.argv) > 2 else W + r"\r5_vs_photo.jpg"
ph = Image.open(W + r"\ref_deskew.png").convert("RGB")
x0, x1, y0, y1 = 340, 1060, 300, 500            # photo crop
Ymin, Ymax = -9.54 + (x0 - 381) * .0955, -9.54 + (x1 - 381) * .0955
Ztop, Zbot = 1.2 + (448 - y0) * .0955, 1.2 + (448 - y1) * .0955
rd = Image.open(render).convert("RGB")
S, CY, CZ = .04, 20.9, 5.09                      # render: cm/px, centre Y, centre Z
box = (1000 + (Ymin - CY) / S, 450 - (Ztop - CZ) / S, 1000 + (Ymax - CY) / S, 450 - (Zbot - CZ) / S)
rc = rd.crop(tuple(int(round(v)) for v in box)).resize((x1 - x0, y1 - y0), Image.LANCZOS)
pc = ph.crop((x0, y0, x1, y1))
k = 2
pc = pc.resize((pc.width * k, pc.height * k), Image.LANCZOS)
rc = rc.resize((rc.width * k, rc.height * k), Image.LANCZOS)
f = ImageFont.truetype(r"C:\Windows\Fonts\msyh.ttc", 26)
sheet = Image.new("RGB", (pc.width + 40, pc.height * 2 + 130), (22, 23, 26))
d = ImageDraw.Draw(sheet)
d.text((20, 8), "参考照片（拉正 19°，右侧）", font=f, fill=(225, 225, 225))
sheet.paste(pc, (20, 48))
d.text((20, 58 + pc.height), "R5（同尺度、同侧，含原厂 AKM 底枪）", font=f, fill=(240, 196, 120))
sheet.paste(rc, (20, 98 + pc.height))
# shared vertical guides every 5 cm
for Y in range(-5, 55, 5):
    X = 20 + int(((381 + (Y + 9.54) / .0955) - x0) * k)
    for top in (48, 98 + pc.height):
        d.line((X, top, X, top + pc.height), fill=(0, 170, 170), width=1)
sheet.save(out, quality=90)
print(out, sheet.size)
