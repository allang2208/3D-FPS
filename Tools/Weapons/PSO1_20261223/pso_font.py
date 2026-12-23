"""Soviet / Cyrillic & numeric faceted industrial cut-stencil font for PSO-1M2 (4x24).
Extends PrismScope2X_20261223/industrial_font.py on the exact H=1.45 / sw=0.287 grid
with Cyrillic П, С, О, М, В, К, Л, Ы, Н, З, Х and digit 7.
"""
import importlib.util
from pathlib import Path

_base_path = Path(__file__).resolve().parents[1] / 'PrismScope2X_20261223' / 'industrial_font.py'
_spec = importlib.util.spec_from_file_location('_px_industrial_font', _base_path)
_base_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_base_mod)

CAP_HEIGHT = _base_mod.CAP_HEIGHT
ALPHABET = dict(_base_mod.ALPHABET)

ALPHABET.update({
    '7': [
        [(0, 1.45), (1.050, 1.45), (1.050, 1.185), (.470, 0), (.165, 0), (.735, 1.185), (0, 1.185)],
    ],
    # Cyrillic П
    'П': [
        [(0, 0), (.285, 0), (.285, 1.185), (.765, 1.185), (.765, 0), (1.050, 0),
         (1.050, 1.45), (0, 1.45)],
    ],
    # Cyrillic С, О, М, В, К, Н, Х map cleanly to identical geometric forms
    'С': ALPHABET['C'],
    'О': ALPHABET['O'],
    'М': ALPHABET['M'],
    'В': ALPHABET['B'],
    'К': ALPHABET['K'],
    'Н': ALPHABET['H'],
    'Х': ALPHABET['X'],
    # Cyrillic Л (authentic sloped left leg + vertical right leg)
    'Л': [
        [(0, 0), (.285, 0), (.455, 1.185), (.765, 1.185), (.765, 0), (1.050, 0),
         (1.050, 1.45), (.235, 1.45)],
    ],
    # Cyrillic Ы (soft sign stem + bowl + right vertical bar)
    'Ы': [
        [(0, 0), (.720, 0), (.880, .165), (.880, .690), (.720, .855), (.275, .855),
         (.275, 1.45), (0, 1.45)],
        [(.275, .240), (.565, .240), (.620, .300), (.620, .560), (.565, .620), (.275, .620)],
        [(1.030, 0), (1.305, 0), (1.305, 1.45), (1.030, 1.45)],
    ],
    # Cyrillic З (same clean faceted geometry as 3)
    'З': ALPHABET['3'],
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
