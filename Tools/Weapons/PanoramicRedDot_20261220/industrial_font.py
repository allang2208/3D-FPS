"""Extended FPSGAME faceted industrial cut-stencil alphabet (BL-01 B / RL-01 R5 / FL-01 standard).
Imports the verbatim base alphabet from Flashlight_20261220/industrial_font.py and adds
O, N, U, 3, + on the identical H=1.45 / sw=0.295 / bh=0.258 / c=0.197 cut-stencil grid.
"""
import importlib.util
from pathlib import Path

_base_path = Path(__file__).resolve().parents[1] / 'Flashlight_20261220' / 'industrial_font.py'
_spec = importlib.util.spec_from_file_location('_fl_base_industrial_font', _base_path)
_base_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_base_mod)
CAP_HEIGHT = _base_mod.CAP_HEIGHT
_BASE_ALPHABET = _base_mod.ALPHABET

ALPHABET = dict(_BASE_ALPHABET)
ALPHABET.update({
    # Closed chamfered O (distinct from split-stencil 0)
    'O': [
        [(.197, 0), (.853, 0), (1.050, .204), (1.050, 1.246), (.853, 1.45), (.197, 1.45), (0, 1.246), (0, .204)],
        [(.349, .255), (.701, .255), (.763, .319), (.763, 1.131), (.701, 1.195), (.349, 1.195), (.287, 1.131), (.287, .319)],
    ],
    'N': [
        [(0, 0), (.285, 0), (.285, .925), (.795, 0), (1.080, 0), (1.080, 1.45),
         (.795, 1.45), (.795, .525), (.285, 1.45), (0, 1.45)],
    ],
    'U': [
        [(.197, 0), (.853, 0), (1.050, .204), (1.050, 1.45), (.763, 1.45), (.763, .319),
         (.701, .255), (.349, .255), (.287, .319), (.287, 1.45), (0, 1.45), (0, .204)],
    ],
    '3': [
        [(.197, 0), (.838, 0), (1.035, .197), (1.035, .610), (.875, .725), (1.020, .845),
         (1.020, 1.253), (.823, 1.45), (.197, 1.45), (0, 1.253), (0, 1.045), (.287, 1.045),
         (.287, 1.118), (.365, 1.194), (.662, 1.194), (.738, 1.118), (.738, .905), (.662, .838),
         (.410, .838), (.410, .612), (.670, .612), (.748, .540), (.748, .334), (.670, .256),
         (.365, .256), (.287, .334), (.287, .405), (0, .405), (0, .197)],
    ],
    '+': [
        [(.382, .200), (.678, .200), (.678, .592), (1.060, .592), (1.060, .858), (.678, .858),
         (.678, 1.250), (.382, 1.250), (.382, .858), (0, .858), (0, .592), (.382, .592)],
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
