"""Bespoke SVG Engraving Ornaments for 《炼金手记》 (Alchemy Manual V2).

Matches the exact 2048x1536 logical canvas (rendered at 1.5x -> 3072x2304) and safe
margins of 《设计图册》 and 《主厨手记》 (Left leaf x=176..848, Right leaf x=1200..1872,
y=170..1366, ContentWidth=672px, ContentHeight=1196px), while giving 《炼金手记》 its
own unmistakable Alchemical Astrolabe, Moon-Phase, Titration Scale & Alembic identity.
"""
from __future__ import annotations

import math

EMERALD = "#193f36"
GOLD    = "#986226"
PALE    = "#c9984f"
WASH    = "#f7e5be"
CRIMSON = "#8c261c"
COBALT  = "#1f4775"


def star8(cx: float, cy: float, r: float, core: str = EMERALD) -> str:
    rays = []
    for i in range(8):
        ln = r * 0.68 if (i % 2) else r
        rays.append(
            f'<g transform="rotate({45 * i})">'
            f'<path d="M0 0 L0 {-ln:.2f} L{r * 0.145:.2f} {-r * 0.30:.2f} Z" fill="{GOLD}"/>'
            f'<path d="M0 0 L0 {-ln:.2f} L{-r * 0.145:.2f} {-r * 0.30:.2f} Z" fill="{PALE}"/>'
            f'</g>'
        )
    return f'<g transform="translate({cx:.2f} {cy:.2f})">{"".join(rays)}<circle r="{r * 0.12:.2f}" fill="{core}"/></g>'


def alchemical_rosette(x: float, y: float, d: float, ink: str = EMERALD) -> str:
    """Corner Alchemical Astrolabe Medallion: 64-tick degree dial + 8-petal floral cusps + octagram + 8-point star."""
    ticks = []
    for i in range(64):
        tick_end = -59 if (i % 4 == 0) else -55
        sw = 1.9 if (i % 4 == 0) else 0.95
        ticks.append(
            f'<path d="M0 -51 V{tick_end}" stroke-width="{sw}" transform="rotate({5.625 * i:.3f})" stroke="{GOLD}"/>'
        )
    petals = []
    for i in range(8):
        ang = i * 45.0
        # Pointed botanical trefoil cusp around the astrolabe ring (distinct from industrial gears!)
        petals.append(
            f'<path d="M-5.2 -39.5 Q0 -49.5 5.2 -39.5 Z" transform="rotate({ang:.1f})" fill="{ink}"/>'
            f'<circle cx="0" cy="-45.5" r="2.2" transform="rotate({ang + 22.5:.1f})" fill="{GOLD}"/>'
        )
    # Inscribed double rotated squares (alchemical octagram)
    octagram = (
        f'<rect x="-22" y="-22" width="44" height="44" stroke="{GOLD}" stroke-width="1.35" fill="none"/>'
        f'<rect x="-22" y="-22" width="44" height="44" transform="rotate(45)" stroke="{ink}" stroke-width="1.45" fill="none"/>'
    )
    return (
        f'<g transform="translate({x:.2f} {y:.2f}) scale({d / 120.0:.5f})">'
        f'<circle r="60" stroke="{GOLD}" fill="none" stroke-width="1.25"/>'
        f'{"".join(ticks)}{"".join(petals)}'
        f'<circle r="38" stroke="{ink}" fill="none" stroke-width="5.2"/>'
        f'<circle r="32.5" stroke="{GOLD}" fill="none" stroke-width="1.35"/>'
        f'{octagram}{star8(0, 0, 27.5, ink)}</g>'
    )


def mini_seal(size: int = 38, accent: str = EMERALD) -> str:
    return f'<svg class="seal-icon" width="{size}" height="{size}" viewBox="0 0 120 120">{alchemical_rosette(60, 60, 114, accent)}</svg>'


