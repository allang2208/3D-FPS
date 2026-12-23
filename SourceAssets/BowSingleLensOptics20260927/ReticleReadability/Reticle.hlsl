// UV spans the rear glass. The material supplies the EPhysicalScopeStyle family.
float2 p = 2.0 * (UV - 0.5);
float2 side = float2(p.x < 0.0 ? -1.0 : 1.0, p.y < 0.0 ? -1.0 : 1.0);
float2 dx = ddx(p);
float2 dy = ddy(p);

// Measure strokes in raster pixels, keeping the same fine edge on tilted glass.
struct GlassStrokes
{
    float2 position;
    float2 pixelX;
    float2 pixelY;
    float2 facetShift;

    float2 ToPixels(float2 delta)
    {
        return float2(dot(delta, pixelX), dot(delta, pixelY));
    }

    float2 Segment(float2 a, float2 b)
    {
        float2 v = ToPixels(b - a);
        float2 w = ToPixels(position - a);
        float t = saturate(dot(w, v) / max(dot(v, v), 1.e-8));
        float2 shaded = w - facetShift;
        float ts = saturate(dot(shaded,v) / max(dot(v,v),1.e-8));
        return float2(length(w-t*v),length(shaded-ts*v));
    }
};
float det = dx.x * dy.y - dy.x * dx.y;
float invDet = (det < 0.0 ? -1.0 : 1.0) / max(abs(det), 1.e-12);
GlassStrokes ink;
ink.position = p;
ink.pixelX = float2(dy.y, -dy.x) * invDet;
ink.pixelY = float2(-dx.y, dx.x) * invDet;
// Both flanks belong to the pane. The dark edge turns with the engraving.
float2 faceDiagonal=ink.ToPixels(float2(.70,1.));
ink.facetShift=faceDiagonal/max(length(faceDiagonal),1.e-5)*1.00;

