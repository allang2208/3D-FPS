"""Extended FPSGAME faceted industrial cut-stencil alphabet for PX-20 & HX-10.
Imports PanoramicRedDot_20261220/industrial_font.py verbatim and adds 4, 6, H, Q, V
on the identical H=1.45 / sw=0.295 / bh=0.258 / c=0.197 cut-stencil grid.
"""
import importlib.util
from pathlib import Path

_base_path = Path(__file__).resolve().parents[1] / 'PanoramicRedDot_20261220' / 'industrial_font.py'
_spec = importlib.util.spec_from_file_location('_rd_industrial_font', _base_path)
_base_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_base_mod)

CAP_HEIGHT = _base_mod.CAP_HEIGHT
ALPHABET = dict(_base_mod.ALPHABET)
ALPHABET.update({
    'H': [
        [(0, 0), (.287, 0), (.287, .592), (.763, .592), (.763, 0), (1.050, 0),
         (1.050, 1.45), (.763, 1.45), (.763, .858), (.287, .858), (.287, 1.45), (0, 1.45)],
    ],
    'V': [
        [(.370, 0), (.680, 0), (1.050, 1.45), (.755, 1.45), (.525, .410), (.295, 1.45), (0, 1.45)],
    ],
    'Q': [
        [(.197, 0), (.780, 0), (.960, -.120), (1.120, .040), (.950, .204), (1.050, .320),
         (1.050, 1.246), (.853, 1.45), (.197, 1.45), (0, 1.246), (0, .204)],
        [(.349, .255), (.701, .255), (.763, .319), (.763, 1.131), (.701, 1.195),
         (.349, 1.195), (.287, 1.131), (.287, .319)],
    ],
    '4': [
        [(.660, 0), (.945, 0), (.945, .360), (1.100, .360), (1.100, .618), (.945, .618),
         (.945, 1.45), (.615, 1.45), (0, .595), (0, .360), (.660, .360)],
        [(.285, .618), (.660, .618), (.660, 1.135)],
    ],
    '6': [
        [(.197, 0), (.853, 0), (1.050, .197), (1.050, .690), (.853, .887), (.287, .887),
         (.287, 1.115), (.365, 1.194), (.710, 1.194), (.763, 1.140), (.763, 1.045),
         (1.040, 1.045), (1.040, 1.253), (.843, 1.45), (.197, 1.45), (0, 1.253), (0, .197)],
        [(.349, .255), (.701, .255), (.763, .319), (.763, .572), (.701, .635),
         (.349, .635), (.287, .572), (.287, .319)],
    ],
    '.': [
        [(.060, 0), (.280, 0), (.340, .060), (.340, .280), (.280, .340), (.060, .340), (0, .280), (0, .060)],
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