def engraving_frame() -> str:
    """Full-bleed 2048x1536 symmetrical Alchemical Astrolabe & Titration Border for twin pages."""
    # Single corner quadrant (top-left of a 1024x1536 leaf), rotated x4 per page
    corner = (
        '<g fill="none" stroke-linecap="square">'
        # Outer gilded double miter
        f'<path d="M 61 232 V 61 H 232 M 74 202 V 74 H 202" stroke="{GOLD}" stroke-width="2"/>'
        # Primary emerald-teal architectural bevel + concave astrolabe fillet
        f'<path d="M 60 272 L 53 240 V 91 L 91 53 H 240 L 272 60 M 86 198 V 172 A86 86 0 0 0 172 86 H 198" stroke="{EMERALD}" stroke-width="3"/>'
        # Concentric gilded arc filaments hugging the corner medallion
        f'<path d="M106 218 V191 A87 87 0 0 0 191 106 H218 M 101 200 V184 A87 87 0 0 0 184 101 H 200" stroke="{GOLD}" stroke-width="1.55"/>'
        # Botanical diamond buds along the frame rails
        f'<path d="M 74 214 l7 13 -7 13 -7 -13 Z M 214 74 l13 -7 13 7 -13 7 Z" stroke="{GOLD}" fill="{PALE}"/>'
        # Subtle inner alchemical diagonal pointer & pearl
        f'<path d="M61 176 H41 M176 61 V41 M132 132 L171 171 M154 171 L171 171 171 154" stroke="{EMERALD}" stroke-width="1.6"/>'
        f'<circle cx="174" cy="174" r="4.2" stroke="{GOLD}" stroke-width="2.6" fill="{WASH}"/>'
        # Clean parchment mask under corner astrolabe medallion
        f'<circle cx="99" cy="99" r="59" fill="{WASH}" stroke="none"/>'
        f'{alchemical_rosette(99, 99, 114, EMERALD)}</g>'
    )

    panel_parts = [
        f'<g fill="none" stroke="{GOLD}" stroke-width="1.65">'
        '<path d="M 120 63 H 904 M120 1473 H904 M63 120 V1416 M961 120 V1416"/>'
        '<path d="M 147 92 H877 M147 1444 H877 M92 147 V1389 M932 147 V1389" stroke-width="1.05"/>'
        f'<path d="M192 106 H832 M192 1430 H832 M106 192 V1344 M918 192 V1344" stroke="{EMERALD}" stroke-width="2.45"/>'
        '</g>'
    ]

    # Fine horizontal titration / temperature graduation scale along top & bottom rails
    ticks = []
    for j in range(37):
        t = 300.0 + 11.78 * j
        ln = 13 if (j % 6 == 0) else (8 if (j % 3 == 0) else 4)
        ticks.append(f"M{t:.2f} 64v{ln} M{1024.0 - t:.2f} 1472v-{ln}")
    panel_parts.append(f'<path d="{" ".join(ticks)}" stroke="{GOLD}" stroke-width="1.2"/>')

    # Four corners per leaf
    for tx, ty, rot in ((0, 0, 0), (1024, 0, 90), (1024, 1536, 180), (0, 1536, 270)):
        panel_parts.append(f'<g transform="translate({tx} {ty}) rotate({rot})">{corner}</g>')

    # Top center: Alchemical Sunburst Medallion; Bottom center: Crescent & Star Medallion
    panel_parts.append(
        f'<path d="M454 77 h116" stroke="{EMERALD}" stroke-width="2"/>'
        f'<circle cx="512" cy="77" r="22" fill="{WASH}" stroke="{GOLD}" stroke-width="1.4"/>'
        f'{star8(512, 77, 21.5, EMERALD)}'
    )
    panel_parts.append(
        f'<path d="M454 1459 h116" stroke="{EMERALD}" stroke-width="2"/>'
        f'<circle cx="512" cy="1459" r="22" fill="{WASH}" stroke="{GOLD}" stroke-width="1.4"/>'
        # Delicate engraved crescent + inner star
        f'<path d="M519 1447 A13 13 0 1 0 519 1471 A9.5 9.5 0 1 1 519 1447 Z" fill="{EMERALD}" stroke="{GOLD}" stroke-width="0.9"/>'
        f'{star8(517, 1459, 9.5, GOLD)}'
    )

    # Side mid-rail alchemical balance / pipette flourishes
    for x in (86, 938):
        panel_parts.append(
            f'<g transform="translate({x} 768)" stroke="{GOLD}" fill="none">'
            '<path d="M0 -132 V132" stroke-width="1.3"/>'
            '<path d="M-7 -68 L0 -96 L7 -68 M-7 68 L0 96 L7 68" stroke-width="1.3"/>'
            f'<path d="M0 -30 L11 0 L0 30 L-11 0 Z" stroke-width="1.9" fill="{WASH}"/>'
            f'<circle r="4.2" fill="{EMERALD}"/>'
            f'<circle cy="-48" r="2.6" fill="{GOLD}"/><circle cy="48" r="2.6" fill="{GOLD}"/>'
            '</g>'
        )

    panel = "".join(panel_parts)
    return (
        '<svg class="frame" width="2048" height="1536" viewBox="0 0 2048 1536">'
        f'<defs><g id="alchFrame">{panel}</g></defs>'
        '<use href="#alchFrame"/><use href="#alchFrame" x="1024"/></svg>'
    )