// Radius is measured on the pane. Only line width and the centre mark use pixels.
float r = length(p);
float2 d;
float halfWidth = .52;
float edgeWidth = .64;
float dotRadius = 1.43;
float guideOpacity = 1.;
[branch] if (family == 10 || family == 11) // Clearfield and Farwatch: historic green glass.
{
    float gap = max(.036, 4.3 * max(length(dx), length(dy)));
    float reach = .96;
    d = min(ink.Segment(float2(side.x*gap,0),float2(side.x*reach,0)),
            ink.Segment(float2(0,side.y*gap),float2(0,side.y*reach)));
    if (family == 11)
    {
        float tick = max(.032, 2.0 / max(length(ink.ToPixels(float2(1,0))),1.e-5));
        d = min(d,ink.Segment(float2(-tick,.12),float2(tick,.12)));
        d = min(d,ink.Segment(float2(-tick,.24),float2(tick,.24)));
    }
    halfWidth = .575;
    edgeWidth = .46;
    dotRadius = 1.8;
    guideOpacity = lerp(.95,.48,smoothstep(.22,.78,r));
}
else if (family == 7) // Peakwatch: two shallow mountain shoulders with a green peak point.
{
    d = ink.Segment(float2(side.x*.054,.039),float2(side.x*.20,.14));
    d = min(d,ink.Segment(float2(side.x*.20,.14),float2(side.x*.295,.14)));
    // A single fine witness below the peak echoes the original bow engraving.
    d = min(d,ink.Segment(float2(-.034,.24),float2(.034,.24)));
    halfWidth = lerp(.57,.39,smoothstep(.08,.30,r));
    dotRadius = 1.65;
    guideOpacity = lerp(.92,.52,smoothstep(.09,.34,r));
}
else if (family == 1) // VX-16 1-6x24 LPVO SFP CQB-BDC: blazing 1 MOA ruby dot + open-bottom CQB horseshoe + dark-etched 300-600m BDC tree & 1-4 MIL windage posts.
{
    // p.y > 0 is DOWN (6 o'clock BDC drop); p.y < 0 is UP (12 o'clock pure open sky).
    float2 ap = float2(abs(p.x), p.y);
    // 1. Segmented open-bottom CQB fast horseshoe (r = 0.195, 12h narrow break -81 deg .. 6h wide open +42 deg)
    float ang = atan2(ap.y, max(ap.x, 1.e-6));
    float aClamp = clamp(ang, -1.414, 0.733);
    float2 wHs = ink.ToPixels(ap - float2(cos(aClamp), sin(aClamp)) * .195);
    float2 dHs = float2(length(wHs), length(wHs - ink.facetShift));
    float2 wHsBand = float2(.72, 1.38);
    float2 hsMask = saturate(.5 + wHsBand - dHs) - saturate(.5 - wHsBand - dHs);
    // 2. Delicate 12 o'clock sky reference needle above horseshoe
    float2 dTop = ink.Segment(float2(0., -.222), float2(0., -.292));
    float2 wTopBand = float2(.50, 1.08);
    float2 topMask = saturate(.5 + wTopBand - dTop) - saturate(.5 - wTopBand - dTop);
    // 3. Daylight-bright 1 MOA center ruby dot + illuminated 300m / 400m micro holdover dots
    float2 cDot    = saturate(.5 + float2(1.50, 2.25) - length(ink.ToPixels(p)));
    float2 bDot300 = saturate(.5 + float2(1.05, 1.65) - length(ink.ToPixels(p - float2(0., .14))));
    float2 bDot400 = saturate(.5 + float2(1.00, 1.58) - length(ink.ToPixels(p - float2(0., .26))));
    float2 illum   = max(max(hsMask, topMask), max(cDot, max(bDot300, bDot400)));
    // 4. Fine dark-etched 300 / 400 / 500 / 600m tapered BDC drop tree + 1-4 MIL horizontal windage leads
    float2 dFine = ink.Segment(float2(0., .095), float2(0., .62));
    dFine = min(dFine, ink.Segment(float2(-.072, .14), float2(.072, .14)));
    dFine = min(dFine, ink.Segment(float2(-.056, .26), float2(.056, .26)));
    dFine = min(dFine, ink.Segment(float2(-.044, .39), float2(.044, .39)));
    dFine = min(dFine, ink.Segment(float2(-.034, .53), float2(.034, .53)));
    dFine = min(dFine, ink.Segment(float2(side.x * .235, 0.), float2(side.x * .60, 0.)));
    dFine = min(dFine, ink.Segment(float2(side.x * .246, -.020), float2(side.x * .246, .036)));
    dFine = min(dFine, ink.Segment(float2(side.x * .328, -.026), float2(side.x * .328, .048)));
    dFine = min(dFine, ink.Segment(float2(side.x * .410, -.020), float2(side.x * .410, .036)));
    dFine = min(dFine, ink.Segment(float2(side.x * .492, -.026), float2(side.x * .492, .048)));
    float2 wFine = float2(.46, .98);
    float2 fineMask = saturate(.5 + wFine - dFine) - saturate(.5 - wFine - dFine);
    // 5. Tapered dark-etched 3 / 6 / 9 o'clock outer framing posts (12 o'clock pure open sky!)
    float2 dPost = min(ink.Segment(float2(0., .62), float2(0., .97)),
                       ink.Segment(float2(side.x * .60, 0.), float2(side.x * .97, 0.)));
    float2 wPost = float2(1.30, 1.88);
    float2 postMask = saturate(.5 + wPost - dPost) - saturate(.5 - wPost - dPost);
    float2 etched = max(fineMask, postMask);
    float groove = 1. - (1. - max(etched.y, illum.y)) * (1. - max(etched.y, illum.y));
    float core = max(etched.x, illum.x);
    return float4(core, max(core, groove), illum.x, saturate(r));
}
else if (family == 2) // PX-20 2x24 CQB-BDC: illuminated ruby horseshoe/dot/BDC dots + dark etched BDC & windage posts.
{
    // p.y > 0 is DOWN (6 o'clock BDC drop); p.y < 0 is UP (12 o'clock open sky).
    float2 ap = float2(abs(p.x), p.y);
    // 1. Open-bottom segmented CQB speed horseshoe (r = 0.215, 12h break -82 deg .. 6h open +44 deg)
    float ang = atan2(ap.y, max(ap.x, 1.e-6));
    float aClamp = clamp(ang, -1.431, 0.768);
    float2 wHs = ink.ToPixels(ap - float2(cos(aClamp), sin(aClamp)) * .215);
    float2 dHs = float2(length(wHs), length(wHs - ink.facetShift));
    float2 wHsBand = float2(.78, 1.48);
    float2 hsMask = saturate(.5 + wHsBand - dHs) - saturate(.5 - wHsBand - dHs);
    // 2. 12 o'clock short open-sky reference needle
    float2 dTop = ink.Segment(float2(0., -.245), float2(0., -.345));
    float2 wTopBand = float2(.56, 1.18);
    float2 topMask = saturate(.5 + wTopBand - dTop) - saturate(.5 - wTopBand - dTop);
    // 3. Illuminated 2 MOA center dot + 200m / 300m glowing BDC micro-dots
    float2 cDot = saturate(.5 + float2(1.65, 2.35) - length(ink.ToPixels(p)));
    float2 bDot200 = saturate(.5 + float2(1.15, 1.75) - length(ink.ToPixels(p - float2(0., .19))));
    float2 bDot300 = saturate(.5 + float2(1.15, 1.75) - length(ink.ToPixels(p - float2(0., .31))));
    float2 illum = max(max(hsMask, topMask), max(cDot, max(bDot200, bDot300)));
    // 4. Fine dark etched BDC spine + 200/300/400m shoulder-width bars + 3/9 windage leads & ticks
    float2 dFine = ink.Segment(float2(0., .11), float2(0., .58));
    dFine = min(dFine, ink.Segment(float2(-.075, .19), float2(.075, .19)));
    dFine = min(dFine, ink.Segment(float2(-.055, .31), float2(.055, .31)));
    dFine = min(dFine, ink.Segment(float2(-.042, .44), float2(.042, .44)));
    dFine = min(dFine, ink.Segment(float2(side.x * .26, 0.), float2(side.x * .56, 0.)));
    dFine = min(dFine, ink.Segment(float2(side.x * .33, -.032), float2(side.x * .33, .032)));
    dFine = min(dFine, ink.Segment(float2(side.x * .42, -.048), float2(side.x * .42, .048)));
    dFine = min(dFine, ink.Segment(float2(side.x * .51, -.032), float2(side.x * .51, .032)));
    float2 wFine = float2(.48, 1.02);
    float2 fineMask = saturate(.5 + wFine - dFine) - saturate(.5 - wFine - dFine);
    // 5. Bold dark etched 3 / 6 / 9 o'clock outer framing posts (12h stays open sky!)
    float2 dPost = min(ink.Segment(float2(0., .58), float2(0., .96)),
                       ink.Segment(float2(side.x * .56, 0.), float2(side.x * .96, 0.)));
    float2 wPost = float2(1.38, 1.98);
    float2 postMask = saturate(.5 + wPost - dPost) - saturate(.5 - wPost - dPost);
    float2 etched = max(fineMask, postMask);
    float groove = 1. - (1. - max(etched.y, illum.y)) * (1. - max(etched.y, illum.y));
    float core = max(etched.x, illum.x);
    return float4(core, max(core, groove), illum.x, saturate(r));
}
else if (family == 3) // KV design sheet: a clean illuminated crossing.
{
    d = min(ink.Segment(float2(-.43,0),float2(.43,0)),
            ink.Segment(float2(0,-.25),float2(0,.32)));
    d = min(d,ink.Segment(float2(side.x*.26,0),float2(side.x*.26,.039)));
    halfWidth = lerp(.43,.74,smoothstep(.12,.43,r));
}
else if (family == 8) // SVCh fitting: a low T with a clear upper field.
{
    d = ink.Segment(float2(side.x*.107,.058),float2(side.x*.245,.058));
    d = min(d,ink.Segment(float2(0,.085),float2(0,.225)));
    halfWidth = .47;
    edgeWidth = .97;
}
else if (family == 4 || family == 9) // Authentic Russian PSO-1 4x24: razor-thin amber-red chevrons + 1.7m stadiametric rangefinder + etched +-10 mil stadia.
{
    // p.y > 0 is DOWN (6 o'clock BDC drop & rangefinder); p.x < 0 is LEFT.
    // 1. Illuminated primary aiming chevron (100-1000m apex at 0,0) + 3 stepped lower BDC chevrons (1100/1200/1300m)
    float2 dIllum = ink.Segment(float2(0., 0.), float2(side.x * .105, .100));
    dIllum = min(dIllum, ink.Segment(float2(0., .165), float2(side.x * .062, .222)));
    dIllum = min(dIllum, ink.Segment(float2(0., .295), float2(side.x * .054, .346)));
    dIllum = min(dIllum, ink.Segment(float2(0., .425), float2(side.x * .048, .472)));
    // 2. Iconic lower-left 1.7m stadiametric rangefinder baseline & hyperbolic 2/4/6/8/10 curve (x in [-0.58, -0.18])
    dIllum = min(dIllum, ink.Segment(float2(-.58, .54), float2(-.18, .54)));
    float rfT = saturate((p.x - (-.58)) / .40);
    float rfX = -.58 + .40 * rfT;
    float rfDist = 2.0 + 8.0 * rfT;
    float rfY = .54 - .64 / rfDist;
    float rfSlope = (.64 * 8.0 / .40) / (rfDist * rfDist);
    float2 rfTan = normalize(float2(1.0, rfSlope));
    float2 rfDelta = p - float2(rfX, rfY);
    float2 rfPerp = rfDelta - rfTan * dot(rfDelta, rfTan) * step(.001, rfT) * step(rfT, .999);
    float2 wRf = ink.ToPixels(rfPerp);
    dIllum = min(dIllum, float2(length(wRf), length(wRf - ink.facetShift)));
    // Rangefinder distance ticks at 2, 4, 6, 8, 10 (200m..1000m)
    [unroll] for (int rk = 0; rk < 5; ++rk)
    {
        float tx = -.58 + .10 * rk;
        float td = 2.0 + 2.0 * rk;
        float ty = .54 - .64 / td;
        dIllum = min(dIllum, ink.Segment(float2(tx, .54), float2(tx, .565)));
        dIllum = min(dIllum, ink.Segment(float2(tx, ty), float2(tx, ty - .020)));
    }
    float2 wIl = float2(.56, 1.12);
    float2 illumMask = saturate(.5 + wIl - dIllum) - saturate(.5 - wIl - dIllum);
    // 3. Razor-fine dark etched +-10 mil-hash horizontal stadia (x in [0.13, 0.62])
    float2 dFine = ink.Segment(float2(side.x * .13, 0.), float2(side.x * .62, 0.));
    float ax = abs(p.x);
    float milStep = .049;
    float milIdx = clamp(round((ax - .13) / milStep), 1.0, 10.0);
    float milX = side.x * (.13 + milIdx * milStep);
    float milH = (abs(milIdx - 5.0) < .1 || abs(milIdx - 10.0) < .1) ? .052 : .028;
    dFine = min(dFine, ink.Segment(float2(milX, 0.), float2(milX, milH)));
    float2 wFi = float2(.44, .92);
    float2 fineMask = saturate(.5 + wFi - dFine) - saturate(.5 - wFi - dFine);
    // 4. Slim dark etched 3 / 6 / 9 o'clock outer framing posts (open 12h sky, never obscures target!)
    float2 dPost = min(ink.Segment(float2(side.x * .62, 0.), float2(side.x * .97, 0.)),
                       ink.Segment(float2(0., .55), float2(0., .97)));
    float2 wPo = float2(1.08, 1.62);
    float2 postMask = saturate(.5 + wPo - dPost) - saturate(.5 - wPo - dPost);
    float2 etched = max(fineMask, postMask);
    float groove = 1. - (1. - max(etched.y, illumMask.y)) * (1. - max(etched.y, illumMask.y));
    float core = max(etched.x, illumMask.x);
    return float4(core, max(core, groove), illumMask.x, saturate(r));
}
else if (family == 5) // DW715 duplex: intersecting fine wires with heavier outer posts.
{
    d = min(ink.Segment(float2(-.74,0),float2(.74,0)),
            ink.Segment(float2(0,-.66),float2(0,.66)));
    halfWidth = lerp(.49,.95,smoothstep(.26,.34,r));
    edgeWidth = .65;
}
else if (family == 6) // TX-800R Tactical LWIR Thermal: blazing 1.5 MOA ruby dot + open-center mil stadia + 3-dot BDC + wide telemetry corner brackets.
{
    // p.y > 0 is DOWN (6 o'clock BDC drop); widescreen OLED spans p.x in [-1.296, +1.296], p.y in [-1.0, +1.0].
    // 1. Sleek wide outer telemetry corner brackets (clear of central 75% combat sight picture!)
    float2 corner = side * float2(.84, .62);
    float2 dGuide = min(ink.Segment(corner, side * float2(.69, .62)),
                        ink.Segment(corner, side * float2(.84, .50)));
    // 2. Open-center horizontal windage stadia (|x| in [0.16, 0.62]) + mil hash ticks at 0.26 / 0.38 / 0.50
    dGuide = min(dGuide, ink.Segment(float2(side.x * .16, 0.), float2(side.x * .62, 0.)));
    dGuide = min(dGuide, ink.Segment(float2(side.x * .26, -.026), float2(side.x * .26, .026)));
    dGuide = min(dGuide, ink.Segment(float2(side.x * .38, -.036), float2(side.x * .38, .036)));
    dGuide = min(dGuide, ink.Segment(float2(side.x * .50, -.026), float2(side.x * .50, .026)));
    // 3. Lower vertical BDC drop wire (12 o'clock open sky!) + subtle 1.5x / 3x / 8x hold bars
    dGuide = min(dGuide, ink.Segment(float2(0., .15), float2(0., .56)));
    dGuide = min(dGuide, ink.Segment(float2(-.055, .24), float2(.055, .24)));
    dGuide = min(dGuide, ink.Segment(float2(-.042, .36), float2(.042, .36)));
    dGuide = min(dGuide, ink.Segment(float2(-.032, .48), float2(.032, .48)));
    // Crisp subpixel line + dark contrast micro-outline so ruby stays razor-sharp over white-hot silhouettes!
    float2 wG = float2(.50, 1.48);
    float2 guideM = saturate(.5 + wG - dGuide.x) - saturate(.5 - wG - dGuide.x);
    guideM.x *= .90;
    // 4. Blazing center 1.5 MOA dot + 3 illuminated BDC micro-dots (0.24 / 0.36 / 0.48)
    float2 cDot = saturate(.5 + float2(1.55, 2.75) - length(ink.ToPixels(p)));
    float2 b1   = saturate(.5 + float2(1.05, 1.95) - length(ink.ToPixels(p - float2(0., .24))));
    float2 b2   = saturate(.5 + float2(1.05, 1.95) - length(ink.ToPixels(p - float2(0., .36))));
    float2 b3   = saturate(.5 + float2(1.05, 1.95) - length(ink.ToPixels(p - float2(0., .48))));
    float2 dots = max(max(cDot, b1), max(b2, b3));
    float2 comb = max(guideM, dots);
    float groove = 1. - (1. - comb.y) * (1. - comb.y);
    return float4(comb.x, max(comb.x, groove), dots.x, saturate(r));
}
else // M24 fine wire cross, brightest at the central intersection.
{
    d = min(ink.Segment(float2(-.64,0),float2(.64,0)),ink.Segment(float2(0,-.60),float2(0,.60)));
    d = min(d,ink.Segment(side*float2(.29,0),side*float2(.29,.022)));
    d = min(d,ink.Segment(side*float2(0,.29),side*float2(.022,.29)));
    halfWidth = lerp(.51,.83,smoothstep(.36,.43,r));
    edgeWidth = lerp(.78,.54,smoothstep(.025,.20,r));
    guideOpacity = lerp(1.,.66,smoothstep(.12,.65,r));
}
float2 widths = float2(halfWidth,halfWidth+edgeWidth);
float useFacet = family == 6 ? 0. : smoothstep(.035,.12,r);
d.y = lerp(d.x,d.y,useFacet);
float2 lines = saturate(.5+widths-d)-saturate(.5-widths-d);
lines.x *= guideOpacity;
// The shaded bevel absorbs light. Endpoints transmit more of the view.
float groove = 1.-(1.-lines.y)*(1.-lines.y);
lines.y = max(lines.x,groove*lerp(1.,.84,smoothstep(.39,.76,r)));
if (family == 0 || family == 5) return float4(lines,0.,saturate(r));
float2 dotRadii = float2(dotRadius,dotRadius+(family == 1 || family == 2 ? .65 : 1.48));
float2 centre = saturate(.5+dotRadii-length(ink.ToPixels(p)));
return float4(max(lines,centre),centre.x,saturate(r));
