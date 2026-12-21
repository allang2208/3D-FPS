"""Extended FPSGAME faceted industrial cut-stencil alphabet for NT4-S, KESTREL-9K & VEX-30M.
Inherits all glyphs from MuzzleBrakes_20261220/industrial_font.py and adds '.', 'H', 'Q', 'W'
on the identical H=1.45 / sw=0.295 / bh=0.258 / c=0.197 cut-stencil grid.
"""
import importlib.util
from pathlib import Path

_mb_path = Path(__file__).resolve().parents[1] / 'MuzzleBrakes_20261220' / 'industrial_font.py'
_spec = importlib.util.spec_from_file_location('_mb_industrial_font', _mb_path)
_mb_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mb_mod)
CAP_HEIGHT = _mb_mod.CAP_HEIGHT
ALPHABET = dict(_mb_mod.ALPHABET)

ALPHABET.update({
    '.': [
        [(0.0, 0.0), (0.310, 0.0), (0.310, 0.310), (0.0, 0.310)],
    ],
    'H': [
        [(0.0, 0.0), (0.295, 0.0), (0.295, 0.596), (0.755, 0.596), (0.755, 0.0),
         (1.050, 0.0), (1.050, 1.45), (0.755, 1.45), (0.755, 0.854), (0.295, 0.854),
         (0.295, 1.45), (0.0, 1.45)],
    ],
    'Q': [
        [(0.197, 0.0), (0.760, 0.0), (0.945, -0.140), (1.135, 0.045), (0.980, 0.197),
         (1.050, 0.275), (1.050, 1.253), (0.853, 1.45), (0.197, 1.45), (0.0, 1.253), (0.0, 0.197)],
        [(0.295, 0.335), (0.370, 0.258), (0.680, 0.258), (0.755, 0.335),
         (0.755, 1.115), (0.680, 1.192), (0.370, 1.192), (0.295, 1.115)],
    ],
    'W': [
        [(0.180, 0.0), (0.485, 0.0), (0.690, 0.720), (0.895, 0.0), (1.200, 0.0),
         (1.380, 1.45), (1.085, 1.45), (0.975, 0.440), (0.790, 1.090), (0.590, 1.090),
         (0.405, 0.440), (0.295, 1.45), (0.0, 1.45)],
    ],
    'Y': [
        [(0.432, 0.0), (0.728, 0.0), (0.728, 0.610), (1.160, 1.45), (0.835, 1.45),
         (0.580, 0.880), (0.325, 1.45), (0.0, 1.45), (0.432, 0.610)],
    ],
    'Z': [
        [(0.0, 0.0), (1.050, 0.0), (1.050, 0.258), (0.375, 0.258), (1.050, 1.192),
         (1.050, 1.45), (0.0, 1.45), (0.0, 1.192), (0.675, 1.192), (0.0, 0.258)],
    ],
    'J': [
        [(0.197, 0.0), (0.783, 0.0), (0.980, 0.197), (0.980, 1.45), (0.685, 1.45),
         (0.685, 0.335), (0.608, 0.258), (0.372, 0.258), (0.295, 0.335), (0.295, 0.510),
         (0.0, 0.510), (0.0, 0.197)],
    ],
})

def glyph_width(ch):
    if ch == ' ':
        return 0.42
    return max(v[0] for loop in ALPHABET[ch] for v in loop)

def layout_word(word, height, tracking=0.22, total_width=None):
    scale = height / CAP_HEIGHT
    widths = [glyph_width(ch) * scale for ch in word]
    n = len(word)
    if total_width is not None and n > 1:
        gap = (total_width - sum(widths)) / (n - 1)
    else:
        gap = tracking * scale
    full_w = sum(widths) + gap * max(0, n - 1)
    x = -full_w * 0.5
    out = []
    for ch, w in zip(word, widths):
        if ch != ' ':
            for poly in ALPHABET[ch]:
                out.append([(x + xx * scale, (zz - CAP_HEIGHT * 0.5) * scale) for xx, zz in poly])
        x += w + gap
    return out
