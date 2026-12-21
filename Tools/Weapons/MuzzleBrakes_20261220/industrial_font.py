"""Extended FPSGAME faceted industrial cut-stencil alphabet for MB-01 & CB-01.
Inherits all verbatim glyphs from PanoramicRedDot_20261220/industrial_font.py and adds
6, 4, V, G on the identical H=1.45 / sw=0.295 / bh=0.258 / c=0.197 cut-stencil grid.
"""
import importlib.util
from pathlib import Path

_rd_path = Path(__file__).resolve().parents[1] / 'PanoramicRedDot_20261220' / 'industrial_font.py'
_spec = importlib.util.spec_from_file_location('_rd_industrial_font', _rd_path)
_rd_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_rd_mod)
CAP_HEIGHT = _rd_mod.CAP_HEIGHT
ALPHABET = dict(_rd_mod.ALPHABET)

# Exact 180-deg symmetric counterpart of verbatim '9' gives razor-clean '6'!
_nine = ALPHABET['9']
ALPHABET['6'] = [[(round(1.035 - x, 4), round(1.45 - y, 4)) for x, y in loop] for loop in _nine]

ALPHABET.update({
    '4': [
        [(.660, 0), (.955, 0), (.955, .360), (1.120, .360), (1.120, .618), (.955, .618),
         (.955, 1.45), (.625, 1.45), (0, .600), (0, .360), (.660, .360)],
        [(.305, .618), (.660, 1.095), (.660, .618)],
    ],
    '7': [
        [(.185, 0), (.498, 0), (1.020, 1.180), (1.020, 1.45), (0, 1.45), (0, 1.193), (.682, 1.193)],
    ],
    'V': [
        [(.432, 0), (.748, 0), (1.180, 1.45), (.868, 1.45), (.590, .445), (.312, 1.45), (0, 1.45)],
    ],
    'G': [
        [(.197, 0), (.853, 0), (1.050, .197), (1.050, .825), (.530, .825), (.530, .572),
         (.763, .572), (.763, .332), (.685, .256), (.365, .256), (.287, .332), (.287, 1.118),
         (.365, 1.194), (.685, 1.194), (.763, 1.118), (.763, 1.035), (1.045, 1.035),
         (1.045, 1.253), (.848, 1.45), (.197, 1.45), (0, 1.253), (0, .197)],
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