def alembic_emblem() -> str:
    """Right-page header architectural line emblem (alchemical retort flask + balance beam inside degree ring)."""
    return (
        '<svg class="header-emblem" viewBox="0 0 136 136" fill="none">'
        f'<g stroke="{GOLD}">'
        '<circle cx="68" cy="68" r="54" stroke-dasharray="3 5" stroke-width="1.9"/>'
        '<circle cx="68" cy="68" r="46" stroke-width="1.3"/>'
        '<path d="M8 68 H128 M68 8 V128 M22 22 L114 114 M22 114 L114 22" stroke-width="0.95" opacity="0.65"/>'
        '</g>'
        # Classical alchemical round-bottom flask + retort distillation neck + liquid level + star
        f'<g stroke="{EMERALD}" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round">'
        # Flask neck & lip
        '<path d="M58 26 H78 M61 26 V48 M75 26 V48"/>'
        # Retort curved spout to right
        '<path d="M75 34 Q98 34 108 58 L112 72" stroke-width="2.2"/>'
        '<path d="M75 41 Q92 41 101 60 L105 72" stroke-width="1.8"/>'
        # Flask spherical body
        f'<circle cx="68" cy="79" r="27" fill="{WASH}"/>'
        # Liquid meniscus inside flask
        f'<path d="M44 84 Q56 80 68 84 Q80 88 92 84 A26.5 26.5 0 0 1 44 84 Z" fill="{PALE}" fill-opacity="0.52" stroke="{GOLD}" stroke-width="1.6"/>'
        # Base stand ring
        f'<path d="M48 109 H88 M54 103 L48 109 M82 103 L88 109" stroke="{EMERALD}" stroke-width="2.6"/>'
        # Tiny rising drop from retort spout
        f'<path d="M108 80 Q112 87 108 91 Q104 87 108 80 Z" fill="{GOLD}" stroke="{GOLD}" stroke-width="1"/>'
        '</g>'
        f'{star8(68, 72, 12.5, EMERALD)}'
        '</svg>'
    )


def separator(accent: str = EMERALD) -> str:
    return (
        '<svg class="fillet" viewBox="0 0 672 22">'
        f'<path d="M0 8 H308 M364 8 H672 M0 14 H308 M364 14 H672" stroke="{GOLD}" stroke-width="1.5"/>'
        f'<path d="M304 11 L315 6.5 L326 11 L315 15.5 Z M368 11 L357 6.5 L346 11 L357 15.5 Z" fill="{accent}"/>'
        f'{star8(336, 11, 11.5, accent)}</svg>'
    )


def astrolabe_backdrop(accent: str = EMERALD, motif: str = "vitality") -> str:
    """Delicate architectural astrolabe & titration diagram rendered behind the hero V2 potion bottle."""
    ticks = []
    for j in range(144):
        ln = 18 if (j % 12 == 0) else (9 if (j % 3 == 0) else 4.5)
        ticks.append(f'<path transform="rotate({2.5 * j:.1f})" d="M0 -214 v{ln}"/>')

    # 4 cardinal alchemical elemental triangles (small, crisp, restrained)
    cardinal = (
        # North: Fire triangle (upward) + star
        f'<path d="M0 -248 L12 -228 H-12 Z" stroke="{accent}" stroke-width="1.5" fill="{WASH}"/>'
        # South: Water triangle (downward)
        f'<path d="M0 248 L12 228 H-12 Z" stroke="{accent}" stroke-width="1.5" fill="{WASH}"/>'
        # West & East: small astrolabe diamonds
        f'<path d="M-246 0 L-234 -9 L-222 0 L-234 9 Z M246 0 L234 -9 L222 0 L234 9 Z" stroke="{GOLD}" stroke-width="1.4" fill="{WASH}"/>'
    )

    # Motif-specific subtle geometric ornament
    if motif == "mana":
        # Celestial twin inclined orbits + subtle crescent halo
        extra = (
            f'<ellipse rx="270" ry="102" transform="rotate(28)" stroke="{accent}" stroke-width="1.15" opacity="0.65"/>'
            f'<ellipse rx="270" ry="102" transform="rotate(-28)" stroke="{accent}" stroke-width="1.15" opacity="0.65"/>'
        )
    else:
        # Botanical/vitality harmonic hexagon + inner droplet orbit
        pts = " ".join(f"{198 * math.cos(math.radians(a)):.1f},{198 * math.sin(math.radians(a)):.1f}" for a in range(30, 390, 60))
        extra = (
            f'<polygon points="{pts}" stroke="{accent}" stroke-width="1.1" opacity="0.58"/>'
            f'<circle r="154" stroke="{GOLD}" stroke-dasharray="6 6" stroke-width="1.05" opacity="0.72"/>'
        )

    return (
        f'<svg class="axes" viewBox="-336 -270 672 540" stroke="{GOLD}" stroke-width="1.25" fill="none">'
        '<circle r="222"/><circle r="214"/>'
        '<circle r="184" stroke-dasharray="2.5 7.5"/>'
        f'<path stroke-dasharray="22 6 4 6" opacity="0.55" d="M0 -256 V256 M-308 0 H308 M-164 -164 L164 164 M164 -164 L-164 164"/>'
        f'{"".join(ticks)}{extra}{cardinal}'
        # Corner registration brackets with star finials (matching DesignFolio geometric poise)
        f'<path d="M-276 -122 V-212 H-186 M276 -122 V-212 H186 M-276 122 V212 H-186 M276 122 V212 H186" stroke="{GOLD}" stroke-width="1.35"/>'
        f'{star8(-276, -212, 12, accent)}{star8(276, -212, 12, accent)}'
        f'{star8(-276, 212, 12, accent)}{star8(276, 212, 12, accent)}'
        '</svg>'
    )


def watermark_seal(accent: str = EMERALD) -> str:
    return f'<svg class="watermark" viewBox="0 0 120 120">{alchemical_rosette(60, 60, 116, accent)}</svg>'
